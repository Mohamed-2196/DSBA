"""Reads the text of one PDF, Word or PowerPoint file, page by page (a slide is a page), makes its cover, and gives the
pictures the automatic check looks at. It runs in a child process of its own
(`python -m app.services.text_extract pdf|docx|pptx [--cover] [--pictures=N]`, the file on stdin, JSON on stdout), so
a file built to hang the reader or eat memory takes down only that process: the text worker
(app/services/paper_text.py) and the automatic check kill it after a time limit, cap its memory and give it no
secrets in its environment.

Nothing here touches the database, the network or the disk. The text is plain: control characters (and the NUL
bytes PostgreSQL refuses) become spaces, runs of spaces become one, and the whole is capped at MAX_CHARS. Scanned
papers have no text: they come back as empty pages.

The cover is the first page as a small WebP picture, COVER_WIDTH pixels wide, base64 in the JSON: a PDF's first page
rendered by PDFium, or the preview picture Word saves inside a .docx (docProps/thumbnail), when it has one. A file
that gives no cover still gives its text.

The pictures (`--pictures=N`, for services/check_targets.py) are up to N JPEGs, base64 in the JSON, at most
PICTURE_EDGE pixels a side: a PDF's first N pages rendered, or the first N pictures a Word or PowerPoint file holds,
with how many pages or pictures it has in all. One that can't be read is left out but counted, so a check that must
read a file whole fails closed."""

from __future__ import annotations

import base64
import io
import json
import re
import sys
import warnings
import zipfile
from html import unescape
from typing import Any

MAX_PAGES = 400  # pages read from a PDF; the rest stay unread
MEMORY_LIMIT = 1024 * 1024 * 1024  # bytes of address space the reader gives itself first (Linux; macOS ignores it)
MAX_CHARS = 300_000  # characters kept from a file (about 150 pages of an exam paper)
MAX_DOCX_XML = 20 * 1024 * 1024  # word/document.xml, unpacked: a bigger one is a zip bomb or not a paper

COVER_WIDTH = 360  # pixels: twice the widest card that shows a cover
COVER_MAX_HEIGHT = 720  # a page far taller than wide is cut to this
COVER_QUALITY = 72
COVER_MAX_BYTES = 256 * 1024
MAX_THUMBNAIL_BYTES = 4 * 1024 * 1024  # a .docx's preview picture, unpacked
MAX_PICTURE_PIXELS = 40_000_000  # more is a decompression bomb, not a preview

_CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]+")
_SPACES = re.compile(r"[ \t\r\xa0]+")
_BLANK_LINES = re.compile(r"\n\s*\n+")
# word/document.xml: a paragraph or line break ends a line; w:t holds the text.
_DOCX_BREAK = re.compile(r"</w:p>|<w:br\b[^>]*/>|<w:tab\b[^>]*/>")
_DOCX_TEXT = re.compile(r"<w:t(?:\s[^>]*)?>([^<]*)</w:t>")
# ppt/slides/slideN.xml: a paragraph ends a line; a:t holds the text.
_PPTX_BREAK = re.compile(r"</a:p>|<a:br\b[^>]*/>")
_PPTX_TEXT = re.compile(r"<a:t(?:\s[^>]*)?>([^<]*)</a:t>")
_SLIDE = re.compile(r"^ppt/slides/slide(\d+)\.xml$", re.IGNORECASE)
_SLIDE_TYPE = "application/vnd.openxmlformats-officedocument.presentationml.slide+xml"
MAX_SLIDES = 400
PICTURE_EDGE = 1568  # pixels: Claude reads no more than this a side
MAX_PICTURES = 20
MAX_MEDIA_BYTES = 20 * 1024 * 1024  # one picture inside a Word or PowerPoint file, unpacked
_MEDIA = (".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp")  # pictures the check can draw
# every kind of picture an Office file may hold, anywhere in it: counted, so one the check can't draw fails it closed
_ANY_PICTURE = (
    *_MEDIA,
    ".jpe",
    ".tif",
    ".tiff",
    ".svg",
    ".emf",
    ".wmf",
    ".emz",
    ".wmz",
    ".wdp",
    ".jxr",
    ".heic",
    ".ico",
)


class ExtractError(Exception):
    """The file can't be read: damaged, encrypted, or not what its name says."""


def clean(text: str) -> str:
    text = _CONTROL.sub(" ", text.replace("\f", " "))
    text = _SPACES.sub(" ", text)
    return _BLANK_LINES.sub("\n", text).strip()


