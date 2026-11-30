"""The seed loader. Expectations come from the seed files themselves: a rep's request to add a date or fix a title
changes the data, never these tests. What is tested is how the files are loaded: once,
completely, and never over what moderators changed since."""

from __future__ import annotations

import datetime as dt
import uuid
from collections.abc import Callable
from typing import Any, get_args

from fastapi.testclient import TestClient
from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session

from app.models import (
    AuditEntry,
    BoardCard,
    CalendarEvent,
    CalendarPrefs,
    Chapter,
    ContentDoc,
    DailyGuessWord,
    DailyItem,
    DailyTheme,
    DriveFolder,
    IssueStatus,
    ItemSource,
    ItemStatus,
    Lesson,
    LibraryItem,
    Module,
    NewsletterIssue,
    Note,
    StudentRequest,
    User,
)
from app.schemas.calendar import EventType
from app.schemas.career import CareerDoc
from app.schemas.newsletter import IssueCover, IssueSection
from app.seed.loader import (
    BROKEN_CHAPTERS,
    REFILED,
    RETIRED_EVENTS,
    RETIRED_EVENTS_BATCH,
    RETIRED_FILES,
    RETIRED_FOLDERS,
    RETIRED_LESSONS,
    RETYPED_EVENTS,
    SECTIONS,
    SEED_LESSON_ORDER,
    SEED_LESSONS,
    SEED_ORDER,
    SEED_RETIRED_EVENTS,
    SEED_RETYPED_EVENTS,
    daily_guess_words,
    load_all,
    load_daily,
    module_folders,
    read,
    seed_issue,
)
from tests.content.conftest import API

Clients = Callable[..., TestClient]


def count(db: Session, model: type) -> int:
    return db.scalar(select(func.count()).select_from(model)) or 0


def expected_folders() -> int:
    return sum(len(list(module_folders(m))) for m in read("modules"))


def first_load(db: Session) -> dict[str, int]:
    report = load_all(db)
    db.commit()
    return report


# ── the files ────────────────────────────────────────────────────────────────────────────────


def test_the_seed_files_hold_together() -> None:
    """What the loader relies on, checked on the files (no database)."""
    modules = read("modules")
    module_ids = [m["id"] for m in modules]
    assert len(set(module_ids)) == len(module_ids)
    assert all(m["year"] in (1, 2, 3) for m in modules)
    chapters = [c for m in modules for c in m.get("chapters") or []]
    ids = [c["id"] for c in chapters] + [v["id"] for c in chapters for v in c["videos"]]
    assert len(set(ids)) == len(ids)  # a chapter's or lesson's id is its address for good
    # a later chapter brings its lessons with it: one of them is marked only when a later batch brought it
    assert not any(
        c.get("addedIn") and any(v.get("addedIn") and v["addedIn"] <= c["addedIn"] for v in c["videos"])
        for c in chapters
    )

    events = read("calendar")
    event_ids = [e["id"] for e in events]
    assert len(set(event_ids)) == len(event_ids)
    for e in events:
        assert e["type"] in get_args(EventType), e["id"]
        assert e.get("moduleId") in (None, *module_ids), e["id"]
        start = dt.date.fromisoformat(e["date"])
        assert e.get("endDate") is None or dt.date.fromisoformat(e["endDate"]) >= start, e["id"]
        assert not e.get("sample"), e["id"]  # every seeded date is a checked one: placeholders are a rep's call
        if start >= dt.date(2026, 12, 1):  # v1's dates end in Nov 2026; every later one names where it comes from
            assert e.get("source", "").startswith("https://"), e["id"]
            assert e.get("checkedOn"), e["id"]
    # a checked date may take a made-up date's id ("Classes resume (BIBF)", 2027-01-03-term): the batch runs before
    # the calendar step, so an install that still has the made-up row loses it first and then loads the checked one
    assert list(SECTIONS).index("retired-events") < list(SECTIONS).index("calendar")
    assert all(e.get("source") for e in events if e["id"] in RETIRED_EVENTS)
    # a retyped date is in the seed with its new type, and the retype runs after the calendar step
    by_id = {e["id"]: e for e in events}
    for batch in RETYPED_EVENTS.values():
        for event_id, (_was, now) in batch.items():
            assert by_id[event_id]["type"] == now, event_id
    assert list(SECTIONS).index("calendar") < list(SECTIONS).index("retyped-events")

    issues = read("newsletter")
    assert len({i["slug"] for i in issues}) == len(issues)
    for raw in issues:
        body = seed_issue(raw)  # fits the API's schema (raises if not)
        assert [s.id for s in body.sections] == [s["id"] for s in raw["sections"]]

    career = CareerDoc.model_validate(read("career"))
    assert set(career.module_refs()) <= set(module_ids)


def test_module_folders_rules() -> None:
    """How a module's resources become the Drive folders the import reads (synthetic modules: the rules)."""
    module: dict[str, Any] = {
        "id": "some-module",
        "name": "Some Module",
        "unitCode": "AB1234",
        "resources": {
            "materials": "https://drive.example.com/materials",
            "exercises": "https://drive.example.com/exercises",
            "exercisesNote": "Weekly problem sets.",
            "vle": "https://drive.example.com/papers",
            "olderExams": "https://drive.example.com/papers",
            "cheatSheet": "http://insecure.example.com/sheet",
        },
        "notes": [
            {"name": "\U0001f9fd\U0001f34d Patrick: Business Edition", "url": "https://drive.example.com/patrick"},
            {"name": "Mahdi", "author": "Mahdi", "url": "https://drive.example.com/mahdi"},
            {"name": "Revision pack", "author": "Sara", "url": "https://drive.example.com/pack"},
            {"name": "Same folder again", "url": "https://drive.example.com/materials"},
            {"name": "", "url": "https://drive.example.com/nameless"},
            {"name": "No link"},
        ],
    }
    folders = list(module_folders(module))
    assert [(f.kind, f.title, f.url.rsplit("/", 1)[1], f.author_name) for f in folders] == [
        ("course-materials", "Course materials", "materials", None),
        ("exercises", "Exercises", "exercises", None),
        ("past-paper", "VLE and older exams", "papers", None),  # one folder for both: read once
        ("notes", "Patrick: Business Edition", "patrick", None),  # emoji dropped
        ("notes", "Mahdi's notes", "mahdi", "Mahdi"),
        ("notes", "Revision pack", "pack", "Sara"),
    ]  # http:// and repeated links are left out, and notes without a name or a link

    module["resources"] = {
        "vle": "https://a.example.com/vle",
        "olderExams": "https://a.example.com/old",
        "exercises": "https://a.example.com/x",
    }
    assert [(f.kind, f.title) for f in module_folders({**module, "notes": []})] == [
        ("exercises", "Exercises"),
        ("vle-materials", "VLE materials"),
        ("past-paper", "Past exams"),
    ]


