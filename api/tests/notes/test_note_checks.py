"""The automatic check of notes shared with a module (notes.auto-check, app/services/check_targets.py), with stand-in
answers from Claude: nothing here reaches the network. Its pictures wait for the check (fail closed); its text and
files stay up (fail open); what it flags is hidden and goes to Reports, where a rep decides."""

from __future__ import annotations

import base64
import io
import json
from collections.abc import Callable, Iterator
from contextlib import nullcontext
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import AuditEntry, ContentCheck, Module, Notification, Report, SharedNote, User
from app.services import check_targets
from app.services.forum import checks
from tests.community.test_auto_check import Harness, Stub, answer, png
from tests.content.pdfs import make_pdf
from tests.content.test_paper_text import reader_here  # noqa: F401 - the reader, run in this process
from tests.core.helpers import upload
from tests.notes.test_notes import doc, ink, new_note, picture_doc, stroke

API = "/api/v1"
ClientFor = Callable[..., TestClient]
MakeUser = Callable[..., User]


@pytest.fixture(autouse=True)
def sharing_on(set_feature: Callable[..., None]) -> None:
    set_feature("notes.share", "everyone")


@pytest.fixture
def harness(app: FastAPI, db: Session, set_feature: Callable[..., None]) -> Iterator[Harness]:
    """notes.auto-check on (the forum's switch stays off), and Claude replaced by a stand-in that the run after the
    request uses with the test's own session."""
    set_feature("notes.auto-check", "everyone")
    h = Harness(Stub(), db, get_settings().model_copy())

    def run_after() -> None:
        if h.inline:
            h.run()

    app.dependency_overrides[checks.runner] = lambda: run_after
    yield h
    app.dependency_overrides.pop(checks.runner, None)


def share(c: TestClient, note: dict[str, Any], status: int = 200) -> dict[str, Any]:
    r = c.put(f"{API}/notes/{note['id']}/share", json={})
    assert r.status_code == status, r.text
    out: dict[str, Any] = r.json()
    return out


def picture_note(
    c: TestClient, storage: Any, module: Module, *, body: bytes | None = None
) -> tuple[dict[str, Any], str]:
    picture = upload(c, storage, purpose="note_file", name="board.png", content_type="image/png", body=body or png())
    return new_note(c, doc=picture_doc(picture), moduleId=module.id, title="Whiteboard"), picture


def picture_status(c: TestClient, shared: dict[str, Any], picture: str) -> int:
    return c.get(f"{API}/shared-notes/{shared['id']}/files/{picture}", follow_redirects=False).status_code


def hub_reports(db: Session) -> list[Report]:
    return list(db.scalars(select(Report).where(Report.reporter_id.is_(None)).order_by(Report.created_at)))


def copy_of(db: Session, shared: dict[str, Any]) -> SharedNote:
    row = db.get(SharedNote, shared["id"], populate_existing=True)
    assert row is not None
    return row


def rep_client(client_for: ClientFor, make_user: MakeUser) -> TestClient:
    return client_for(make_user(name="Maryam Rep", roles=("student", "rep"), year=3))


# ── reading and holding ──────────────────────────────────────────────────────────────────────


def test_a_clean_note_shows_its_pictures_once_checked(
    harness: Harness, client_for: ClientFor, make_user: MakeUser, module: Module, storage: Any, db: Session
) -> None:
    c = client_for(make_user())
    note, picture = picture_note(c, storage, module)
    shared = share(c, note)

    assert shared["check"] == "checking"  # the response goes before the check runs, straight after it
    assert c.get(f"{API}/shared-notes/{shared['id']}").json()["check"] is None
    reader = client_for(make_user())
    assert picture_status(reader, shared, picture) == 302
    assert reader.get(f"{API}/shared-notes/{shared['id']}").json()["picturesHeld"] is False
    job = db.scalar(select(ContentCheck).where(ContentCheck.target_type == "shared_note"))
    assert job is not None
    assert (job.verdict, job.target_id) == ("clear", copy_of(db, shared).id)
    assert hub_reports(db) == []


