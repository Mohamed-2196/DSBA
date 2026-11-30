"""What the automatic check (app/services/forum/checks.py: its queue, runner, rules, daily cap, budget and Reports) does
for notes shared with a module and for students' library uploads. Each has its own switch, stored off.

A note shared with a module ('shared_note', the notes.auto-check switch), checked each time it is shared or updated:
- Read: its title, typed text (the first MAX_TEXT_CHARS) and the names of its files; its pictures, each in full (more
  than NOTE_PICTURES, or more frames than MAX_IMAGES, and it can't be checked); its handwriting, drawn as pictures
  (the first INK_SHEETS sheets); and its PDF, Word, PowerPoint and plain-text files (read_file: MAX_TEXT_CHARS of
  their text in all; a PDF, Word or PowerPoint file is held, so every page or picture of it is read, up to
  HELD_FILE_PAGES, or it can't be checked), MAX_IMAGES pictures in all. Other files (Excel,
  old Office formats) aren't read: they stay up, as files do.
- While it is checked, its pictures and the files it reads as pages (HELD_FILES: PDF, Word, PowerPoint) are held from
  its readers (`check_state` 'checking'): they show once Claude finds it clear, as forum pictures do (fail closed).
  Its text and other files stay up (fail open).
- Flagged as a student who may need help (checks.LEFT_UP): its words stay up, its pictures wait, and a rep is told
  in Reports.
- Flagged otherwise: the copy is hidden from the module (as a rep would hide it, with no rep; `check_state` 'held',
  so its writer reads that the check hid it), its writer is told, and it goes to Reports as a report from the Hub.
  Unchecked (no key, the cap, an error): it stays up, its pictures stay held ('held') and it goes to Reports. A
  rep decides there (decide()): dismissed shows it all, resolved hides it.
- Not checked: a copy its writer stopped sharing, one already hidden, or one shared by someone who may moderate
  shared notes (library.manage).

A student's library upload waiting for review ('library_item', the library.auto-check switch): its title,
description, author, file name and file (a picture, or as a shared note's files) are read while it is pending. The
verdict is only shown to library managers in the review queue (check_of()): a person still publishes or rejects every
upload, so nothing is hidden or reported by it. An edit by its uploader while it waits queues it again. Library
managers' own uploads are published at once and never checked."""

from __future__ import annotations

import io
import json
import math
import time
import uuid
from typing import TYPE_CHECKING, Any, Final

from PIL import Image, ImageDraw
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.access import Box, Feature
from app.core.time import utcnow
from app.models import (
    AuditEntry,
    CheckVerdict,
    ContentCheck,
    ItemSource,
    ItemStatus,
    LibraryItem,
    SharedNote,
    Upload,
    User,
)
from app.schemas.notes import SHEET_HEIGHT, SHEET_WIDTH
from app.services import access, audit
from app.services.notify import notify

if TYPE_CHECKING:
    from anthropic.types import ImageBlockParam, TextBlockParam

    from app.models import Report
    from app.services.forum.checks import Verdict

    Blocks = list[ImageBlockParam | TextBlockParam]

TARGETS: Final = ("shared_note", "library_item")
MAX_TEXT_CHARS: Final = 40_000  # of a note's typed text, or of one file: about 10,000 to 20,000 tokens
NOTE_PICTURES: Final = 10
INK_SHEETS: Final = 4
FILE_PICTURES: Final = 4  # pages or pictures of one file
NOTE_HELD_FILES: Final = 6  # PDF, Word and PowerPoint files in one note
HELD_FILE_PAGES: Final = 20  # of one such file: each page or picture is read, so one with more waits for a rep
NOTE_SECONDS: Final = 40  # reading one note's files (one more file may start before it ends): checks.READING_SECONDS
MAX_IMAGES: Final = 60  # pictures in one check, of every kind (below the API's 100); what is held must fit
MAX_FILE_BYTES: Final = 60 * 1024 * 1024
READ_SECONDS: Final = 30  # the reader's time for one file
NOTEBOOK_BYTES: Final = 5 * 1024 * 1024  # a notebook parsed in the API: bigger ones are read as raw text
TEXT_FILES: Final = ("txt", "csv", "r", "ipynb")  # read as text, here (a notebook's cell sources only)
INK_SCALE: Final = 0.75  # a sheet drawn at 600 x 840 pixels


def _ext(file_name: str | None) -> str:
    stem, dot, ext = (file_name or "").rpartition(".")
    return ext.lower() if dot and stem else ""


def _is_picture(up: Upload) -> bool:
    return (up.content_type or "").startswith("image/")