# ── loading ──────────────────────────────────────────────────────────────────────────────────


def test_seed_loads_everything_once(db: Session) -> None:
    files = {name: len(read(name)) for name in ("modules", "calendar", "newsletter")}
    folders = expected_folders()
    themes = len(read("daily/themes"))
    daily = themes + len(daily_guess_words())
    outlines = sum(len(m["chapters"]) for m in read("chapter_outlines"))
    assert first_load(db) == {
        **files,
        "retired-events": 0,  # a new install never had them
        "retyped-events": 0,  # nor the old types
        "broken-chapters": 0,
        "new-lessons": 0,
        "retired-lessons": 0,
        "unit-codes": 0,
        "chapter-order": 0,
        "lesson-order": 0,
        "chapter-words": 0,  # the modules arrive with their words
        "chapter-outlines": outlines,
        "career": 1,
        "drive-folders": folders,
        "retired-folders": 0,
        "library-files": 0,
        "home-blocks": 0,
        "daily": daily,
        "paper-questions": 0,  # the library is empty until the import
        "report-answers": 0,  # and has no examiners' reports yet
    }
    totals = (count(db, Module), count(db, CalendarEvent), count(db, NewsletterIssue), count(db, ContentDoc))
    assert totals == (files["modules"], files["calendar"], files["newsletter"], 1)
    assert (count(db, DriveFolder), count(db, LibraryItem)) == (folders, 0)  # the library holds no Drive links
    # Daily: the themes, out of the rotation until they have puzzles, and the guess list; no puzzles (they're kept
    # out of the repository)
    assert (count(db, DailyTheme), count(db, DailyGuessWord), count(db, DailyItem)) == (
        themes,
        len(daily_guess_words()),
        0,
    )
    assert not db.scalar(select(func.count()).select_from(DailyTheme).where(DailyTheme.in_rotation))

    # run it again: nothing is added, and the modules stay as they are
    again = load_all(db)
    db.commit()
    assert again == {
        "modules": 0,
        "broken-chapters": 0,
        "new-lessons": 0,
        "retired-lessons": 0,
        "retyped-events": 0,
        "unit-codes": 0,
        "chapter-order": 0,
        "lesson-order": 0,
        "chapter-words": 0,
        "chapter-outlines": 0,
        "calendar": 0,
        "retired-events": 0,
        "newsletter": 0,
        "career": 0,
        "drive-folders": 0,
        "retired-folders": 0,
        "library-files": 0,
        "home-blocks": 0,
        "daily": 0,
        "paper-questions": 0,
        "report-answers": 0,
    }
    assert (count(db, CalendarEvent), count(db, NewsletterIssue), count(db, DriveFolder)) == (
        files["calendar"],
        files["newsletter"],
        folders,
    )


def test_the_seed_fills_a_short_guess_list_and_leaves_a_full_one_as_editors_keep_it(db: Session) -> None:
    """A Daily whose content file came first holds that file's answers only, and the word game refuses everyday
    guesses: the next seed adds the shipped list. Words editors took off a full list stay off."""
    shipped = daily_guess_words()
    db.add_all(DailyGuessWord(word=w) for w in ("BLORP", shipped[0]))  # the file's own answer, and a dictionary word
    db.commit()
    assert load_daily(db) == len(read("daily/themes")) + len(shipped) - 1
    db.commit()
    assert count(db, DailyGuessWord) == len(shipped) + 1

    db.execute(delete(DailyGuessWord).where(DailyGuessWord.word.in_(shipped[:3])))  # an editor took three off
    db.commit()
    assert load_daily(db) == 0
    assert count(db, DailyGuessWord) == len(shipped) - 2


def test_seeded_content_is_what_the_files_say(db: Session) -> None:
    first_load(db)

    # calendar: every date as written
    events = {e.id: e for e in db.scalars(select(CalendarEvent))}
    for e in read("calendar"):
        row = events[e["id"]]
        assert (row.date.isoformat(), row.end_date.isoformat() if row.end_date else None) == (
            e["date"],
            e.get("endDate"),
        )
        assert (row.title, row.type, row.year, row.time, row.place) == (
            e["title"],
            e["type"],
            e.get("year"),
            e.get("time"),
            e.get("place"),
        )
        assert (row.module_id, row.unit_code, row.sample) == (
            e.get("moduleId"),
            e.get("unitCode"),
            bool(e.get("sample")),
        )

    # newsletter: drafts in the API's shape
    issues = {i.slug: i for i in db.scalars(select(NewsletterIssue))}
    for raw in read("newsletter"):
        issue = issues[raw["slug"]]
        assert (issue.status, issue.published_at, issue.created_by) == (IssueStatus.draft, None, None)
        assert (issue.title, issue.number, issue.date.isoformat()) == (raw["title"], raw["number"], raw["date"])
        assert (issue.dek, issue.summary) == (raw.get("dek") or "", raw.get("summary") or "")
        assert issue.editors == raw["editors"]
        assert [s["id"] for s in issue.sections] == [s["id"] for s in raw["sections"]]
        assert all(IssueSection.model_validate(s) for s in issue.sections)
        assert IssueCover.model_validate(issue.cover)

    # career: the document, stored in the API's shape
    career = db.get(ContentDoc, "career")
    assert career is not None
    assert career.data == CareerDoc.model_validate(read("career")).model_dump(mode="json", by_alias=True)

    # Drive folders: one per module resource and shared notes, for the import only
    rows = {(f.module_id, f.url): f for f in db.scalars(select(DriveFolder))}
    for spec in read("modules"):
        for folder in module_folders(spec):
            folder_row = rows[(spec["id"], folder.url)]
            expected = (folder.kind, folder.title, folder.author_name)
            assert (folder_row.kind, folder_row.title, folder_row.author_name) == expected