def test_while_it_is_checked_its_pictures_wait_but_its_text_is_up(
    harness: Harness, client_for: ClientFor, make_user: MakeUser, module: Module, storage: Any
) -> None:
    harness.inline = False  # Claude hasn't answered yet
    writer = client_for(make_user())
    note, picture = picture_note(writer, storage, module)
    shared = share(writer, note)
    assert shared["check"] == "checking"

    reader = client_for(make_user())
    one = reader.get(f"{API}/shared-notes/{shared['id']}").json()
    assert (one["picturesHeld"], one["check"], one["doc"]) == (True, None, note["doc"])  # the text is up
    listed = client_for().get(f"{API}/shared-notes?moduleId={module.id}").json()["items"]
    assert [n["picturesHeld"] for n in listed] == [True]
    assert picture_status(reader, shared, picture) == 404
    assert picture_status(client_for(), shared, picture) == 404
    assert picture_status(writer, shared, picture) == 302  # its writer and the reps still see it
    assert picture_status(rep_client(client_for, make_user), shared, picture) == 302

    harness.run()
    assert picture_status(reader, shared, picture) == 302


@pytest.mark.usefixtures("reader_here")
def test_what_goes_to_claude_is_the_note_its_handwriting_pictures_and_files(
    harness: Harness,
    client_for: ClientFor,
    make_user: MakeUser,
    module: Module,
    storage: Any,
) -> None:
    sara = make_user(name="Sara Almahmood", email="sara.private@example.com")
    c = client_for(sara)
    picture = upload(c, storage, purpose="note_file", name="sara-cpr.png", content_type="image/png", body=png())
    pdf = make_pdf(["Hypothesis testing", "Type I and type II errors"])
    file_id = upload(c, storage, purpose="note_file", name="week3.pdf", content_type="application/pdf", body=pdf)
    body = picture_doc(picture, file_id)
    body["content"].append({"type": "paragraph", "content": [{"type": "text", "text": "p < 0.05 <script>"}]})
    note = new_note(c, doc=body, moduleId=module.id, title="Week 3")
    assert ink(c, note, 1000, [stroke(n=5)], 0).status_code == 200
    share(c, note)

    [sent] = harness.stub.sent
    assert sent["system"] == checks.SYSTEM
    blocks = sent["messages"][0]["content"]
    images = [b for b in blocks if b["type"] == "image"]
    # the handwriting's sheet, the picture, and the PDF's two pages
    assert len(images) == 4
    for image in images:
        Image.open(io.BytesIO(base64.b64decode(image["source"]["data"]))).verify()
    [text] = [b["text"] for b in blocks if b["type"] == "text"]
    assert "<title>\nWeek 3\n</title>" in text
    assert "p &lt; 0.05 &lt;script&gt;" in text  # escaped: it can't close the prompt's tags
    assert "Type I and type II errors" in text
    assert "data.csv" in text
    words = json.dumps({k: v for k, v in sent.items() if k != "messages"}) + text
    for private in ("Sara", "Almahmood", "sara.private", "example.com", "cpr", str(sara.id)):
        assert private not in words


def test_a_note_with_too_many_pictures_waits_for_a_rep(
    harness: Harness, client_for: ClientFor, make_user: MakeUser, module: Module, storage: Any, db: Session
) -> None:
    c = client_for(make_user())
    ids = [
        upload(c, storage, purpose="note_file", name=f"p{i}.png", content_type="image/png", body=png())
        for i in range(check_targets.NOTE_PICTURES + 1)
    ]
    content = [{"type": "image", "attrs": {"upload": i, "alt": ""}} for i in ids]
    note = new_note(c, doc={"type": "doc", "content": content}, moduleId=module.id)
    shared = share(c, note)

    assert harness.stub.sent == []  # not sent: the pictures past the limit couldn't be read
    assert copy_of(db, shared).check_state == "held"
    [report] = hub_reports(db)
    assert (report.target_type, report.reason) == ("shared_note", "hub_unchecked")
    assert picture_status(client_for(make_user()), shared, ids[0]) == 404


# ── verdicts ─────────────────────────────────────────────────────────────────────────────────