def _capped(pages: list[str]) -> list[str]:
    out: list[str] = []
    room = MAX_CHARS
    for page in pages:
        if room <= 0:
            break
        out.append(page[:room])
        room -= len(out[-1])
    return out


def pdf_pages(data: bytes) -> list[str]:
    from pypdf import PdfReader
    from pypdf.errors import PyPdfError

    try:
        reader = PdfReader(io.BytesIO(data), strict=False)
        if reader.is_encrypted:
            raise ExtractError("the PDF is encrypted")
        pages: list[str] = []
        room = MAX_CHARS
        for page in reader.pages[:MAX_PAGES]:
            if room <= 0:
                break
            text = clean(page.extract_text() or "")
            pages.append(text)
            room -= len(text)
    except PyPdfError as e:
        raise ExtractError(f"pypdf: {type(e).__name__}") from e
    return _capped(pages)


def docx_pages(data: bytes) -> list[str]:
    """A Word file as one page (Word decides its pages when it lays the document out)."""
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            info = z.getinfo("word/document.xml")
            if info.file_size > MAX_DOCX_XML:
                raise ExtractError("the document is too big to read")
            xml = z.read(info).decode("utf-8", errors="replace")
    except (zipfile.BadZipFile, KeyError) as e:
        raise ExtractError("not a Word file") from e
    lines = (" ".join(_DOCX_TEXT.findall(part)) for part in _DOCX_BREAK.split(xml))
    text = clean("\n".join(unescape(line) for line in lines))
    return _capped([text])


def pptx_pages(data: bytes) -> list[str]:
    """A PowerPoint file, a page per slide, in the slides' order."""
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            slides = sorted(
                ((int(m.group(1)), info) for info in z.infolist() if (m := _SLIDE.match(info.filename))),
                key=lambda pair: pair[0],
            )[:MAX_SLIDES]
            if sum(info.file_size for _, info in slides) > MAX_DOCX_XML:
                raise ExtractError("the slides are too big to read")
            xmls = [z.read(info).decode("utf-8", errors="replace") for _, info in slides]
    except zipfile.BadZipFile as e:
        raise ExtractError("not a PowerPoint file") from e
    pages = []
    for xml in xmls:
        lines = (" ".join(_PPTX_TEXT.findall(part)) for part in _PPTX_BREAK.split(xml))
        pages.append(clean("\n".join(unescape(line) for line in lines)))
    return _capped(pages)


def slide_count(data: bytes) -> int | None:
    """How many slides a PowerPoint file has (pptx_pages reads MAX_SLIDES at most): the parts named as slides, and
    the parts its [Content_Types].xml calls slides. None when they disagree (a slide under another name, which
    pptx_pages wouldn't read) or the file can't be read: a whole read then fails closed."""
    from xml.etree import ElementTree

    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            named = [i.filename for i in z.infolist() if _SLIDE.match(i.filename)]
            info = z.getinfo("[Content_Types].xml")
            if info.file_size > MAX_DOCX_XML:
                return None
            # in this sandboxed child (time and memory limits); expat 2.4+ also caps entity expansion
            root = ElementTree.fromstring(z.read(info))  # noqa: S314
    except (zipfile.BadZipFile, KeyError, ElementTree.ParseError):
        return None
    if len({n.lower() for n in named}) != len(named):
        return None  # the same slide name twice (or in two cases): which one shows is the reader's guess
    typed = set()
    for el in root:
        tag, kind = el.tag.rsplit("}", 1)[-1], el.get("ContentType", "")
        if kind.lower() != _SLIDE_TYPE:
            continue
        if tag != "Override":
            return None  # slides by extension: any part could be one
        typed.add(el.get("PartName", "").lstrip("/").lower())
    return len(named) if typed <= {n.lower() for n in named} else None


READERS = {"pdf": pdf_pages, "docx": docx_pages, "pptx": pptx_pages}


# ── covers ───────────────────────────────────────────────────────────────────────────────────


def to_webp(picture: Any) -> bytes:
    """A PIL image as the cover: RGB, COVER_WIDTH wide (never enlarged), at most COVER_MAX_HEIGHT tall (cut from the
    top), WebP."""
    from PIL import Image

    img = picture.convert("RGB")
    if img.width > COVER_WIDTH:
        img = img.resize((COVER_WIDTH, max(1, round(img.height * COVER_WIDTH / img.width))), Image.Resampling.LANCZOS)
    if img.height > COVER_MAX_HEIGHT:
        img = img.crop((0, 0, img.width, COVER_MAX_HEIGHT))
    out = io.BytesIO()
    img.save(out, "WEBP", quality=COVER_QUALITY, method=4)
    data = out.getvalue()
    if len(data) > COVER_MAX_BYTES:
        raise ExtractError("the cover came out too big")
    return data