def test_seed_keeps_what_moderators_changed(db: Session, client_for: Clients, make_user: Callable[..., User]) -> None:
    first_load(db)
    rep = client_for(make_user(name="Rep", roles=("student", "rep")))
    events = [e["id"] for e in read("calendar")]
    edited_event, deleted_event = events[0], events[1]
    slugs = [i["slug"] for i in read("newsletter")]
    assert len(slugs) >= 2, "this test edits one seeded issue and deletes another"
    edited_issue, deleted_issue = slugs[0], slugs[1]

    # edit and delete calendar dates; edit and delete issues
    assert rep.patch(f"{API}/calendar/events/{edited_event}", json={"place": "Hall 2"}).status_code == 200
    assert rep.delete(f"{API}/calendar/events/{deleted_event}").status_code == 204
    issue_ids = {i.slug: i.id for i in db.scalars(select(NewsletterIssue))}
    assert rep.delete(f"{API}/newsletter/issues/{issue_ids[deleted_issue]}").status_code == 204
    r = rep.patch(f"{API}/newsletter/issues/{issue_ids[edited_issue]}", json={"editors": ["Real Editor"]})
    assert r.status_code == 200
    career = {**read("career"), "checkedOn": "1 January 2027"}
    admin = client_for(make_user(name="Admin", roles=("student", "admin")))
    assert admin.put(f"{API}/career", json={"version": 1, "data": career}).status_code == 200

    again = load_all(db)
    db.commit()
    assert again == {
        "modules": 0,
        "broken-chapters": 0,
        "new-lessons": 0,
        "retired-lessons": 0,
        "retyped-events": 0,
        "unit-codes": 0,
        "chapter-order": 0,
        "lesson-order": 0,
        "chapter-words": 0,
        "chapter-outlines": 0,
        "calendar": 0,
        "retired-events": 0,
        "newsletter": 0,
        "career": 0,
        "drive-folders": 0,
        "retired-folders": 0,
        "library-files": 0,
        "home-blocks": 0,
        "daily": 0,
        "paper-questions": 0,
        "report-answers": 0,
    }
    edited = db.get(CalendarEvent, edited_event)
    assert edited is not None
    assert edited.place == "Hall 2"
    assert db.get(CalendarEvent, deleted_event) is None
    assert db.scalar(select(NewsletterIssue).where(NewsletterIssue.slug == deleted_issue)) is None
    kept = db.scalar(select(NewsletterIssue).where(NewsletterIssue.slug == edited_issue))
    assert kept is not None
    db.refresh(kept)
    assert kept.editors == ["Real Editor"]
    doc = db.get(ContentDoc, "career")
    assert doc is not None
    db.refresh(doc)
    assert doc.data["checkedOn"] == "1 January 2027"


def test_the_seeded_library_is_empty_until_the_import(db: Session, client_for: Clients) -> None:
    """The seed gives the import its folders; students get files, never a link to Drive."""
    first_load(db)
    guest = client_for()
    assert guest.get(f"{API}/library/items", params={"limit": 100}).json()["items"] == []
    assert guest.get(f"{API}/newsletter/issues").json() == []  # drafts until a moderator publishes them


def test_the_seed_removes_a_broken_chapter_and_moves_students_notes_and_cards_to_its_stand_in(
    db: Session, client_for: Clients, make_user: Callable[..., User], set_feature: Callable[..., None]
) -> None:
    files = read("modules")
    assert not any(c["id"] in BROKEN_CHAPTERS for m in files for c in m.get("chapters") or [])
    for m in files:  # no chapter twice in a module, no half-downloaded lesson
        titles = [c["title"] for c in m.get("chapters") or []]
        assert len(titles) == len(set(titles)), m["id"]
        assert not any(".crdownload" in (v.get("title") or "") for c in m.get("chapters") or [] for v in c["videos"])
    first_load(db)

    # an install seeded before: MN1178's second "International Project Management" is there, with notes and cards
    module = next(m for m in db.scalars(select(Module)) if m.unit_code == "MN1178")
    good = db.get(Lesson, "me34n26c")
    assert good is not None
    assert good.chapter_id == "p96a6t6q"
    module.chapters.append(
        Chapter(
            id="fjdyedyg",
            title="International Project Management",
            position=len(module.chapters),
            lessons=[Lesson(id="6z8mmrtu", module_id=module.id, kind="youtube", video_id="AQwveBtsuyI", position=0)],
        )
    )
    version = module.version
    db.commit()
    set_feature("notes", "everyone")
    set_feature("board", "everyone")
    me, them = client_for(make_user()), client_for(make_user())
    note = me.post(f"{API}/notes", json={"title": "IPM", "moduleId": module.id, "lessonId": "6z8mmrtu"})
    assert note.status_code == 201, note.text
    broken = {"link": {"type": "lesson", "id": "6z8mmrtu"}}
    assert me.post(f"{API}/board-cards", json=broken).status_code == 201
    assert them.post(f"{API}/board-cards", json={"link": {"type": "lesson", "id": "me34n26c"}}).status_code == 201
    assert them.post(f"{API}/board-cards", json=broken).status_code == 201  # holds both: this one goes

    assert load_all(db, only="broken-chapters") == {"broken-chapters": 1}
    db.commit()
    db.expire_all()
    assert db.get(Chapter, "fjdyedyg") is None
    assert db.get(Lesson, "6z8mmrtu") is None
    saved = db.get(Note, uuid.UUID(note.json()["id"]))
    assert saved is not None
    assert saved.lesson_id == "me34n26c"
    cards = db.scalars(select(BoardCard.lesson_id).where(BoardCard.lesson_id.is_not(None))).all()
    assert list(cards) == ["me34n26c", "me34n26c"]
    db.refresh(module)
    assert [c.position for c in module.chapters] == list(range(len(module.chapters)))
    assert module.version == version + 1
    assert [c.title for c in module.chapters].count("International Project Management") == 1
    assert load_all(db, only="broken-chapters") == {"broken-chapters": 0}  # once


def test_the_seeds_chapter_words_reach_a_catalogue_loaded_before_them(db: Session) -> None:
    """IDEA-50: a chapter without words gets the seed's; one a content manager gave words keeps them."""
    from app.models import Chapter
    from app.seed.loader import load_chapter_words, load_modules

    load_modules(db)
    for c in db.scalars(select(Chapter)):
        c.keywords = []
    edited = db.get(Chapter, "hhfxb62g")
    assert edited is not None
    edited.keywords = ["estimators"]
    db.commit()
    assert load_chapter_words(db) > 0
    db.commit()
    point = db.get(Chapter, "dzzxifwd")
    assert point is not None
    assert "mle" in point.keywords
    assert edited.keywords == ["estimators"]
    assert load_chapter_words(db) == 0


