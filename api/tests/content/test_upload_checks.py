"""The automatic check of students' library uploads waiting for review (library.auto-check,
app/services/check_targets.py), with stand-in answers from Claude: nothing here reaches the network. A person still
publishes or rejects every upload; the check only tells the reviewers what it found."""

from __future__ import annotations

import io
import zipfile
from collections.abc import Callable, Iterator
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import ContentCheck, Notification, Report, User
from app.services import check_targets, paper_text
from app.services.forum import checks
from tests.community.test_auto_check import Harness, Stub, answer, png
from tests.content.conftest import API
from tests.content.pdfs import make_docx, make_pdf
from tests.content.test_paper_text import reader_here  # noqa: F401 - the reader, run in this process

Clients = Callable[..., TestClient]
Share = Callable[..., dict[str, Any]]

pytestmark = pytest.mark.usefixtures("reader_here")


@pytest.fixture
def harness(app: FastAPI, db: Session, set_feature: Callable[..., None]) -> Iterator[Harness]:
    set_feature("library.auto-check", "everyone")
    h = Harness(Stub(), db, get_settings().model_copy())

    def run_after() -> None:
        if h.inline:
            h.run()

    app.dependency_overrides[checks.runner] = lambda: run_after
    yield h
    app.dependency_overrides.pop(checks.runner, None)


def pending_queue(rep: TestClient) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = rep.get(f"{API}/library/items", params={"status": "pending"}).json()["items"]
    return items


def test_the_review_queue_shows_what_the_check_found(
    harness: Harness, client_for: Clients, student: User, moderator: User, share_file: Share, db: Session
) -> None:
    harness.stub.answers.append(answer("flag", "exam_leak", "It offers answers to tomorrow's exam."))
    me = client_for(student)
    item = share_file(me, title="ST2187 answers for tomorrow", body=make_pdf(["Q1 answer: 0.42"]))
    assert item["status"] == "pending"
    assert item["check"] is None  # only reviewers see it

    [queued] = pending_queue(client_for(moderator))
    assert queued["check"] == {
        "state": "flagged",
        "label": "answers to a live exam",
        "reason": "It offers answers to tomorrow's exam.",
    }
    assert queued["status"] == "pending"  # nothing is decided by the check
    assert db.scalar(select(Report)) is None
    assert db.scalar(select(Notification).where(Notification.user_id == student.id)) is None
    assert me.get(f"{API}/library/items/{item['id']}").json()["check"] is None


def test_what_goes_to_claude_is_the_uploads_words_and_its_file(
    harness: Harness, client_for: Clients, student: User, share_file: Share
) -> None:
    share_file(
        client_for(student),
        title="Regression notes",
        description="Week 4 <b>summary</b>",
        name="week-4.docx",
        content_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        body=make_docx(["Least squares", "R squared"]),
    )
    [sent] = harness.stub.sent
    [text] = [b["text"] for b in sent["messages"][0]["content"] if b["type"] == "text"]
    for words in ("Regression notes", "Week 4 &lt;b&gt;summary&lt;/b&gt;", "week-4.docx", "Least squares\nR squared"):
        assert words in text
    assert "library" in text


def test_a_picture_upload_is_sent_as_a_picture(
    harness: Harness, client_for: Clients, student: User, share_file: Share
) -> None:
    share_file(client_for(student), title="Whiteboard photo", name="board.png", content_type="image/png", body=png())
    [sent] = harness.stub.sent
    assert [b["type"] for b in sent["messages"][0]["content"]] == ["image", "text"]


def test_a_kind_of_file_claude_isnt_given_is_marked_for_a_person(
    harness: Harness, client_for: Clients, student: User, moderator: User, share_file: Share
) -> None:
    share_file(
        client_for(student),
        title="Grades sheet",
        name="sheet.xlsx",
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        body=b"PK\x03\x04" + b"\x00" * 60,
    )
    assert harness.stub.sent == []
    [queued] = pending_queue(client_for(moderator))
    assert queued["check"]["state"] == "unchecked"
    assert ".xlsx" in queued["check"]["reason"]


def test_while_claude_reads_it_the_queue_says_so(
    harness: Harness, client_for: Clients, student: User, moderator: User, share_file: Share
) -> None:
    harness.inline = False
    share_file(client_for(student), body=make_pdf(["Notes"]))
    [queued] = pending_queue(client_for(moderator))
    assert queued["check"] == {"state": "checking", "label": None, "reason": None}
    harness.run()
    [queued] = pending_queue(client_for(moderator))
    assert queued["check"]["state"] == "clear"