def pdf_cover(data: bytes) -> bytes | None:
    """The first page, rendered COVER_WIDTH pixels wide."""
    import pypdfium2 as pdfium

    doc = pdfium.PdfDocument(data)
    try:
        if len(doc) == 0:
            return None
        page = doc[0]
        width, height = page.get_size()
        if width <= 0 or height <= 0:
            return None
        scale = min(COVER_WIDTH / width, 4.0)
        picture = page.render(scale=scale, may_draw_forms=False).to_pil()
    finally:
        doc.close()
    return to_webp(picture)


def docx_cover(data: bytes) -> bytes | None:
    """The preview picture Word saved with the file (docProps/thumbnail.jpeg or .png), if any."""
    from PIL import Image

    with zipfile.ZipFile(io.BytesIO(data)) as z:
        names = [n for n in z.namelist() if n.lower() in ("docprops/thumbnail.jpeg", "docprops/thumbnail.png")]
        if not names:
            return None
        info = z.getinfo(names[0])
        if info.file_size > MAX_THUMBNAIL_BYTES:
            return None
        raw = z.read(info)
    Image.MAX_IMAGE_PIXELS = MAX_PICTURE_PIXELS
    with warnings.catch_warnings():
        warnings.simplefilter("error", Image.DecompressionBombWarning)
        picture = Image.open(io.BytesIO(raw), formats=("JPEG", "PNG"))
        picture.load()
    return to_webp(picture)


COVERS = {"pdf": pdf_cover, "docx": docx_cover}


def cover_of(fmt: str, data: bytes) -> tuple[str | None, str | None]:
    """(the cover as base64, None) or (None, why there is none)."""
    try:
        cover = COVERS[fmt](data)
    except Exception as e:  # anything PDFium or Pillow trips on: the text still counts
        return None, f"no cover ({type(e).__name__})"
    if cover is None:
        return None, "no cover in the file"
    return base64.b64encode(cover).decode("ascii"), None


# ── pictures for the check ───────────────────────────────────────────────────────────────────


def to_jpeg(picture: Any) -> bytes:
    """A PIL image as the check sends it: on white, at most PICTURE_EDGE a side, JPEG."""
    from PIL import Image

    picture.thumbnail((PICTURE_EDGE, PICTURE_EDGE))
    rgba = picture.convert("RGBA")
    flat = Image.new("RGB", rgba.size, "white")
    flat.paste(rgba, mask=rgba.getchannel("A"))
    out = io.BytesIO()
    flat.save(out, "JPEG", quality=80)
    return out.getvalue()


def pdf_pictures(data: bytes, n: int) -> tuple[list[bytes], int]:
    """The first n pages, rendered to fit PICTURE_EDGE, and how many pages it has."""
    import pypdfium2 as pdfium

    doc = pdfium.PdfDocument(data)
    try:
        out: list[bytes] = []
        for i in range(min(n, len(doc))):
            page = doc[i]
            width, height = page.get_size()
            if width <= 0 or height <= 0:
                continue
            scale = min(PICTURE_EDGE / max(width, height), 4.0)
            out.append(to_jpeg(page.render(scale=scale, may_draw_forms=False).to_pil()))
        return out, len(doc)
    finally:
        doc.close()


# the first bytes of picture files, whatever the part is named: PNG, JPEG, GIF, BMP, TIFF, WMF, RIFF (WebP), JPEG XR
_PICTURE_MAGIC = (
    b"\x89PNG",
    b"\xff\xd8\xff",
    b"GIF8",
    b"BM",
    b"II*\x00",
    b"MM\x00*",
    b"\xd7\xcd\xc6\x9a",
    b"RIFF",
    b"II\xbc",
)


# where an Office file keeps what it shows besides its text: pictures, video and sound, embedded objects, drawn ink
_SHOWN_FOLDERS = ("/media/", "/embeddings/", "/ink/", "/activex/")