def test_the_seeds_later_chapters_and_lessons_reach_a_catalogue_loaded_before_them_once(db: Session) -> None:
    """Chapters and lessons marked "addedIn" reach a catalogue loaded before them where the seed file has them, once a
    batch per module: what a content manager removes afterwards stays removed."""
    files = read("modules")
    later_chapters = {c["id"] for m in files for c in m["chapters"] if c.get("addedIn")}
    later_lessons = {
        v["id"] for m in files for c in m["chapters"] for v in c["videos"] if c.get("addedIn") or v.get("addedIn")
    }
    batches = {  # each batch that brings a module something, and the module
        (m["id"], b)
        for m in files
        for c in m["chapters"]
        for b in {c.get("addedIn")} | {v.get("addedIn") for v in c["videos"]}
        if b
    }
    in_later_chapters = {
        v["id"] for m in files for c in m["chapters"] if c["id"] in later_chapters for v in c["videos"]
    }
    assert later_chapters, "the seed has later chapters to test with"
    assert later_lessons - in_later_chapters, "and later lessons in chapters there were"
    assert any(  # a later lesson the seed file puts before one an earlier batch brought: it goes there, not last
        v.get("addedIn") and any((w.get("addedIn") or c.get("addedIn") or "") < v["addedIn"] for w in c["videos"][vi:])
        for m in files
        for c in m["chapters"]
        for vi, v in enumerate(c["videos"])
    ), "and one that goes before lessons its chapter had"
    first_load(db)
    # a catalogue loaded before them: no later chapters or lessons, and no batch has reached it
    db.execute(delete(Lesson).where(Lesson.id.in_(later_lessons)))
    db.execute(delete(Chapter).where(Chapter.id.in_(later_chapters)))
    db.execute(delete(AuditEntry).where(AuditEntry.action == SEED_LESSONS))
    db.commit()
    db.expire_all()
    versions = {m.id: m.version for m in db.scalars(select(Module))}

    assert load_all(db, only="new-lessons") == {"new-lessons": len(later_lessons)}
    db.commit()
    db.expire_all()
    for spec in files:  # as a new catalogue has them
        module = db.get(Module, spec["id"])
        assert module is not None
        assert [c.id for c in module.chapters] == [c["id"] for c in spec["chapters"]], spec["id"]
        lessons = [[v.id for v in c.lessons] for c in module.chapters]
        assert lessons == [[v["id"] for v in c["videos"]] for c in spec["chapters"]], spec["id"]
        assert [c.position for c in module.chapters] == list(range(len(module.chapters)))
        assert all([v.position for v in c.lessons] == list(range(len(c.lessons))) for c in module.chapters)
        assert module.version == versions[spec["id"]] + sum(m == spec["id"] for m, _ in batches)
    entries = db.scalars(select(AuditEntry).where(AuditEntry.action == SEED_LESSONS)).all()
    assert sorted((e.target_id or "", e.data["batch"]) for e in entries) == sorted(batches)
    assert all(e.actor_id is None and e.data["via"] == "cli" and e.data["lessons"] > 0 for e in entries)

    # a content manager removes a later lesson and a later chapter: the batch has reached them, so they stay removed
    lesson = db.get(Lesson, min(later_lessons))
    assert lesson is not None
    gone_lesson, gone_chapter = lesson.id, min(later_chapters - {lesson.chapter_id})
    db.execute(delete(Lesson).where(Lesson.id == gone_lesson))
    db.execute(delete(Chapter).where(Chapter.id == gone_chapter))
    db.commit()
    assert load_all(db, only="new-lessons") == {"new-lessons": 0}
    db.commit()
    assert db.get(Lesson, gone_lesson) is None
    assert db.get(Chapter, gone_chapter) is None


def test_a_later_lesson_follows_the_lesson_before_it_in_a_chapter_a_content_manager_reordered_and_trimmed(
    db: Session,
) -> None:
    """COM-252: a batch's lesson goes right after the last lesson the seed file has before it that the chapter still
    has, wherever a content manager moved that one, and skips one they removed."""
    module_id, chapter_id, batch = "further-maths-economists", "mssrt47e", "2026-11g"
    spec = next(c for m in read("modules") if m["id"] == module_id for c in m["chapters"] if c["id"] == chapter_id)
    later = [v["id"] for v in spec["videos"] if v.get("addedIn") == batch]
    first_load(db)
    # the chapter before this batch, then a content manager moves the quantifiers lesson last and removes the limit one
    db.execute(delete(Lesson).where(Lesson.id.in_(later)))
    for e in db.scalars(select(AuditEntry).where(AuditEntry.action == SEED_LESSONS)):
        if e.target_id == module_id and e.data["batch"] == batch:
            db.delete(e)
    db.commit()
    db.expire_all()
    chapter = db.get(Chapter, chapter_id)
    assert chapter is not None
    order = [v.id for v in chapter.lessons]
    order.remove("98m9ftpr")
    order.append("98m9ftpr")
    order.remove("6veu8ac6")
    db.execute(delete(Lesson).where(Lesson.id == "6veu8ac6"))
    for position, lesson_id in enumerate(order):
        db.execute(update(Lesson).where(Lesson.id == lesson_id).values(position=position))
    db.commit()
    db.expire_all()

    assert load_all(db, only="new-lessons") == {"new-lessons": len(later)}
    db.commit()
    db.expire_all()
    chapter = db.get(Chapter, chapter_id)
    assert chapter is not None
    ids = [v.id for v in chapter.lessons]
    assert ids[-2:] == ["98m9ftpr", "y4vv44wo"]  # negating quantifiers follows the quantifiers lesson to the end
    assert ids[ids.index("a6rgzdz0") + 1] == "rf6ptge1"  # and the lessons after it in the seed stay where they were
    assert ids[ids.index("h65xyfqg") + 1 :][:2] == ["k0j6lccv", "fgko3q8g"]
    assert ids[ids.index("ncd8ibt2") + 1] == "qp87lg8l"  # the bounded-sequence lesson skips the removed limit one
    assert ids[0] == "bs8jmvr3"
    assert "6veu8ac6" not in ids
    assert [v.position for v in chapter.lessons] == list(range(len(ids)))
    assert load_all(db, only="new-lessons") == {"new-lessons": 0}  # once


def test_the_seed_removes_a_retired_lesson_and_moves_students_notes_to_its_stand_in(
    db: Session, client_for: Clients, make_user: Callable[..., User], set_feature: Callable[..., None]
) -> None:
    files = read("modules")
    lessons = {v["id"]: c for m in files for c in m.get("chapters") or [] for v in c["videos"]}
    assert not any(lesson_id in lessons for lesson_id in RETIRED_LESSONS)
    assert all(stand_in in lessons for stand_in in RETIRED_LESSONS.values())
    first_load(db)

    # an install seeded before: the broken lesson is still in its chapter, with a student's note on it
    broken_id, stand_in = next(iter(RETIRED_LESSONS.items()))
    stand_in_lesson = db.get(Lesson, stand_in)
    assert stand_in_lesson is not None
    chapter = stand_in_lesson.chapter
    chapter.lessons.insert(0, Lesson(id=broken_id, module_id=chapter.module_id, kind="youtube", video_id="x" * 10))
    for position, lesson in enumerate(chapter.lessons):
        lesson.position = position
    db.commit()
    set_feature("notes", "everyone")
    me = client_for(make_user())
    made = me.post(f"{API}/notes", json={"title": "IHRM", "moduleId": chapter.module_id, "lessonId": broken_id})
    assert made.status_code == 201, made.text
    db.expire_all()
    module = db.get(Module, chapter.module_id)
    assert module is not None
    version = module.version

    assert load_all(db, only="retired-lessons") == {"retired-lessons": 1}
    db.commit()
    db.expire_all()
    assert db.get(Lesson, broken_id) is None
    moved = db.get(Note, uuid.UUID(made.json()["id"]))
    assert moved is not None
    assert moved.lesson_id == stand_in
    stand_in_lesson = db.get(Lesson, stand_in)
    assert stand_in_lesson is not None
    assert [v.position for v in stand_in_lesson.chapter.lessons] == list(range(len(stand_in_lesson.chapter.lessons)))
    module = db.get(Module, stand_in_lesson.chapter.module_id)
    assert module is not None
    assert module.version == version + 1
    assert load_all(db, only="retired-lessons") == {"retired-lessons": 0}