def test_a_flagged_note_is_hidden_reported_and_its_writer_told(
    harness: Harness, client_for: ClientFor, make_user: MakeUser, module: Module, db: Session
) -> None:
    harness.stub.answers.append(answer("flag", "harassment", "It insults a lecturer by name."))
    writer = make_user()
    c = client_for(writer)
    shared = share(c, new_note(c, "Dr X is a …", moduleId=module.id, title="Rant"))

    row = copy_of(db, shared)
    assert (row.hidden, row.hidden_by, row.check_state) == (True, None, "held")
    assert c.get(f"{API}/shared-notes/{shared['id']}").json()["check"] == "held"  # its writer learns it was the check
    reader = client_for(make_user())
    assert reader.get(f"{API}/shared-notes/{shared['id']}").status_code == 404
    assert reader.get(f"{API}/shared-notes?moduleId={module.id}").json()["items"] == []
    assert c.get(f"{API}/shared-notes/{shared['id']}").json()["hidden"] is True  # its writer still sees it
    [report] = hub_reports(db)
    assert (report.target_type, report.reason) == ("shared_note", "hub_flagged")
    assert report.note == "Harassment or hate: it insults a lecturer by name."
    told = db.scalar(select(Notification).where(Notification.user_id == writer.id))
    assert told is not None
    assert told.title == "Your shared note is hidden for now"
    assert db.scalar(select(AuditEntry).where(AuditEntry.action == "shared_note.auto_hide")) is not None

    queue = rep_client(client_for, make_user).get(f"{API}/admin/reports").json()["items"]
    assert [(r["targetType"], r["fromHub"], r["targetStatus"]) for r in queue] == [("shared_note", True, "hidden")]


def test_updating_a_note_the_check_hid_leaves_it_to_the_rep(
    harness: Harness, client_for: ClientFor, make_user: MakeUser, module: Module, db: Session
) -> None:
    harness.stub.answers.append(answer("flag", "harassment", "An insult."))
    c = client_for(make_user())
    note = new_note(c, "Rude words", moduleId=module.id)
    share(c, note)
    again = share(c, note)
    assert (again["hidden"], again["check"]) == (True, "held")
    assert len(harness.stub.sent) == 1


def test_a_student_who_may_need_help_stays_up_and_a_rep_is_told(
    harness: Harness, client_for: ClientFor, make_user: MakeUser, module: Module, storage: Any, db: Session
) -> None:
    harness.stub.answers.append(answer("flag", "wellbeing", "The writer says they want to hurt themselves."))
    writer = make_user()
    c = client_for(writer)
    note, picture = picture_note(c, storage, module)
    shared = share(c, note)
    row = copy_of(db, shared)
    assert (row.hidden, row.check_state) == (False, "held")  # its words are up; its pictures wait for the rep
    reader = client_for(make_user())
    assert reader.get(f"{API}/shared-notes/{shared['id']}").status_code == 200
    assert picture_status(reader, shared, picture) == 404
    [report] = hub_reports(db)
    assert report.note == "A student who may need help: the writer says they want to hurt themselves."
    assert db.scalar(select(Notification).where(Notification.user_id == writer.id)) is None


def test_a_rep_shows_a_note_the_check_hid(
    harness: Harness, client_for: ClientFor, make_user: MakeUser, module: Module, db: Session
) -> None:
    harness.stub.answers.append(answer("flag", "harassment", "Looks like an insult."))
    writer = make_user()
    c = client_for(writer)
    shared = share(c, new_note(c, "Ya thor 😂 you forgot the notebook", moduleId=module.id))
    [report] = hub_reports(db)

    rep = rep_client(client_for, make_user)
    r = rep.post(f"{API}/admin/reports/{report.id}/resolve", json={"status": "dismissed"})
    assert r.status_code == 200, r.text
    row = copy_of(db, shared)
    assert (row.hidden, row.check_state) == (False, None)
    assert client_for(make_user()).get(f"{API}/shared-notes/{shared['id']}").status_code == 200
    titles = [n.title for n in db.scalars(select(Notification).where(Notification.user_id == writer.id))]
    assert any(t.endswith("is up in full") for t in titles)


def test_dismissing_a_wellbeing_report_shows_its_pictures(
    harness: Harness, client_for: ClientFor, make_user: MakeUser, module: Module, storage: Any, db: Session
) -> None:
    harness.stub.answers.append(answer("flag", "wellbeing", "The writer asks for help."))
    c = client_for(make_user())
    note, picture = picture_note(c, storage, module)
    shared = share(c, note)
    [report] = hub_reports(db)
    rep = rep_client(client_for, make_user)
    assert rep.post(f"{API}/admin/reports/{report.id}/resolve", json={"status": "dismissed"}).status_code == 200
    assert copy_of(db, shared).check_state is None
    assert picture_status(client_for(make_user()), shared, picture) == 302