def _is_picture_part(z: zipfile.ZipFile, info: zipfile.ZipInfo) -> bool:
    """A part of an Office file that shows something besides its text: a picture (by its name, or by its first bytes;
    an EMF says so at byte 40), or anything in its media, embeddings, ink or ActiveX folders (video, sound, objects,
    ink). The check draws only pictures, so any other such part keeps a file it must read whole held for a rep."""
    if info.is_dir():
        return False
    name = info.filename.lower()
    if name.endswith(_ANY_PICTURE):
        return True
    if "/ink/" in f"/{name}" and not name.endswith(".rels"):
        return True  # drawn ink is InkML (.xml): the check never draws it
    if any(folder in f"/{name}" for folder in _SHOWN_FOLDERS) and not name.endswith((".xml", ".rels")):
        return True
    if info.file_size < 8:
        return False
    try:
        with z.open(info) as f:
            head = f.read(48)
    except Exception:  # encrypted, an unknown compression, damaged: counted, so a whole read fails closed
        return True
    return head.startswith(_PICTURE_MAGIC) or head[40:44] == b" EMF"


def media_pictures(data: bytes, n: int) -> tuple[list[bytes], int]:
    """The first n pictures of an Office file, by their place in it, and how many pictures it holds anywhere, of any
    kind (one it couldn't draw, or a kind it doesn't draw, is left out of the first but counted in the second)."""
    from PIL import Image

    Image.MAX_IMAGE_PIXELS = MAX_PICTURE_PIXELS
    out: list[bytes] = []
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        every = [i for i in z.infolist() if _is_picture_part(z, i)]
        media = [i for i in every if i.filename.lower().endswith(_MEDIA)]
        for info in sorted(media, key=lambda i: i.filename):
            if len(out) >= n:
                break
            if info.file_size > MAX_MEDIA_BYTES:
                continue
            try:
                with warnings.catch_warnings():
                    warnings.simplefilter("error", Image.DecompressionBombWarning)
                    picture = Image.open(io.BytesIO(z.read(info)))
                    picture.load()
                if getattr(picture, "n_frames", 1) > 1:
                    continue  # animated: one frame wouldn't be all of it, so it counts as not drawn
                out.append(to_jpeg(picture))
            except Exception:  # noqa: S112 - a damaged or unknown picture is left out; the rest still count
                continue
    return out, len(every)


def pictures_of(fmt: str, data: bytes, n: int) -> tuple[list[str], int | None, str | None]:
    """(up to n pictures as base64 JPEG, how many the file has, None) or ([], None, why there are none)."""
    try:
        if fmt == "pdf":
            found, total = pdf_pictures(data, n)
        else:
            found, total = media_pictures(data, n)
    except Exception as e:  # anything PDFium or Pillow trips on: the text still counts
        return [], None, f"no pictures ({type(e).__name__})"
    return [base64.b64encode(p).decode("ascii") for p in found], total, None


def limit_memory() -> None:
    """Caps this process's address space at MEMORY_LIMIT, before any file is read. Set here, in the child, rather than
    with subprocess's preexec_fn, which isn't safe in a parent with threads (the API runs the check on its thread
    pool)."""
    try:
        import resource

        resource.setrlimit(resource.RLIMIT_AS, (MEMORY_LIMIT, MEMORY_LIMIT))
    except (ImportError, ValueError, OSError):
        pass


def main(argv: list[str]) -> int:
    if sys.platform == "linux" and __name__ == "__main__":
        limit_memory()
    flags = set(argv[1:])
    pictures = 0
    for flag in [f for f in flags if f.startswith("--pictures=")]:
        flags.discard(flag)
        count = flag.removeprefix("--pictures=")
        pictures = min(int(count), MAX_PICTURES) if count.isdigit() else -1
    if not argv or argv[0] not in READERS or not flags <= {"--cover"} or pictures < 0:
        usage = f"{'|'.join(READERS)} [--cover] [--pictures=N]"
        print(f"usage: python -m app.services.text_extract {usage} < file", file=sys.stderr)
        return 2
    fmt = argv[0]
    data = sys.stdin.buffer.read()
    out: dict[str, Any] = {}
    if "--cover" in flags:
        out["cover"], out["cover_error"] = cover_of(fmt, data)
    if pictures:
        out["pictures"], out["pictures_total"], out["pictures_error"] = pictures_of(fmt, data, pictures)
        out["pages_total"] = slide_count(data) if fmt == "pptx" else None
    try:
        out["pages"] = READERS[fmt](data)
    except ExtractError as e:
        out["error"] = str(e)
    except Exception as e:  # anything pypdf trips on in a damaged file
        out["error"] = f"unreadable ({type(e).__name__})"
    json.dump(out, sys.stdout)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