def _placeholder(event_id: str) -> CalendarEvent:
    """A made-up date as an install seeded before had it."""
    return CalendarEvent(
        id=event_id, date=dt.date.fromisoformat(event_id[:10]), title="Made-up date", type="mock", sample=True
    )


def test_the_seed_removes_its_made_up_dates_from_an_install_that_has_them_once(
    db: Session, client_for: Clients, make_user: Callable[..., User]
) -> None:
    first_load(db)
    # an install seeded before the batch: the made-up dates are there, a student asked about one of them, and a rep's
    # real "not confirmed" date sits beside them
    db.execute(delete(AuditEntry).where(AuditEntry.action == SEED_RETIRED_EVENTS))
    db.execute(delete(CalendarEvent).where(CalendarEvent.id.in_(RETIRED_EVENTS)))  # a checked date has one's id now
    made_up = sorted(RETIRED_EVENTS)
    db.add_all(_placeholder(event_id) for event_id in made_up)
    db.add(CalendarEvent(id="2026-12-20-rep-mock", date=dt.date(2026, 12, 20), title="Mock", type="mock", sample=True))
    student = make_user()
    asked = StudentRequest(author_id=student.id, kind="event", title="Is this right?", event_id=made_up[0])
    db.add(asked)
    db.commit()

    assert load_all(db, only="retired-events") == {"retired-events": len(RETIRED_EVENTS)}
    db.commit()
    db.expire_all()
    left = set(db.scalars(select(CalendarEvent.id)))
    assert not left & RETIRED_EVENTS
    assert "2026-12-20-rep-mock" in left  # only these ids go, not every "not confirmed" date
    request = db.get(StudentRequest, asked.id)
    assert request is not None
    assert request.event_id is None  # the request stays; its date is gone
    # each goes the way a moderator's deletion does: the audit log keeps it, from the Hub
    deleted = db.execute(
        select(AuditEntry.target_id, AuditEntry.actor_id, AuditEntry.data).where(AuditEntry.action == "calendar.delete")
    ).all()
    assert {t for t, _, _ in deleted} == RETIRED_EVENTS
    assert all(actor is None and data["title"] == "Made-up date" for _, actor, data in deleted)
    assert all(data["via"] == "cli" for _, _, data in deleted)  # the Activity log says the Hub, not a deleted user
    marks = db.scalars(select(AuditEntry.data).where(AuditEntry.action == SEED_RETIRED_EVENTS)).all()
    assert marks == [{"batch": RETIRED_EVENTS_BATCH, "events": len(RETIRED_EVENTS), "via": "cli"}]

    # once: a rep's real date that later gets one of these ids stays, and the calendar step doesn't bring any back
    rep = client_for(make_user(name="Rep", roles=("student", "rep")))
    real = rep.post(f"{API}/calendar/events", json={"date": "2027-01-14", "title": "Results", "type": "event"})
    assert real.status_code == 201, real.text
    assert real.json()["id"] == "2027-01-14-results"
    assert load_all(db, only="retired-events") == {"retired-events": 0}
    assert load_all(db, only="calendar") == {"calendar": 1}  # only the checked date that took a made-up id
    db.commit()
    assert db.get(CalendarEvent, "2027-01-14-results") is not None


def test_a_new_install_never_gets_the_made_up_dates_and_keeps_a_later_date_with_one_of_their_ids(
    db: Session, client_for: Clients, make_user: Callable[..., User]
) -> None:
    first_load(db)
    reused = set(db.scalars(select(CalendarEvent.id).where(CalendarEvent.id.in_(RETIRED_EVENTS))))
    assert reused == {"2027-01-03-term"}  # the checked "Classes resume (BIBF)", not the made-up one
    assert not db.scalar(select(func.count()).select_from(CalendarEvent).where(CalendarEvent.sample))
    marks = db.scalars(select(AuditEntry.data).where(AuditEntry.action == SEED_RETIRED_EVENTS)).all()
    assert marks == [{"batch": RETIRED_EVENTS_BATCH, "events": 0, "via": "cli"}]

    rep = client_for(make_user(name="Rep", roles=("student", "rep")))
    real = rep.post(f"{API}/calendar/events", json={"date": "2027-08-05", "title": "Results", "type": "event"})
    assert real.status_code == 201, real.text
    assert real.json()["id"] in RETIRED_EVENTS
    assert load_all(db)["retired-events"] == 0
    db.commit()
    assert db.get(CalendarEvent, real.json()["id"]) is not None


# The checked 2026-27 dates (COM-375's research, COM-406): BIBF's calendar and UoL's results page and regulations.
CHECKED_2026_27 = {
    "2026-12-06-event": ("2026-12-06", "2026-12-10", "mock", None),
    "2026-12-11-break": ("2026-12-11", "2027-01-02", "break", None),
    "2027-01-03-term": ("2027-01-03", None, "term", None),
    "2027-02-02-event": ("2027-02-02", None, "event", None),
    "2027-02-14-economics-deadline": ("2027-02-14", None, "deadline", "EC1002"),
    "2027-02-14-business-deadline": ("2027-02-14", None, "deadline", "MN1178"),
    "2027-02-14-mathematics-deadline": ("2027-02-14", None, "deadline", "MT1186"),
    "2027-02-14-statistics-deadline": ("2027-02-14", None, "deadline", "ST1215"),
    "2027-02-14-econometrics-deadline": ("2027-02-14", None, "deadline", "EC2020"),
    "2027-02-14-microeconomics-deadline": ("2027-02-14", None, "deadline", "EC2066"),
    "2027-02-14-asset-pricing-deadline": ("2027-02-14", None, "deadline", "FN2203"),
    "2027-04-04-event": ("2027-04-04", "2027-04-08", "mock", None),
}
# BIBF's two mock weeks, all years, no module: Home's Up next counts down to a mock, not to a programme event (COM-416)
BIBF_MOCKS = ("2026-12-06-event", "2027-04-04-event")