def test_a_copy_a_rep_hid_since_stays_as_the_rep_left_it(
    harness: Harness, client_for: ClientFor, make_user: MakeUser, module: Module, storage: Any, db: Session
) -> None:
    harness.key = False  # can't check: held, and reported
    writer = make_user()
    c = client_for(writer)
    note, _ = picture_note(c, storage, module)
    shared = share(c, note)
    [report] = hub_reports(db)
    rep = rep_client(client_for, make_user)
    assert (
        rep.post(f"{API}/shared-notes/{shared['id']}/hide", json={"reason": "Not study material."}).status_code == 200
    )
    db.refresh(report)
    assert report.status.value == "resolved"  # hiding it from the note's page closes the Hub's report
    assert copy_of(db, shared).hidden is True
    titles = [n.title for n in db.scalars(select(Notification).where(Notification.user_id == writer.id))]
    assert not any(t.endswith("is up in full") for t in titles)


def test_showing_it_from_the_notes_page_closes_the_hubs_report(
    harness: Harness, client_for: ClientFor, make_user: MakeUser, module: Module, db: Session
) -> None:
    harness.stub.answers.append(answer("flag", "harassment", "An insult."))
    c = client_for(make_user())
    shared = share(c, new_note(c, "Ya thor", moduleId=module.id))
    rep = rep_client(client_for, make_user)
    assert rep.post(f"{API}/shared-notes/{shared['id']}/show").status_code == 200
    [report] = hub_reports(db)
    db.refresh(report)
    assert report.status.value == "dismissed"


def test_a_pdf_in_a_note_waits_with_its_pictures(
    harness: Harness, client_for: ClientFor, make_user: MakeUser, module: Module, storage: Any
) -> None:
    harness.inline = False
    c = client_for(make_user())
    pdf = upload(c, storage, purpose="note_file", name="scan.pdf", content_type="application/pdf", body=make_pdf(["x"]))
    csv = upload(c, storage, purpose="note_file", name="data.csv", content_type="text/csv", body=b"a,b\n")
    body = {
        "type": "doc",
        "content": [
            {"type": "attachment", "attrs": {"upload": pdf, "name": "scan.pdf", "size": 10}},
            {"type": "attachment", "attrs": {"upload": csv, "name": "data.csv", "size": 4}},
        ],
    }
    shared = share(c, new_note(c, doc=body, moduleId=module.id))
    reader = client_for(make_user())
    assert picture_status(reader, shared, pdf) == 404  # shown as pages: it waits
    assert picture_status(reader, shared, csv) == 302  # other files stay up


def test_a_switched_off_re_share_leaves_pictures_waiting_for_the_rep(
    harness: Harness,
    client_for: ClientFor,
    make_user: MakeUser,
    module: Module,
    storage: Any,
    db: Session,
    set_feature: Callable[..., None],
) -> None:
    harness.key = False
    c = client_for(make_user())
    note, picture = picture_note(c, storage, module)
    shared = share(c, note)
    set_feature("notes.auto-check", "off")
    share(c, note)
    assert copy_of(db, shared).check_state == "held"
    assert picture_status(client_for(make_user()), shared, picture) == 404


def test_dismissing_an_old_report_leaves_a_newer_check_running(
    harness: Harness, client_for: ClientFor, make_user: MakeUser, module: Module, storage: Any, db: Session
) -> None:
    harness.stub.answers.append(answer("flag", "wellbeing", "The writer asks for help."))
    c = client_for(make_user())
    note, picture = picture_note(c, storage, module)
    shared = share(c, note)
    [old] = hub_reports(db)
    harness.inline = False
    share(c, note)  # shared again: a newer check is queued and holds its pictures
    assert copy_of(db, shared).check_state == "checking"
    rep = rep_client(client_for, make_user)
    assert rep.post(f"{API}/admin/reports/{old.id}/resolve", json={"status": "dismissed"}).status_code == 200
    assert copy_of(db, shared).check_state == "checking"  # the running check decides
    assert picture_status(client_for(make_user()), shared, picture) == 404