HELD_FILES: Final = ("pdf", "docx", "pptx")  # files the check reads as pages: held with the pictures


def held_file(up: Upload) -> bool:
    """Whether readers wait for the check before they see this file of a shared note: a picture, or a file shown as
    pages (a picture saved as a PDF mustn't get round the hold)."""
    return _is_picture(up) or _ext(up.file_name) in HELD_FILES


def _moderates_notes(user: User) -> bool:
    return access.can(user, Box.library_manage)


# ── queueing ─────────────────────────────────────────────────────────────────────────────────


def queue_shared_note(db: Session, share: SharedNote, user: User) -> bool:
    """A copy just shared or updated: queued, its pictures held from readers until it is checked, while the switch is
    on, the copy is shown and its writer doesn't moderate shared notes. A hidden copy is left as it is (a rep decides
    on it); otherwise nothing is held. Whether it was queued. The caller commits."""
    from app.services.forum import checks

    if share.hidden:
        return False
    if _moderates_notes(user) or not checks.on(db, Feature.notes_auto_check):
        if share.check_state == "checking":  # pictures that wait for a rep ('held') stay held
            share.check_state = None
        return False
    share.check_state = "checking"
    db.flush()
    checks.queue(db, "shared_note", share.id)
    return True


def queue_library_item(db: Session, item: LibraryItem) -> bool:
    """A student's upload waiting for review: queued, while the switch is on. Whether it was queued. The caller
    commits."""
    from app.services.forum import checks

    if (
        item.status != ItemStatus.pending
        or item.source != ItemSource.file
        or not checks.on(db, Feature.library_auto_check)
    ):
        return False
    db.flush()
    checks.queue(db, "library_item", item.id)
    return True


# ── running ──────────────────────────────────────────────────────────────────────────────────


def subject(db: Session, target_type: str, target_id: uuid.UUID) -> SharedNote | LibraryItem | None:
    """The copy or the upload, or None when there's nothing to check any more."""
    if target_type == "shared_note":
        share = db.get(SharedNote, target_id, populate_existing=True)
        if share is None or share.withdrawn_at is not None or share.hidden:
            return None
        return share
    item = db.get(LibraryItem, target_id, populate_existing=True)
    if item is None or item.status != ItemStatus.pending or item.source != ItemSource.file:
        return None
    return item


def switched_off(found: SharedNote | LibraryItem) -> None:
    """The switch went off while it waited: a copy's pictures show."""
    if isinstance(found, SharedNote):
        found.check_state = None


def content(db: Session, found: SharedNote | LibraryItem) -> Blocks:
    """What Claude reads (module docstring). Raises CheckError."""
    if isinstance(found, SharedNote):
        return _note_content(db, found)
    return _library_content(found)


def _clip(text: str) -> str:
    return text if len(text) <= MAX_TEXT_CHARS else text[:MAX_TEXT_CHARS] + "\n[… the rest isn't shown]"


def _attachment_names(doc: Any) -> list[str]:
    """The names of the files a note's text shows (its 'attachment' nodes)."""
    names: list[str] = []

    def walk(node: Any) -> None:
        if isinstance(node, dict):
            if node.get("type") == "attachment" and isinstance(node.get("attrs"), dict):
                name = node["attrs"].get("name")
                if isinstance(name, str) and name:
                    names.append(name)
            for child in node.get("content") or []:
                walk(child)

    walk(doc)
    return names


def _image_block(jpeg: bytes) -> ImageBlockParam:
    import base64

    return {
        "type": "image",
        "source": {"type": "base64", "media_type": "image/jpeg", "data": base64.standard_b64encode(jpeg).decode()},
    }


def ink_pictures(ink: list[dict[str, Any]], limit: int = INK_SHEETS) -> list[bytes]:
    """The handwriting on the first `limit` sheets that have any, each drawn on white as a JPEG."""
    out: list[bytes] = []
    width, height = round(SHEET_WIDTH * INK_SCALE), round(SHEET_HEIGHT * INK_SCALE)
    for page in ink[:limit]:
        sheet = Image.new("RGB", (width, height), "white")
        draw = ImageDraw.Draw(sheet, "RGBA")
        for stroke in page.get("strokes") or []:
            points = stroke.get("points") or []
            xy = [(points[i] * INK_SCALE, points[i + 1] * INK_SCALE) for i in range(0, len(points) - 2, 3)]
            color = str(stroke.get("color") or "#000000")
            try:
                rgb = Image.new("RGB", (1, 1), color).getpixel((0, 0))
            except ValueError:
                rgb = (0, 0, 0)
            assert isinstance(rgb, tuple)
            fill = (*rgb[:3], 90 if stroke.get("tool") == "highlighter" else 255)
            line = max(1, math.ceil(float(stroke.get("width") or 2) * INK_SCALE))
            if len(xy) == 1:
                x, y = xy[0]
                draw.ellipse((x - line, y - line, x + line, y + line), fill=fill)
            elif xy:
                draw.line(xy, fill=fill, width=line, joint="curve")
        buf = io.BytesIO()
        sheet.save(buf, "JPEG", quality=80)
        out.append(buf.getvalue())
    return out