def test_the_checked_2026_27_dates_load_with_their_source_and_reach_signed_out_students(
    db: Session, client: TestClient
) -> None:
    first_load(db)
    for event_id, (date, end, kind, unit) in CHECKED_2026_27.items():
        event = db.get(CalendarEvent, event_id)
        assert event is not None, event_id
        assert (event.date.isoformat(), event.end_date and event.end_date.isoformat()) == (date, end), event_id
        assert (event.type, event.unit_code, event.sample) == (kind, unit, False), event_id
        assert (event.source or "").startswith("https://"), event_id
        assert event.checked_on == dt.date(2026, 11, 29), event_id
        if unit:  # each MCQ deadline sits on its module, so a student who studies it sees it
            assert event.module_id is not None, event_id
    # the mocks are BIBF's practice, not a UoL exam: Home's next exam waits for UoL's May 2027 timetable
    assert not db.scalar(
        select(func.count())
        .select_from(CalendarEvent)
        .where(CalendarEvent.type == "exam", CalendarEvent.date > dt.date(2026, 11, 30))
    )

    seen = {e["id"]: e for e in client.get(f"{API}/calendar/events").json()}
    assert set(CHECKED_2026_27) <= set(seen)
    assert all(seen[i]["source"].startswith("https://") for i in CHECKED_2026_27)


def test_an_install_seeded_before_any_batch_ends_with_the_checked_dates_in_one_start(
    db: Session, make_user: Callable[..., User]
) -> None:
    # production: seeded before COM-374, so it has all 19 made-up dates (made-up "Classes resume" included), none of
    # the checked ones and no batch marker; a student hid the made-up "Classes resume" and a real past mock
    first_load(db)
    db.execute(delete(AuditEntry).where(AuditEntry.action == SEED_RETIRED_EVENTS))
    db.execute(delete(CalendarEvent).where(CalendarEvent.id.in_(CHECKED_2026_27)))
    db.add_all(_placeholder(event_id) for event_id in sorted(RETIRED_EVENTS))
    student = make_user()
    db.add(CalendarPrefs(user_id=student.id, hidden_events=["2027-01-03-term", "2024-12-05-business-mock"]))
    db.commit()
    assert len(RETIRED_EVENTS) == 19

    report = load_all(db)
    db.commit()
    assert (report["retired-events"], report["calendar"]) == (19, len(CHECKED_2026_27))
    db.expire_all()
    assert db.scalar(select(func.count()).select_from(CalendarEvent)) == len(read("calendar"))
    assert not db.scalar(select(func.count()).select_from(CalendarEvent).where(CalendarEvent.sample))
    event = db.get(CalendarEvent, "2027-01-03-term")
    assert event is not None
    assert (event.title, event.type, event.sample) == ("Classes resume (BIBF)", "term", False)
    assert "bibf.com" in (event.source or "")
    # hiding the made-up date doesn't hide the checked one that took its id; the student's other choice stays
    prefs = db.get(CalendarPrefs, student.id)
    assert prefs is not None
    assert prefs.hidden_events == ["2024-12-05-business-mock"]

    # the next start changes nothing
    again = load_all(db)
    assert (again["retired-events"], again["calendar"]) == (0, 0)


def test_the_checked_classes_resume_reaches_an_install_the_batch_already_cleaned(
    db: Session, client_for: Clients, make_user: Callable[..., User]
) -> None:
    # dev: COM-374's batch already took the made-up "Classes resume" out (its calendar.delete row and the marker)
    first_load(db)
    db.execute(delete(CalendarEvent).where(CalendarEvent.id == "2027-01-03-term"))
    data = {"title": "Classes resume", "date": "2027-01-03", "batch": RETIRED_EVENTS_BATCH}
    db.add(AuditEntry(action="calendar.delete", target_type="calendar_event", target_id="2027-01-03-term", data=data))
    db.commit()

    assert load_all(db, only="retired-events") == {"retired-events": 0}  # done once already
    assert load_all(db, only="calendar") == {"calendar": 1}
    db.commit()
    event = db.get(CalendarEvent, "2027-01-03-term")
    assert event is not None
    assert "bibf.com" in (event.source or "")
    again = load_all(db)  # and stays
    assert (again["retired-events"], again["calendar"]) == (0, 0)

    # a moderator deleting it still keeps it out
    admin = client_for(make_user(name="Admin", roles=("student", "admin")))
    assert admin.delete(f"{API}/calendar/events/2027-01-03-term").status_code == 204
    db.expire_all()
    assert load_all(db, only="calendar") == {"calendar": 0}
    db.commit()
    assert db.get(CalendarEvent, "2027-01-03-term") is None


def _as_events(db: Session) -> None:
    """dev and production before COM-416: the BIBF mock weeks loaded as programme events, and no retype marker."""
    db.execute(delete(AuditEntry).where(AuditEntry.action == SEED_RETYPED_EVENTS))
    db.execute(update(CalendarEvent).where(CalendarEvent.id.in_(BIBF_MOCKS)).values(type="event"))
    db.commit()


def test_the_bibf_mock_weeks_become_mocks_on_an_install_that_loaded_them_as_events_once(
    db: Session, client: TestClient, client_for: Clients, make_user: Callable[..., User]
) -> None:
    first_load(db)
    _as_events(db)
    before = {e.id: (e.title, e.date, e.end_date, e.source, e.checked_on) for e in db.scalars(select(CalendarEvent))}

    assert load_all(db, only="retyped-events") == {"retyped-events": 2}
    db.commit()
    db.expire_all()
    for event_id in BIBF_MOCKS:
        event = db.get(CalendarEvent, event_id)
        assert event is not None
        assert (event.type, event.year, event.module_id, event.sample) == ("mock", None, None, False), event_id
    # only the type changed: same ids, titles, dates, source and checkedOn, and every other date as it was
    assert {e.id: (e.title, e.date, e.end_date, e.source, e.checked_on) for e in db.scalars(select(CalendarEvent))} == (
        before
    )
    assert db.scalar(select(func.count()).select_from(CalendarEvent).where(CalendarEvent.type == "mock")) == len(
        [e for e in read("calendar") if e["type"] == "mock"]
    )
    # the audit log says so: one change each, by the Hub, and the batch's marker
    changes = db.execute(
        select(AuditEntry.target_id, AuditEntry.actor_id, AuditEntry.data).where(AuditEntry.action == "calendar.update")
    ).all()
    assert sorted(t for t, _, _ in changes) == sorted(BIBF_MOCKS)
    assert all(actor is None and data["fields"] == ["type"] and data["was"] == "event" for _, actor, data in changes)
    assert all(data["via"] == "cli" for _, _, data in changes)  # the Activity log says the Hub, not a deleted user
    marks = db.scalars(select(AuditEntry.data).where(AuditEntry.action == SEED_RETYPED_EVENTS)).all()
    assert marks == [{"batch": "2026-11-bibf-mocks", "events": 2, "via": "cli"}]
    seen = {e["id"]: e for e in client.get(f"{API}/calendar/events").json()}
    assert len(seen) == len(read("calendar"))
    assert {seen[i]["type"] for i in BIBF_MOCKS} == {"mock"}

    # once: a moderator who makes one an event again keeps it that way
    admin = client_for(make_user(name="Admin", roles=("student", "admin")))
    edited = admin.patch(f"{API}/calendar/events/2027-04-04-event", json={"type": "event"})
    assert edited.status_code == 200, edited.text
    assert load_all(db, only="retyped-events") == {"retyped-events": 0}
    db.commit()
    db.expire_all()
    event = db.get(CalendarEvent, "2027-04-04-event")
    assert event is not None
    assert event.type == "event"