def test_readers_get_the_held_uploads_and_reps_get_what_the_check_found(
    harness: Harness, client_for: ClientFor, make_user: MakeUser, module: Module, storage: Any, db: Session
) -> None:
    harness.stub.answers.append(answer("flag", "harassment", "It insults a lecturer."))
    c = client_for(make_user())
    note, _ = picture_note(c, storage, module)
    shared = share(c, note)
    rep = rep_client(client_for, make_user)
    seen = rep.get(f"{API}/shared-notes/{shared['id']}").json()
    assert seen["checkNote"] == "Harassment or hate: it insults a lecturer."
    assert seen["heldUploads"] == []  # a rep sees everything

    harness.inline = False
    note2, picture2 = picture_note(c, storage, module)
    shared2 = share(c, note2)
    one = client_for(make_user()).get(f"{API}/shared-notes/{shared2['id']}").json()
    assert (one["heldUploads"], one["checkNote"]) == ([picture2], None)


def test_a_rep_who_agrees_keeps_it_hidden_and_the_writer_hears_why(
    harness: Harness, client_for: ClientFor, make_user: MakeUser, module: Module, db: Session
) -> None:
    harness.stub.answers.append(answer("flag", "personal_data", "It lists a classmate's phone number."))
    writer = make_user()
    c = client_for(writer)
    shared = share(c, new_note(c, "Call Ahmed on 3999 0001", moduleId=module.id))
    [report] = hub_reports(db)

    rep = rep_client(client_for, make_user)
    note = "Please don't share classmates' numbers."
    r = rep.post(f"{API}/admin/reports/{report.id}/resolve", json={"status": "resolved", "note": note})
    assert r.status_code == 200, r.text
    row = copy_of(db, shared)
    assert row.hidden is True
    assert row.hidden_by is not None
    last = db.scalars(
        select(Notification).where(Notification.user_id == writer.id).order_by(Notification.created_at.desc())
    ).first()
    assert last is not None
    assert last.body == note


def test_when_it_cant_be_checked_the_text_stays_up_and_the_pictures_wait(
    harness: Harness, client_for: ClientFor, make_user: MakeUser, module: Module, storage: Any, db: Session
) -> None:
    harness.key = False  # no DSBA_ANTHROPIC_API_KEY
    writer = make_user()
    c = client_for(writer)
    note, picture = picture_note(c, storage, module)
    shared = share(c, note)

    row = copy_of(db, shared)
    assert (row.hidden, row.check_state) == (False, "held")
    reader = client_for(make_user())
    assert reader.get(f"{API}/shared-notes/{shared['id']}").status_code == 200
    assert picture_status(reader, shared, picture) == 404
    [report] = hub_reports(db)
    assert report.reason == "hub_unchecked"
    assert report.note == "The Hub couldn't reach Claude, so look at this one yourself."

    rep = rep_client(client_for, make_user)
    assert rep.post(f"{API}/admin/reports/{report.id}/resolve", json={"status": "dismissed"}).status_code == 200
    assert picture_status(reader, shared, picture) == 302


def test_a_note_without_pictures_that_cant_be_checked_holds_nothing(
    harness: Harness, client_for: ClientFor, make_user: MakeUser, module: Module, db: Session
) -> None:
    harness.stub.answers.append(RuntimeError("boom"))
    c = client_for(make_user())
    shared = share(c, new_note(c, "Only words", moduleId=module.id))
    assert copy_of(db, shared).check_state is None
    assert [r.reason for r in hub_reports(db)] == ["hub_unchecked"]


def test_updating_it_checks_it_again_and_a_clean_update_closes_the_old_report(
    harness: Harness, client_for: ClientFor, make_user: MakeUser, module: Module, db: Session
) -> None:
    harness.stub.answers.append(RuntimeError("boom"))
    c = client_for(make_user())
    note = new_note(c, "First", moduleId=module.id)
    share(c, note)
    [report] = hub_reports(db)
    assert report.reason == "hub_unchecked"

    share(c, note)  # shared again: the newer check decides
    assert len(harness.stub.sent) == 2
    db.refresh(report)
    assert report.status.value == "dismissed"


# ── who and when ─────────────────────────────────────────────────────────────────────────────