def _read(key: str) -> bytes:
    from app.services.forum.checks import CheckError
    from app.services.storage import get_storage

    data = get_storage().read_head(key, MAX_FILE_BYTES + 1)
    if not data:
        raise CheckError("The file wasn't found in storage.")
    if len(data) > MAX_FILE_BYTES:
        raise CheckError("The file is too large to check.")
    return data


def notebook_text(data: bytes) -> str:
    """A Jupyter notebook's cells, their sources only (its outputs are mostly base64 pictures and logs); the start of
    the raw file when it isn't a notebook or is too big to parse here (NOTEBOOK_BYTES)."""
    raw = data[:NOTEBOOK_BYTES].decode("utf-8", errors="replace")
    if len(data) > NOTEBOOK_BYTES:
        return raw[: MAX_TEXT_CHARS * 4]
    try:
        cells = json.loads(raw).get("cells")
    except (ValueError, AttributeError, TypeError, RecursionError):
        return raw[: MAX_TEXT_CHARS * 4]
    if not isinstance(cells, list):
        return raw[: MAX_TEXT_CHARS * 4]
    out = []
    for cell in cells:
        source = cell.get("source") if isinstance(cell, dict) else None
        out.append("".join(source) if isinstance(source, list) else str(source or ""))
    return "\n\n".join(out)


def file_content(
    file_name: str | None, data: bytes, pictures: int = FILE_PICTURES, *, whole: bool = False
) -> tuple[str, list[bytes]] | None:
    """A file's text (the first MAX_TEXT_CHARS) and up to `pictures` of its pages or pictures, read in the sandboxed
    reader; None for a kind of file Claude isn't given. Raises CheckError when it can't be read."""
    from app.services import paper_text
    from app.services.forum.checks import CheckError
    from app.services.text_extract import READERS

    ext = _ext(file_name)
    if ext == "ipynb":
        return _clip(notebook_text(data)), []
    if ext in TEXT_FILES:
        return _clip(data[: MAX_TEXT_CHARS * 4].decode("utf-8", errors="replace")), []
    if ext not in READERS:
        return None
    try:
        reading = paper_text.read_file(ext, data, cover=False, pictures=pictures, time_limit=READ_SECONDS)
    except paper_text.ReadError as e:
        raise CheckError(f"The file couldn't be read ({e}).") from None
    if whole and (reading.pictures_total is None or reading.pictures_total > len(reading.pictures)):
        raise CheckError(f"It has a file with more pages or pictures than the check reads ({pictures}).")
    text = "\n\n".join(f"[page {i}]\n{page}" for i, page in enumerate(reading.pages, 1) if page.strip())
    if whole and ext == "pptx" and (reading.pages_total is None or reading.pages_total > len(reading.pages)):
        raise CheckError("It has a PowerPoint file with more slides than the check reads.")
    if whole and ext != "pdf" and len(text) > MAX_TEXT_CHARS:  # a PDF's pages are all seen; a Word file's aren't
        raise CheckError("It has a Word or PowerPoint file longer than the check reads.")
    return _clip(text), reading.pictures