def test_a_new_install_loads_the_bibf_mock_weeks_as_mocks_and_the_retype_changes_nothing(db: Session) -> None:
    report = first_load(db)
    assert report["retyped-events"] == 0
    assert {db.get(CalendarEvent, i).type for i in BIBF_MOCKS} == {"mock"}  # type: ignore[union-attr]
    assert not db.scalar(select(func.count()).select_from(AuditEntry).where(AuditEntry.action == "calendar.update"))
    marks = db.scalars(select(AuditEntry.data).where(AuditEntry.action == SEED_RETYPED_EVENTS)).all()
    assert marks == [{"batch": "2026-11-bibf-mocks", "events": 0, "via": "cli"}]


def test_the_retype_leaves_a_mock_week_a_moderator_retyped_or_deleted(
    db: Session, client_for: Clients, make_user: Callable[..., User]
) -> None:
    first_load(db)
    _as_events(db)
    admin = client_for(make_user(name="Admin", roles=("student", "admin")))
    assert admin.patch(f"{API}/calendar/events/2026-12-06-event", json={"type": "revision"}).status_code == 200
    assert admin.delete(f"{API}/calendar/events/2027-04-04-event").status_code == 204
    db.expire_all()

    assert load_all(db, only="retyped-events") == {"retyped-events": 0}
    assert load_all(db, only="calendar") == {"calendar": 0}  # the deleted one stays deleted
    db.commit()
    db.expire_all()
    event = db.get(CalendarEvent, "2026-12-06-event")
    assert event is not None
    assert event.type == "revision"
    assert db.get(CalendarEvent, "2027-04-04-event") is None


def test_the_seed_puts_a_modules_chapters_in_its_new_order_once_and_then_leaves_them_to_content_managers(
    db: Session,
) -> None:
    first_load(db)
    seed = [c["id"] for c in next(m for m in read("modules") if m["id"] == "business")["chapters"]]

    def reorder(ids: list[str]) -> None:
        module = db.get(Module, "business")
        assert module is not None
        by_id = {c.id: c for c in module.chapters}
        module.chapters = [by_id[i] for i in ids]
        for position, chapter in enumerate(module.chapters):
            chapter.position = position
        db.commit()
        db.expire_all()

    # a catalogue loaded before the new order (two chapters the other way round), which the order hasn't reached
    db.execute(delete(AuditEntry).where(AuditEntry.action == SEED_ORDER))
    before = [*seed]
    before[-3], before[-2] = before[-2], before[-3]
    reorder(before)
    module = db.get(Module, "business")
    assert module is not None
    version = module.version

    assert load_all(db, only="chapter-order") == {"chapter-order": 1}
    db.commit()
    db.expire_all()
    module = db.get(Module, "business")
    assert module is not None
    assert [c.id for c in module.chapters] == seed
    assert [c.position for c in module.chapters] == list(range(len(seed)))
    assert module.version == version + 1
    entry = db.scalars(
        select(AuditEntry).where(AuditEntry.action == SEED_ORDER, AuditEntry.target_id == "business")
    ).one()
    assert (entry.actor_id, entry.target_id, entry.data["moved"], entry.data["via"]) == (None, "business", 2, "cli")

    # a content manager's own order afterwards stays
    reorder(before)
    assert load_all(db, only="chapter-order") == {"chapter-order": 0}
    db.commit()
    db.expire_all()
    module = db.get(Module, "business")
    assert module is not None
    assert [c.id for c in module.chapters] == before


# MT3095's "Mathematical analysis": one lesson per study guide section, in the guide's chapter 8 order (8.3
# quantifiers, 8.4 triangle inequality, 8.5 supremum, 8.7.4 monotone sequences, 8.7.5 algebra of limits, 8.7.6
# sandwich theorem, 8.8.1 functional limits, 8.8.3 their algebra, 8.8.4 one-sided limits, 8.9.1 continuity).
ANALYSIS = "mssrt47e"
ANALYSIS_GUIDE_ORDER = [
    "y4vv44wo",
    "8rpfwi6t",
    "sismvwhy",
    "argui295",
    "gq3q2sac",
    "ym7fk89z",
    "h65xyfqg",
    "k0j6lccv",
    "fgko3q8g",
    "rsdgvqe9",
]
# the four 2026-11b lessons and the two 8.8 lessons after them, which a catalogue loaded before had last
ANALYSIS_MOVED = ["8rpfwi6t", "gq3q2sac", "ym7fk89z", "h65xyfqg", "k0j6lccv", "fgko3q8g"]


def seed_lessons(chapter_id: str) -> list[str]:
    return next(
        [v["id"] for v in c.get("videos") or []]
        for m in read("modules")
        for c in m.get("chapters") or []
        if c["id"] == chapter_id
    )


def test_mt3095_analysis_lessons_follow_the_study_guides_order_in_the_seed() -> None:
    seed = seed_lessons(ANALYSIS)
    assert [i for i in seed if i in ANALYSIS_GUIDE_ORDER] == ANALYSIS_GUIDE_ORDER