def test_an_edit_while_it_waits_checks_it_again(
    harness: Harness, client_for: Clients, student: User, share_file: Share
) -> None:
    me = client_for(student)
    item = share_file(me, body=make_pdf(["Notes"]))
    assert me.patch(f"{API}/library/items/{item['id']}", json={"title": "Chapter 3 notes"}).status_code == 200
    assert len(harness.stub.sent) == 1  # nothing changed: not sent again
    assert me.patch(f"{API}/library/items/{item['id']}", json={"title": "Something else"}).status_code == 200
    assert len(harness.stub.sent) == 2


def test_reps_uploads_and_switched_off_uploads_are_not_checked(
    client_for: Clients,
    student: User,
    moderator: User,
    share_file: Share,
    set_feature: Callable[..., None],
    harness: Harness,
    db: Session,
) -> None:
    assert share_file(client_for(moderator))["status"] == "published"
    set_feature("library.auto-check", "off")
    set_feature("forum.auto-check", "everyone")  # the forum's switch doesn't count for the library
    share_file(client_for(student))
    assert harness.stub.sent == []
    assert db.scalar(select(ContentCheck)) is None


def test_a_reviewed_upload_is_not_checked_any_more(
    harness: Harness, client_for: Clients, student: User, moderator: User, share_file: Share
) -> None:
    harness.inline = False
    item = share_file(client_for(student))
    rep = client_for(moderator)
    assert rep.post(f"{API}/library/items/{item['id']}/review", json={"decision": "publish"}).status_code == 200
    harness.run()
    assert harness.stub.sent == []


# ── reading files ────────────────────────────────────────────────────────────────────────────


def make_pptx(slides: list[str], pictures: int = 0) -> bytes:
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        for i, words in enumerate(slides, 1):
            z.writestr(f"ppt/slides/slide{i}.xml", f"<p:sld><a:p><a:r><a:t>{words}</a:t></a:r></a:p></p:sld>")
        for i in range(pictures):
            z.writestr(f"ppt/media/image{i}.png", png())
    return out.getvalue()


def test_powerpoint_slides_are_read_in_order_with_their_pictures() -> None:
    slides = [f"Slide {i}" for i in range(1, 12)]
    reading = paper_text.read_file("pptx", make_pptx(slides, pictures=3), cover=False, pictures=2)
    assert reading.pages == slides  # slide10 after slide9, not after slide1
    assert len(reading.pictures) == 2
    assert reading.pictures_total == 3  # how many it holds, so a held file can be read whole or not at all
    assert all(p.startswith(b"\xff\xd8") for p in reading.pictures)  # JPEG


def test_a_pdfs_first_pages_are_rendered_for_the_check() -> None:
    reading = paper_text.read_file("pdf", make_pdf(["One", "Two", "Three"]), cover=False, pictures=2)
    assert reading.pages == ["One", "Two", "Three"]
    assert (len(reading.pictures), reading.pictures_total) == (2, 3)


def test_a_file_that_must_be_read_whole_but_has_more_pages_fails_closed() -> None:
    pdf = make_pdf([f"Page {i}" for i in range(5)])
    with pytest.raises(checks.CheckError, match="more pages"):
        check_targets.file_content("long.pdf", pdf, 4, whole=True)
    text, pages = check_targets.file_content("long.pdf", pdf, 5, whole=True) or ("", [])
    assert len(pages) == 5
    assert "Page 4" in text


def test_a_notebook_is_read_as_its_cells(tmp_path: Any) -> None:
    nb = b'{"cells": [{"source": ["import pandas\\n", "df.head()"], "outputs": [{"data": {"image/png": "AAAA"}}]}]}'
    assert check_targets.notebook_text(nb) == "import pandas\ndf.head()"
    assert check_targets.notebook_text(b"not json") == "not json"


def test_file_content_reads_text_files_here_and_skips_what_it_cant_read() -> None:
    read = check_targets.file_content("data.csv", b"a,b\n1,2\n")
    assert read == ("a,b\n1,2\n", [])
    assert check_targets.file_content("old.doc", b"\xd0\xcf\x11\xe0") is None
    with pytest.raises(checks.CheckError, match="couldn't be read"):
        check_targets.file_content("broken.pdf", b"%PDF-1.4 not really")