def _note_content(db: Session, share: SharedNote) -> Blocks:
    from app.services.forum import checks

    blocks: Blocks = []
    parts: list[tuple[str, str]] = [("title", share.title or "(no title)"), ("text", _clip(share.text or ""))]
    names = _attachment_names(share.doc)
    if names:
        parts.append(("file-names", "\n".join(names)))
    ups = list(db.scalars(select(Upload).where(Upload.id.in_(share.uploads or []))))
    order = {u: i for i, u in enumerate(share.uploads or [])}
    ups.sort(key=lambda u: order.get(u.id, 0))
    # Its pictures first, each in full (every frame the check reads): they are held until checked, so one that
    # doesn't fit makes the whole check fail closed rather than pass unread.
    pictures = [u for u in ups if _is_picture(u)]
    if len(pictures) > NOTE_PICTURES:
        raise checks.CheckError(f"It shows more than {NOTE_PICTURES} pictures, more than the check reads.")
    for up in pictures:
        blocks += checks.image_content(_read(up.storage_key))[:-1]  # its blocks without the question
    if len(blocks) > MAX_IMAGES:
        raise checks.CheckError("Its pictures hold more frames than the check reads.")
    # Then the files shown as pages, which are held too: each must be read (pages up to FILE_PICTURES), or the check
    # fails closed. Then what stays up while it is checked, as far as there is room and time: handwriting, then the
    # other files.
    files = [u for u in ups if not _is_picture(u)]
    held, other = [u for u in files if held_file(u)], [u for u in files if not held_file(u)]
    if len(held) > NOTE_HELD_FILES:
        raise checks.CheckError(f"It shows more than {NOTE_HELD_FILES} PDF, Word or PowerPoint files.")
    deadline = time.monotonic() + NOTE_SECONDS
    text_room = MAX_TEXT_CHARS
    for up in held:
        if len(blocks) >= MAX_IMAGES or time.monotonic() > deadline:
            raise checks.CheckError("Its files have more pages than the check reads in one go.")
        room = min(HELD_FILE_PAGES, MAX_IMAGES - len(blocks))
        read = file_content(up.file_name, _read(up.storage_key), room, whole=True)  # every page, or held for a rep
        assert read is not None  # HELD_FILES are all readers' formats
        text, pages = read
        if _ext(up.file_name) != "pdf" and len(text) > text_room:  # its text is all Claude sees of it: all of it
            raise checks.CheckError("Its Word and PowerPoint files are longer than the check reads.")
        if text.strip():
            parts.append(("file", text[: max(text_room, 2_000)]))
            text_room -= len(text)
        blocks += [_image_block(p) for p in pages]
    ink = ink_pictures(share.ink or [], max(0, min(INK_SHEETS, MAX_IMAGES - len(blocks))))
    blocks += [_image_block(p) for p in ink]
    for up in other:
        if text_room <= 0 or time.monotonic() > deadline:
            break  # files that stay up anyway: the rest isn't read
        read = file_content(up.file_name, _read(up.storage_key), 0)
        if read is not None and read[0].strip():
            parts.append(("file", read[0][:text_room]))
            text_room -= len(read[0])
    what = "A note a student shared with their module's students"
    if blocks:
        what += " (its pictures, then its files' pages, then its handwriting drawn as pictures)"
    return [*blocks, checks.tagged(what, parts)]


def _library_content(item: LibraryItem) -> Blocks:
    from app.services.forum import checks

    parts: list[tuple[str, str]] = [
        ("title", item.title),
        ("description", item.description or ""),
        ("author", item.author_name or ""),
        ("file-name", item.file_name or ""),
    ]
    blocks: Blocks = []
    if not item.storage_key:
        raise checks.CheckError("The file wasn't found in storage.")
    data = _read(item.storage_key)
    if (item.content_type or "").startswith("image/"):
        blocks = checks.image_content(data)[:-1]
    else:
        read = file_content(item.file_name, data)
        if read is None:
            raise checks.CheckError(f"Claude isn't given .{_ext(item.file_name) or 'unknown'} files: a person looks.")
        text, pages = read
        parts.append(("file", text))
        blocks = [_image_block(p) for p in pages]
    what = f"A file a student uploaded to the library ({item.kind}), waiting for a student rep's review"
    return [*blocks, checks.tagged(what, parts)]


# ── outcomes ─────────────────────────────────────────────────────────────────────────────────


def _title(share: SharedNote) -> str:
    return f"“{share.title}”" if share.title else "your shared note"


def finish(db: Session, found: SharedNote | LibraryItem, v: Verdict) -> None:
    """Acts on the verdict (module docstring). The caller commits."""
    from app.services import shared_notes
    from app.services.forum import checks

    if not isinstance(found, SharedNote):
        return  # a library upload: the verdict waits for the reviewer (check_of)
    share = found
    if v.verdict == CheckVerdict.clear:
        share.check_state = None
        checks.close_stale_report(db, "shared_note", share.id)
        return
    checks.report(db, "shared_note", share.id, v)
    held = any(held_file(u) for u in db.scalars(select(Upload).where(Upload.id.in_(share.uploads or []))))
    if v.verdict == CheckVerdict.flagged and v.category in checks.LEFT_UP:
        share.check_state = "held" if held else None  # its words stay up for a student who may need help
        return
    if v.verdict != CheckVerdict.flagged:  # fail open for the text and files; its pictures stay held
        share.check_state = "held" if held else None
        if held:
            notify(
                db,
                share.user_id,
                "system",
                "Your shared pictures wait for a student rep",
                body=f"The Hub couldn't check the pictures and files in {_title(share)}, so a student rep will look "
                "at them first. Until then, only you and the reps can see them. Its text is up.",
                url=shared_notes.path(share),
                data={"sharedNoteId": str(share.id), "check": v.verdict.value},
            )
        return
    share.hidden, share.hidden_by, share.hidden_at, share.check_state = True, None, utcnow(), "held"
    audit.record(
        db,
        None,
        "shared_note.auto_hide",
        "shared_note",
        share.id,
        {"title": share.title, "moduleId": share.module_id, "category": v.category, "via": "check"},
    )
    notify(
        db,
        share.user_id,
        "system",
        "Your shared note is hidden for now",
        body=f"The Hub's automatic check wants a student rep to look at {_title(share)} first. Until then, only you "
        "and the reps can see it. Your note itself is unchanged.",
        url=shared_notes.path(share),
        data={"sharedNoteId": str(share.id), "check": "flagged"},
    )