def test_the_seed_puts_a_chapters_lessons_in_its_new_order_once_and_then_leaves_them_to_content_managers(
    db: Session,
) -> None:
    first_load(db)
    seed = seed_lessons(ANALYSIS)

    def reorder(ids: list[str]) -> None:
        chapter = db.get(Chapter, ANALYSIS)
        assert chapter is not None
        by_id = {v.id: v for v in chapter.lessons}
        chapter.lessons = [by_id[i] for i in ids]
        for position, lesson in enumerate(chapter.lessons):
            lesson.position = position
        db.commit()
        db.expire_all()

    def lessons() -> list[str]:
        chapter = db.get(Chapter, ANALYSIS)
        assert chapter is not None
        assert [v.position for v in chapter.lessons] == list(range(len(chapter.lessons)))
        return [v.id for v in chapter.lessons]

    # a catalogue loaded before the new order (the moved lessons last, as dev had them), which it hasn't reached,
    # with a lesson a content manager added among them
    db.execute(delete(AuditEntry).where(AuditEntry.action == SEED_LESSON_ORDER))
    chapter = db.get(Chapter, ANALYSIS)
    assert chapter is not None
    chapter.lessons.append(Lesson(id="cmadded1", module_id=chapter.module_id, kind="youtube", video_id="x"))
    db.commit()
    before = [*(i for i in seed if i not in ANALYSIS_MOVED), *ANALYSIS_MOVED]
    before.insert(before.index("8rpfwi6t"), "cmadded1")
    reorder(before)
    module = db.get(Module, chapter.module_id)
    assert module is not None
    version = module.version

    assert load_all(db, only="lesson-order") == {"lesson-order": 1}
    db.commit()
    db.expire_all()
    after = lessons()
    assert [i for i in after if i != "cmadded1"] == seed
    assert after.index("cmadded1") == before.index("cmadded1")
    module = db.get(Module, chapter.module_id)
    assert module is not None
    assert module.version == version + 1
    entry = db.scalars(
        select(AuditEntry).where(AuditEntry.action == SEED_LESSON_ORDER, AuditEntry.target_id == ANALYSIS)
    ).one()
    moved = sum(a != b for a, b in zip([i for i in before if i in seed], seed, strict=True))
    assert (entry.actor_id, entry.target_type, entry.data["moved"], entry.data["via"]) == (
        None,
        "chapter",
        moved,
        "cli",
    )

    # a content manager's own order afterwards stays
    reorder(before)
    assert load_all(db, only="lesson-order") == {"lesson-order": 0}
    db.commit()
    db.expire_all()
    assert lessons() == before


def test_the_seed_gives_a_module_without_a_unit_code_the_seeds_and_keeps_one_a_content_manager_set(db: Session) -> None:
    first_load(db)
    without, edited = [m for m in read("modules") if m.get("unitCode")][:2]
    bare, kept = db.get(Module, without["id"]), db.get(Module, edited["id"])
    assert bare is not None
    assert kept is not None
    bare.unit_code, kept.unit_code = None, "ZZ9999"
    db.commit()
    version = bare.version

    assert load_all(db, only="unit-codes") == {"unit-codes": 1}
    db.commit()
    assert (bare.unit_code, bare.version) == (without["unitCode"], version + 1)
    assert kept.unit_code == "ZZ9999"
    assert load_all(db, only="unit-codes") == {"unit-codes": 0}


def test_the_seed_removes_a_retired_folder_and_the_files_it_brought(db: Session, client_for: Clients) -> None:
    """MT1186's topic workbooks: the folder is out of the seed files, and a database that has it loses it and its
    files; files from other folders stay."""
    assert not any((m["id"], f.url) in RETIRED_FOLDERS for m in read("modules") for f in module_folders(m))
    first_load(db)
    ((module_id, url),) = RETIRED_FOLDERS
    retired = DriveFolder(module_id=module_id, kind="exercises", title="Exercises", url=url)
    kept = db.scalar(select(DriveFolder).where(DriveFolder.module_id == module_id))
    assert kept is not None
    db.add(retired)
    db.flush()

    def imported(folder: DriveFolder, title: str) -> LibraryItem:
        item = LibraryItem(
            slug=f"f-{uuid.uuid4().hex[:8]}",
            source=ItemSource.file,
            kind=folder.kind,
            title=title,
            module_id=module_id,
            storage_key=f"library/{uuid.uuid4()}/f.pdf",
            file_name="f.pdf",
            content_type="application/pdf",
            size_bytes=8,
            status=ItemStatus.published,
            import_key=f"drive/{module_id}/{uuid.uuid4().hex}",
            drive_folder_id=folder.id,
        )
        db.add(item)
        return item

    workbooks = [imported(retired, f"{n}. Topic - workbook") for n in (1, 2)]
    other = imported(kept, "Course outline")
    db.commit()
    assert {i["title"] for i in client_for().get(f"{API}/library/items").json()["items"]} >= {"1. Topic - workbook"}

    assert load_all(db, only="retired-folders") == {"retired-folders": 2}
    db.commit()
    db.expire_all()
    assert [i.status for i in workbooks] == [ItemStatus.removed, ItemStatus.removed]
    assert all(i.import_key for i in workbooks)  # the import never brings them back
    assert other.status == ItemStatus.published
    assert db.scalar(select(DriveFolder).where(DriveFolder.url == url)) is None
    assert [i["title"] for i in client_for().get(f"{API}/library/items").json()["items"]] == ["Course outline"]
    assert load_all(db, only="retired-folders") == {"retired-folders": 0}  # once


def test_the_seed_takes_blocks_home_no_longer_has_out_of_saved_site_settings(db: Session) -> None:
    first_load(db)
    data = dict(read("site"))
    data["homeBlocks"] = ["gone_block", *data["homeBlocks"]]
    db.add(ContentDoc(key="site", data=data, version=3))
    db.commit()
    assert load_all(db, only="home-blocks") == {"home-blocks": 1}
    db.commit()
    row = db.get(ContentDoc, "site")
    assert row is not None
    db.refresh(row)
    assert (row.data["homeBlocks"], row.version) == (read("site")["homeBlocks"], 4)
    assert load_all(db, only="home-blocks") == {"home-blocks": 0}


def test_the_seed_removes_a_duplicate_and_refiles_a_misfiled_paper(db: Session, client_for: Clients) -> None:
    first_load(db)
    module = db.scalars(select(Module)).first()
    assert module is not None

    def imported(key: str, title: str) -> LibraryItem:
        item = LibraryItem(
            slug=f"f-{uuid.uuid4().hex[:8]}",
            source=ItemSource.file,
            kind="past-paper",
            title=title,
            module_id=module.id,
            storage_key=f"library/{uuid.uuid4()}/f.pdf",
            file_name="f.pdf",
            content_type="application/pdf",
            size_bytes=8,
            status=ItemStatus.published,
            import_key=key,
        )
        db.add(item)
        return item

    (twice,) = RETIRED_FILES
    (misfiled,) = REFILED
    copy = imported(twice, "Exam paper, the second copy")
    worked = imported(misfiled, "Prelim exam with solutions")
    other = imported(f"drive/{module.id}/{uuid.uuid4().hex}", "Exam paper")
    db.commit()

    assert load_all(db, only="library-files") == {"library-files": 2}
    db.commit()
    db.expire_all()
    assert (copy.status, worked.kind, worked.status) == (ItemStatus.removed, REFILED[misfiled], ItemStatus.published)
    assert (other.kind, other.status) == ("past-paper", ItemStatus.published)
    assert load_all(db, only="library-files") == {"library-files": 0}  # once; a moderator's later changes stay