def test_an_office_files_pictures_are_counted_by_their_bytes_and_animated_ones_arent_drawn() -> None:
    out = io.BytesIO()
    frames = [Image.new("RGB", (10, 10), c) for c in ("red", "blue")]
    gif = io.BytesIO()
    frames[0].save(gif, "GIF", save_all=True, append_images=frames[1:])
    with zipfile.ZipFile(out, "w") as z:
        z.writestr("ppt/slides/slide1.xml", "<p:sld><a:p><a:r><a:t>Hi</a:t></a:r></a:p></p:sld>")
        z.writestr("ppt/media/image1.png", png())
        z.writestr("ppt/embeddings/blob.bin", png())  # a picture under another name
        z.writestr("ppt/media/anim.gif", gif.getvalue())
    reading = paper_text.read_file("pptx", out.getvalue(), cover=False, pictures=10)
    assert (len(reading.pictures), reading.pictures_total) == (1, 3)


def test_video_sound_and_ink_in_an_office_file_keep_it_waiting() -> None:
    """The check draws only pictures: anything else an Office file shows makes a whole read fail closed."""
    for part, body in (
        ("ppt/media/media1.mp4", b"\x00\x00\x00\x18ftypmp42" + b"\x00" * 40),
        ("ppt/media/audio1.m4a", b"\x00\x00\x00\x18ftypM4A " + b"\x00" * 40),
        ("ppt/ink/ink1.xml", b'<inkml:ink xmlns:inkml="http://www.w3.org/2003/InkML"/>'),
        ("ppt/embeddings/oleObject1.bin", b"\xd0\xcf\x11\xe0" + b"\x00" * 60),
    ):
        out = io.BytesIO()
        with zipfile.ZipFile(out, "w") as z:
            z.writestr("ppt/slides/slide1.xml", "<p:sld><a:p><a:r><a:t>Hi</a:t></a:r></a:p></p:sld>")
            z.writestr("ppt/media/image1.png", png())
            z.writestr(part, body)
        reading = paper_text.read_file("pptx", out.getvalue(), cover=False, pictures=10)
        assert (len(reading.pictures), reading.pictures_total) == (1, 2), part
        with pytest.raises(checks.CheckError):
            check_targets.file_content("deck.pptx", out.getvalue(), 10, whole=True)


def test_a_word_file_read_whole_must_fit_the_text_the_check_reads() -> None:
    long = make_docx(["word " * 2_000] * 6)  # about 60,000 characters
    with pytest.raises(checks.CheckError, match="longer"):
        check_targets.file_content("essay.docx", long, 4, whole=True)
    assert check_targets.file_content("essay.docx", long, 4) is not None  # a library upload: a rep reads it whole


def test_a_folder_entry_isnt_a_picture_and_a_deck_past_the_slides_read_waits(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.services import text_extract

    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        z.writestr(zipfile.ZipInfo("ppt/media/"), b"")  # a folder entry some zip tools write
        z.writestr("ppt/media/image1.png", png())
        for i in range(1, 4):
            z.writestr(f"ppt/slides/slide{i}.xml", f"<p:sld><a:p><a:r><a:t>S{i}</a:t></a:r></a:p></p:sld>")
        z.writestr("[Content_Types].xml", content_types([f"ppt/slides/slide{i}.xml" for i in range(1, 4)]))
    deck = out.getvalue()
    reading = paper_text.read_file("pptx", deck, cover=False, pictures=10)
    assert (len(reading.pictures), reading.pictures_total, reading.pages_total) == (1, 1, 3)
    assert check_targets.file_content("deck.pptx", deck, 10, whole=True) is not None
    monkeypatch.setattr(text_extract, "MAX_SLIDES", 2)
    with pytest.raises(checks.CheckError, match="more slides"):
        check_targets.file_content("deck.pptx", deck, 10, whole=True)


def content_types(slides: list[str]) -> str:
    slide = "application/vnd.openxmlformats-officedocument.presentationml.slide+xml"
    overrides = "".join(f'<Override PartName="/{p}" ContentType="{slide}"/>' for p in slides)
    return f'<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">{overrides}</Types>'


def test_a_slide_under_another_name_keeps_the_deck_waiting() -> None:
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        z.writestr("ppt/slides/slide1.xml", "<p:sld><a:p><a:r><a:t>Hi</a:t></a:r></a:p></p:sld>")
        z.writestr("ppt/hidden/extra.xml", "<p:sld><a:p><a:r><a:t>Unread</a:t></a:r></a:p></p:sld>")
        z.writestr("[Content_Types].xml", content_types(["ppt/slides/slide1.xml", "ppt/hidden/extra.xml"]))
    with pytest.raises(checks.CheckError, match="more slides"):
        check_targets.file_content("deck.pptx", out.getvalue(), 10, whole=True)