def _hidden_by_check(db: Session, share: SharedNote) -> bool:
    """Whether the check was the last to hide or show the copy (its newest such audit entry is the check's hide), as
    the forum's checks._hidden_by_check: a rep's own hide stays theirs even after their account is deleted."""
    last = db.scalar(
        select(AuditEntry.action)
        .where(
            AuditEntry.target_type == "shared_note",
            AuditEntry.target_id == str(share.id),
            AuditEntry.action.in_(("shared_note.auto_hide", "shared_note.hide", "shared_note.show")),
        )
        .order_by(AuditEntry.id.desc())
        .limit(1)
    )
    return last == "shared_note.auto_hide"


def decide(db: Session, user: User, report: Report, show: bool, ip: str | None, reason: str | None) -> None:
    """A rep closes a report from the Hub about a shared note. A copy a rep has hidden since is left as the rep left
    it. Dismissed: a copy the check hid is shown again, and pictures it holds show; its writer is told. Resolved: it is
    hidden (or stays hidden) as a rep hides it, and its writer is told why. Library uploads have no report. The caller
    commits."""
    from app.schemas.notes import HideRequest
    from app.services import shared_notes
    from app.services.forum import checks

    if report.target_type != "shared_note":
        return
    share = db.get(SharedNote, report.target_id, with_for_update=True)
    if share is None or share.withdrawn_at is not None:
        return
    by_check = share.hidden and _hidden_by_check(db, share)
    if share.hidden and not by_check:
        return  # a rep hid it since: it stays as the rep left it
    if show:
        was = (share.hidden, share.check_state)
        share.hidden, share.hidden_at = False, None
        if share.check_state == "held":  # 'checking' is a newer share's check, still running: it decides
            share.check_state = None
        if (share.hidden, share.check_state) == was:
            return
        audit.record(db, user, "shared_note.show", "shared_note", share.id, {"title": share.title, "via": "report"}, ip)
        notify(
            db,
            share.user_id,
            "system",
            f"{_title(share)[0].upper()}{_title(share)[1:]} is up in full",
            body=checks.BACK_UP,
            url=shared_notes.path(share),
            actor=user,
            data={"sharedNoteId": str(share.id)},
        )
        return
    share.check_state = None
    share.hidden = False  # hidden below by the rep, so their reason reaches the writer
    shared_notes.set_hidden(db, user, share.id, True, HideRequest(reason=(reason or "")[:500]), ip)


def hub_note(db: Session, share: SharedNote) -> str | None:
    """What the check found, as the open report from the Hub about the copy says it (for the reps on its page)."""
    from app.services.forum import checks

    report = checks.open_hub_report(db, "shared_note", share.id)
    return report.note if report is not None else None


def held_uploads(db: Session, share: SharedNote) -> list[uuid.UUID]:
    """The copy's uploads that wait for the check while it holds them (held_file), in the copy's order."""
    if share.check_state is None or not share.uploads:
        return []
    found = {u.id: u for u in db.scalars(select(Upload).where(Upload.id.in_(share.uploads)))}
    return [i for i in share.uploads if i in found and held_file(found[i])]


def check_of(db: Session, items: list[LibraryItem]) -> dict[uuid.UUID, ContentCheck]:
    """The automatic check of each of these pending uploads that has one (for library managers)."""
    ids = [i.id for i in items if i.status == ItemStatus.pending]
    if not ids:
        return {}
    rows = db.scalars(
        select(ContentCheck).where(ContentCheck.target_type == "library_item", ContentCheck.target_id.in_(ids))
    )
    return {r.target_id: r for r in rows}