def test_nothing_is_checked_or_held_while_the_switch_is_off(
    client_for: ClientFor,
    make_user: MakeUser,
    module: Module,
    storage: Any,
    db: Session,
    set_feature: Callable[..., None],
    app: FastAPI,
) -> None:
    set_feature("forum.auto-check", "everyone")  # the forum's switch doesn't count for notes
    set_feature("notes.auto-check", "off")
    stub = Stub()
    app.dependency_overrides[checks.runner] = lambda: (
        lambda: checks.run_due(lambda: nullcontext(db), connect=lambda _s: stub)
    )
    c = client_for(make_user())
    note, picture = picture_note(c, storage, module)
    shared = share(c, note)
    app.dependency_overrides.pop(checks.runner, None)
    assert shared["check"] is None
    assert picture_status(client_for(make_user()), shared, picture) == 302
    assert stub.sent == []
    assert db.scalar(select(ContentCheck)) is None


def test_switched_off_while_it_waited_its_pictures_show(
    harness: Harness,
    client_for: ClientFor,
    make_user: MakeUser,
    module: Module,
    storage: Any,
    set_feature: Callable[..., None],
) -> None:
    harness.inline = False
    c = client_for(make_user())
    note, picture = picture_note(c, storage, module)
    shared = share(c, note)
    set_feature("notes.auto-check", "off")
    harness.run()
    assert harness.stub.sent == []
    assert picture_status(client_for(make_user()), shared, picture) == 302


def test_reps_notes_and_hidden_or_withdrawn_copies_are_not_checked(
    harness: Harness, client_for: ClientFor, make_user: MakeUser, module: Module, db: Session
) -> None:
    rep = rep_client(client_for, make_user)
    assert share(rep, new_note(rep, moduleId=module.id))["check"] is None
    assert harness.stub.sent == []

    harness.inline = False
    c = client_for(make_user())
    shared = share(c, new_note(c, moduleId=module.id))
    assert c.delete(f"{API}/shared-notes/{shared['id']}").status_code == 204
    harness.run()
    assert harness.stub.sent == []
    assert copy_of(db, shared).check_state is None


def test_the_copy_a_rep_hid_is_not_checked_and_showing_it_shows_its_pictures(
    harness: Harness, client_for: ClientFor, make_user: MakeUser, module: Module, storage: Any, db: Session
) -> None:
    harness.inline = False
    c = client_for(make_user())
    note, picture = picture_note(c, storage, module)
    shared = share(c, note)
    rep = rep_client(client_for, make_user)
    assert rep.post(f"{API}/shared-notes/{shared['id']}/hide", json={"reason": ""}).status_code == 200
    harness.run()
    assert harness.stub.sent == []
    assert rep.post(f"{API}/shared-notes/{shared['id']}/show").status_code == 200
    assert picture_status(client_for(make_user()), shared, picture) == 302


def test_its_cost_shares_the_forums_daily_cap(
    harness: Harness, client_for: ClientFor, make_user: MakeUser, module: Module, db: Session
) -> None:
    harness.settings = harness.settings.model_copy(update={"forum_check_daily_cents": 0})
    c = client_for(make_user())
    shared = share(c, new_note(c, doc=doc("Short"), moduleId=module.id))
    assert harness.stub.sent == []
    [report] = hub_reports(db)
    assert "today's share" in (report.note or "")
    assert copy_of(db, shared).hidden is False


def test_notes_and_uploads_spend_at_most_half_the_cap_so_the_forum_keeps_its_share(
    harness: Harness, client_for: ClientFor, make_user: MakeUser, module: Module, db: Session
) -> None:
    from app.core.time import bahrain_today
    from app.models import NooraUsage

    cap = harness.settings.forum_check_daily_cents * 10_000
    db.add(NooraUsage(user_id=None, day=bahrain_today(), questions=0, cost_microusd=cap // 2, source="notes_check"))
    db.commit()
    c = client_for(make_user())
    share(c, new_note(c, "Week 5", moduleId=module.id))
    assert harness.stub.sent == []  # notes have used their half: not sent
    [report] = hub_reports(db)
    assert "share" in (report.note or "")
    assert checks.spent_today_microusd(db, (checks.SOURCE,)) == 0  # the forum's half is untouched


def test_handwriting_is_drawn_sheet_by_sheet() -> None:
    sheets = [{"sheet": 1000 + i, "strokes": [stroke(n=4) | {"tool": "highlighter"}]} for i in range(6)]
    pictures = check_targets.ink_pictures(sheets)
    assert len(pictures) == check_targets.INK_SHEETS
    with Image.open(io.BytesIO(pictures[0])) as im:
        assert im.size == (600, 840)
        assert im.getpixel((300, 600)) == (255, 255, 255)  # white paper away from the line
