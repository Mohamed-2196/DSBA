"""Loads the reference content in app/seed/data/*.json: modules, calendar dates, newsletter issues, the Career
Navigator document, the Drive folders the import copies into the library, Daily's themes and guess list, and the
past papers' questions Claude tagged (on the papers this install has: run the seed again after the Drive import).

Idempotent: running it again adds what is missing and never overwrites what moderators changed through the API.
Something a moderator deleted stays deleted: calendar events and newsletter issues are looked up in the audit log
(calendar.delete, newsletter.delete). The dates the seed once made up (RETIRED_EVENTS) leave an install once, and
a date the seed later gave another type (RETYPED_EVENTS) takes it once, unless a moderator changed it.
The seed also tidies what the hub no longer has: RETIRED_FOLDERS and their files, RETIRED_FILES and REFILED, and
Home blocks that are gone from the saved site settings.
Modules are starting content only: they load into an empty catalogue, and after that content managers edit them in
the app (a module they removed stays removed). The exceptions: BROKEN_CHAPTERS, which the seed removes from any
catalogue that has them; chapters and lessons the seed gained later ("addedIn"), which reach a catalogue loaded
before them once (load_new_lessons); and a module's unit code, which the seed fills in where there is none.
Newsletter issues and the career document go through the schemas the API checks writes with, and are stored in
the same shape: a seed file that doesn't fit them fails loudly instead of loading content the app can't show.
Owner: content agent."""

from __future__ import annotations

import datetime as dt
import json
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, TypeVar, get_args

from sqlalchemy import delete, func, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.models import (
    AuditEntry,
    BoardCard,
    CalendarEvent,
    CalendarPrefs,
    Chapter,
    ContentDoc,
    DailyGuessWord,
    DailyTheme,
    DriveFolder,
    ItemStatus,
    Lesson,
    LibraryItem,
    Module,
    NewsletterIssue,
    Note,
    PaperQuestion,
)
from app.schemas.auth import HomeBlock
from app.schemas.career import CareerDoc
from app.schemas.library import LibraryKind
from app.schemas.newsletter import IssueCreate
from app.services import audit, career, chapter_outlines, newsletter, question_tagging, report_answers

DATA = Path(__file__).parent / "data"


def read(name: str) -> Any:
    return json.loads((DATA / f"{name}.json").read_text(encoding="utf-8"))


def _lesson(module_id: str, position: int, v: dict[str, Any]) -> Lesson:
    return Lesson(
        id=v["id"],
        module_id=module_id,
        position=position,
        kind=v["kind"],
        video_id=v.get("videoId"),
        url=v.get("url"),
        title=v.get("title"),
        channel=v.get("channel"),
        unavailable=bool(v.get("unavailable")),
    )


def _chapter(module_id: str, position: int, c: dict[str, Any], batch: str | None = None) -> Chapter:
    """A chapter as the seed file has it; with `batch`, without the lessons a later batch brings to it."""
    videos = [v for v in c.get("videos") or [] if batch is None or not v.get("addedIn") or v["addedIn"] <= batch]
    return Chapter(
        id=c["id"],
        position=position,
        title=c["title"],
        audio_url=c.get("audioUrl"),
        keywords=list(c.get("keywords") or []),
        lessons=[_lesson(module_id, vi, v) for vi, v in enumerate(videos)],
    )


def load_modules(db: Session) -> int:
    """Once, into an empty catalogue: after that the modules are the content managers' (/content/modules)."""
    if db.scalar(select(Module.id).limit(1)) is not None:
        return 0
    n = 0
    for m in read("modules"):
        chapters = [_chapter(m["id"], ci, c) for ci, c in enumerate(m.get("chapters") or [])]
        db.add(
            Module(
                id=m["id"],
                unit_code=m.get("unitCode"),
                name=m["name"],
                short_name=m["shortName"],
                year=m["year"],
                description=m.get("description") or "",
                icon=m.get("icon"),
                art=m.get("art"),
                position=m.get("position", 0),
                chapters=chapters,
            )
        )
        n += 1
    db.flush()
    return n


# Chapters the first catalogue held by mistake, each with its lessons' stand-ins in the chapter it repeats:
# MN1178's second "International Project Management", whose only lesson was a half-downloaded file.
BROKEN_CHAPTERS: dict[str, dict[str, str]] = {"fjdyedyg": {"6z8mmrtu": "me34n26c"}}
# Lessons the seed takes out, each with the lesson that stands in for it: a video that is gone (YouTube refuses the id)
# or one that moved to a chapter of its own.
RETIRED_LESSONS: dict[str, str] = {
    "q6nv536p": "v2m4nyhh",  # MN1178 international HRM: the broken video; the first of its new lessons
    "3fgvbn25": "ruqengyv",  # EC2020: the serial-correlation lecture, from Time series to Autocorrelation (ch 14)
}


def _to_stand_in(db: Session, lesson_id: str, stand_in: str) -> None:
    """Students' notes and study-board cards on a lesson that goes move to its stand-in; a note loses its lesson, and
    a card goes, when the stand-in is gone too or the card's board already holds it."""
    to = stand_in if db.get(Lesson, stand_in) is not None else None
    db.execute(update(Note).where(Note.lesson_id == lesson_id).values(lesson_id=to))
    cards = BoardCard.lesson_id == lesson_id
    if to is not None:  # a board holds a lesson once: where it holds both, the broken one's card goes
        has_it = select(BoardCard.board_id).where(BoardCard.lesson_id == to)
        db.execute(update(BoardCard).where(cards, BoardCard.board_id.not_in(has_it)).values(lesson_id=to))
    db.execute(delete(BoardCard).where(cards))


def remove_broken_chapters(db: Session) -> int:
    """BROKEN_CHAPTERS, removed wherever they still are. Students' notes and study-board cards on their lessons move
    to the stand-in lesson; a note loses its lesson, and a card goes, when the stand-in is gone too or the card's
    board already holds it. Watched lessons and tags go with the chapter.
    The module's chapters are numbered again and its version goes up, so an editor open on it reloads first."""
    n = 0
    for chapter_id, stand_ins in BROKEN_CHAPTERS.items():
        chapter = db.get(Chapter, chapter_id)
        if chapter is None:
            continue
        for lesson_id, stand_in in stand_ins.items():
            _to_stand_in(db, lesson_id, stand_in)
        module = chapter.module
        module.chapters.remove(chapter)
        db.delete(chapter)
        for position, c in enumerate(module.chapters):
            c.position = position
        module.version += 1
        db.flush()
        n += 1
    return n


def remove_retired_lessons(db: Session) -> int:
    """RETIRED_LESSONS, removed wherever they still are, after the new lessons came (a stand-in is usually one of
    them): their notes and cards move to the stand-in (_to_stand_in), watched marks and tags go with the lesson. The
    chapter's lessons are numbered again and the module's version goes up. How many lessons it removed."""
    n = 0
    for lesson_id, stand_in in RETIRED_LESSONS.items():
        lesson = db.get(Lesson, lesson_id)
        if lesson is None:
            continue
        _to_stand_in(db, lesson_id, stand_in)
        chapter = lesson.chapter
        chapter.lessons.remove(lesson)
        db.delete(lesson)
        for position, other in enumerate(chapter.lessons):
            other.position = position
        chapter.module.version += 1
        db.flush()
        n += 1
    return n


# What the audit log calls a batch of the seed's later chapters and lessons reaching a module (load_new_lessons).
SEED_LESSONS = "module.seed_lessons"
_Placed = TypeVar("_Placed", Chapter, Lesson)


def _insert(items: list[_Placed], item: _Placed, before: list[str]) -> None:
    """A new chapter or lesson goes right after the nearest of the ones the seed file has before it that its module or
    chapter still has, wherever a content manager moved that one (first when it has none of them); the positions
    follow."""
    ids = [x.id for x in items]
    at = next((ids.index(i) + 1 for i in reversed(before) if i in ids), 0)
    items.insert(at, item)
    for position, x in enumerate(items):
        x.position = position


def load_new_lessons(db: Session) -> int:
    """Chapters and lessons modules.json gained after catalogues were loaded: each is marked with the batch that
    brought it ("addedIn" on a new chapter, which brings its lessons, or on a lesson added to a chapter there was,
    including one a batch before brought; batches go in the order of their names).
    A batch reaches each module once, the audit log keeps that it did (SEED_LESSONS, the Hub via cli), and after that
    the module is the content managers' again: a chapter or lesson they remove stays removed, and a module they
    removed isn't brought back. A new chapter goes where the seed file has it among the chapters the module still
    has, and a new lesson where the seed file has it among the lessons its chapter still has, so a catalogue loaded
    before them ends up as a new one starts. The module's version goes up, so an editor open on it reloads first. How
    many lessons it added."""
    done = {
        (target, (data or {}).get("batch"))
        for target, data in db.execute(
            select(AuditEntry.target_id, AuditEntry.data).where(AuditEntry.action == SEED_LESSONS)
        )
    }
    n = 0
    for spec in read("modules"):
        chapters = spec.get("chapters") or []
        batches = {c["addedIn"] for c in chapters if c.get("addedIn")} | {
            v["addedIn"] for c in chapters for v in c.get("videos") or [] if v.get("addedIn")
        }
        module = db.get(Module, spec["id"])
        for batch in sorted(batches):
            if module is None or (module.id, batch) in done:
                continue
            added = 0
            for c in chapters:
                chapter = db.get(Chapter, c["id"])
                if chapter is None:
                    if c.get("addedIn") == batch:
                        chapter = _chapter(module.id, 0, c, batch)
                        _insert(module.chapters, chapter, [x["id"] for x in chapters[: chapters.index(c)]])
                        added += len(chapter.lessons)
                    continue
                videos = c.get("videos") or []
                for vi, v in enumerate(videos):
                    if v.get("addedIn") == batch and db.get(Lesson, v["id"]) is None:
                        _insert(chapter.lessons, _lesson(module.id, 0, v), [x["id"] for x in videos[:vi]])
                        added += 1
            if added:
                module.version += 1
            data = {"title": module.name, "batch": batch, "lessons": added, "via": "cli"}
            audit.record(db, None, SEED_LESSONS, "module", module.id, data)
            db.flush()  # a later batch finds the chapters this one brought
            n += added
    db.flush()
    return n


SEED_ORDER = "module.seed_order"
# Modules whose chapters the seed file puts in a new order, by batch: each reaches a module once (the audit log keeps
# that it did), after which the order is the content managers' again.
CHAPTER_ORDERS: dict[str, tuple[str, ...]] = {
    "2026-11e": ("business",),  # MN1178: the guide's ch 14 (international HRM) before ch 15 (project management)
    "2026-11f": ("econometrics",),  # EC2020: the guide's chapters 2-15 in order (Time series after Binary response)
}
SEED_LESSON_ORDER = "chapter.seed_order"
# Chapters whose lessons the seed file puts in a new order, by batch, the same way.
LESSON_ORDERS: dict[str, tuple[str, ...]] = {
    # MT3095 Mathematical analysis: the 2026-11b lessons (guide 8.4, 8.7.5, 8.7.6, 8.8.1) and the 8.8.3-8.8.4 ones
    # after them move from the chapter's end to their places in the guide's chapter 8 order
    "2026-11i": ("mssrt47e",),
}


def _seed_orders_done(db: Session, action: str) -> set[tuple[str | None, str | None]]:
    return {
        (target, (data or {}).get("batch"))
        for target, data in db.execute(select(AuditEntry.target_id, AuditEntry.data).where(AuditEntry.action == action))
    }


def _in_seed_order(items: list[_Placed], seed_ids: list[str]) -> tuple[list[_Placed], int]:
    """The items in the seed file's order: the seed's items take the places they hold among themselves, so one a
    content manager added keeps its own; the positions follow. -> (the items, how many changed place)."""
    order = {i: n for n, i in enumerate(seed_ids)}
    items = list(items)
    slots = [i for i, x in enumerate(items) if x.id in order]
    ordered = sorted((items[i] for i in slots), key=lambda x: order[x.id])
    moved = sum(items[i] is not x for i, x in zip(slots, ordered, strict=True))
    for i, x in zip(slots, ordered, strict=True):
        items[i] = x
    for position, x in enumerate(items):
        x.position = position
    return items, moved


def load_chapter_order(db: Session) -> int:
    """The chapters of a module CHAPTER_ORDERS names, put in the seed file's order, once per (module, batch)
    (_in_seed_order). How many modules it reordered."""
    done = _seed_orders_done(db, SEED_ORDER)
    specs = {m["id"]: m for m in read("modules")}
    n = 0
    for batch, module_ids in CHAPTER_ORDERS.items():
        for module_id in module_ids:
            module = db.get(Module, module_id)
            if module is None or (module_id, batch) in done or module_id not in specs:
                continue
            seed = [c["id"] for c in specs[module_id].get("chapters") or []]
            module.chapters, moved = _in_seed_order(module.chapters, seed)
            if moved:
                module.version += 1
                n += 1
            data = {"title": module.name, "batch": batch, "moved": moved, "via": "cli"}
            audit.record(db, None, SEED_ORDER, "module", module.id, data)
    db.flush()
    return n


def load_lesson_order(db: Session) -> int:
    """The lessons of a chapter LESSON_ORDERS names, put in the seed file's order, once per (chapter, batch)
    (_in_seed_order); the module's version goes up, so an editor open on it reloads first. How many chapters it
    reordered."""
    done = _seed_orders_done(db, SEED_LESSON_ORDER)
    specs = {c["id"]: c for m in read("modules") for c in m.get("chapters") or []}
    n = 0
    for batch, chapter_ids in LESSON_ORDERS.items():
        for chapter_id in chapter_ids:
            chapter = db.get(Chapter, chapter_id)
            if chapter is None or (chapter_id, batch) in done or chapter_id not in specs:
                continue
            seed = [v["id"] for v in specs[chapter_id].get("videos") or []]
            chapter.lessons, moved = _in_seed_order(chapter.lessons, seed)
            if moved:
                chapter.module.version += 1
                n += 1
            data = {"title": chapter.title, "module": chapter.module.name, "batch": batch, "moved": moved, "via": "cli"}
            audit.record(db, None, SEED_LESSON_ORDER, "chapter", chapter.id, data)
    db.flush()
    return n


def load_unit_codes(db: Session) -> int:
    """The seed's unit code for a module that has none (Year 3's first catalogue had none): a code a content manager
    set stays, and a code another module already has isn't given twice. How many modules it gave one."""
    taken = set(db.scalars(select(Module.unit_code).where(Module.unit_code.is_not(None))))
    n = 0
    for spec in read("modules"):
        code = spec.get("unitCode")
        module = db.get(Module, spec["id"])
        if module is None or module.unit_code is not None or not code or code in taken:
            continue
        module.unit_code = code
        module.version += 1
        taken.add(code)
        n += 1
    db.flush()
    return n


def load_chapter_words(db: Session) -> int:
    """The seed's words for search on chapters that have none yet (a catalogue loaded before they were written): a
    chapter a content manager gave words keeps them."""
    n = 0
    for m in read("modules"):
        for c in m.get("chapters") or []:
            words = c.get("keywords") or []
            chapter = db.get(Chapter, c["id"]) if words else None
            if chapter is not None and not chapter.keywords:
                chapter.keywords = list(words)
                n += 1
    db.flush()
    return n


def _deleted(db: Session, action: str) -> set[str]:
    """Targets a moderator deleted (from the audit log), so the seed doesn't bring them back."""
    return {t for t in db.scalars(select(AuditEntry.target_id).where(AuditEntry.action == action)) if t}


# ── calendar ─────────────────────────────────────────────────────────────────────────────────


def _deleted_events(db: Session) -> set[str]:
    """Dates a moderator deleted. Not the seed's own retired batch: those ids left calendar.json, so they can't come
    back, and a checked date that later takes one of them must reach installs the batch cleaned."""
    rows = db.execute(select(AuditEntry.target_id, AuditEntry.data).where(AuditEntry.action == "calendar.delete")).all()
    return {t for t, data in rows if t and (data or {}).get("batch") != RETIRED_EVENTS_BATCH}


def load_calendar(db: Session) -> int:
    skip = set(db.scalars(select(CalendarEvent.id))) | _deleted_events(db)
    modules = set(db.scalars(select(Module.id)))
    n = 0
    for e in read("calendar"):
        if e["id"] in skip:
            continue
        module_id = e.get("moduleId")
        db.add(
            CalendarEvent(
                id=e["id"],
                date=dt.date.fromisoformat(e["date"]),
                end_date=dt.date.fromisoformat(e["endDate"]) if e.get("endDate") else None,
                time=e.get("time"),
                place=e.get("place"),
                title=e["title"],
                type=e["type"],
                year=e.get("year"),
                module_id=module_id if module_id in modules else None,
                unit_code=e.get("unitCode"),
                duration=e.get("duration"),
                rules=e.get("rules"),
                source=e.get("source"),
                checked_on=dt.date.fromisoformat(e["checkedOn"]) if e.get("checkedOn") else None,
                employer_id=e.get("employerId"),
                sample=bool(e.get("sample")),
                resit=bool(e.get("resit")),
            )
        )
        skip.add(e["id"])
        n += 1
    db.flush()
    return n


# Dates the seed once had that were made up, by id: the prototype's 2026-27 placeholders and the Hub's launch day
# (COM-374). A batch leaves each install once (SEED_RETIRED_EVENTS), so a real date that later takes one of these
# ids stays. A checked date may take one of the ids ("Classes resume (BIBF)", 2027-01-03-term, COM-406): the step
# runs before the calendar step, so an install that still has the made-up row loses it and loads the checked one in
# the same start, and load_calendar ignores the batch's deletions.
RETIRED_EVENTS_BATCH = "2026-11-placeholders"
RETIRED_EVENTS: frozenset[str] = frozenset(
    {
        "2026-10-06-hub-launch-event",
        "2026-10-11-advanced-stats-inferential-revision",
        "2026-10-12-mathematics-revision",
        "2026-10-14-mathematics-mock",
        "2026-10-15-advanced-stats-inferential-mock",
        "2026-10-18-machine-learning-deadline",
        "2026-10-20-business-analytics-deadline",
        "2026-11-01-deadline",
        "2026-12-01-machine-learning-mock",
        "2026-12-02-statistics-deadline",
        "2026-12-03-advanced-stats-distribution-mock",
        "2026-12-03-business-mock",
        "2026-12-05-statistics-mock",
        "2026-12-08-asset-pricing-mock",
        "2026-12-10-programming-data-science-mock",
        "2026-12-16-break",
        "2027-01-03-term",
        "2027-01-14-results",
        "2027-08-05-results",
    }
)
# What the audit log calls the batch leaving an install (remove_retired_events).
SEED_RETIRED_EVENTS = "calendar.seed_retire"


def remove_retired_events(db: Session) -> int:
    """RETIRED_EVENTS, removed from an install that still has them, once: each is deleted the way a moderator deletes
    a date (services/calendar.py delete_event, by the Hub), so the audit log keeps it; a date request on it stays,
    without its date. load_calendar ignores these deletions (the ids are no longer in calendar.json), so a checked
    date that takes one of the ids later still loads. A student who hid one of them no longer does, so hiding the
    made-up date doesn't hide a checked one under the same id. How many dates it removed."""
    done = {
        (data or {}).get("batch")
        for data in db.scalars(select(AuditEntry.data).where(AuditEntry.action == SEED_RETIRED_EVENTS))
    }
    if RETIRED_EVENTS_BATCH in done:
        return 0
    n = 0
    for event_id in sorted(RETIRED_EVENTS):
        event = db.get(CalendarEvent, event_id)
        if event is None:
            continue
        data = {"title": event.title, "date": event.date.isoformat(), "batch": RETIRED_EVENTS_BATCH, "via": "cli"}
        audit.record(db, None, "calendar.delete", "calendar_event", event.id, data)
        db.delete(event)
        db.execute(
            update(CalendarPrefs)
            .where(CalendarPrefs.hidden_events.contains([event_id]))
            .values(hidden_events=func.array_remove(CalendarPrefs.hidden_events, event_id))
        )
        n += 1
    audit.record(db, None, SEED_RETIRED_EVENTS, None, None, {"batch": RETIRED_EVENTS_BATCH, "events": n, "via": "cli"})
    db.flush()
    return n


# Dates the seed later gave another type, by batch: {id: (the type it had, the one it has now)}. calendar.json holds the
# new type, so a new install loads it; an install that loaded the old one gets the new one once (SEED_RETYPED_EVENTS),
# where the date still has the old type. A date a moderator retyped or deleted is left, then and later.
# 2026-11-bibf-mocks (COM-416): BIBF's two mock weeks were loaded as programme events (COM-406), which Home's Up next
# leaves to the calendar page; as mocks, it counts down to them. No module and all years, so no module's exam.
RETYPED_EVENTS: dict[str, dict[str, tuple[str, str]]] = {
    "2026-11-bibf-mocks": {"2026-12-06-event": ("event", "mock"), "2027-04-04-event": ("event", "mock")},
}
# What the audit log calls a batch reaching an install (retype_events).
SEED_RETYPED_EVENTS = "calendar.seed_retype"


def retype_events(db: Session) -> int:
    """RETYPED_EVENTS, each batch once per install: a date that still has its old type takes the new one, quietly (no
    notice: its day doesn't change), with a calendar.update row by the Hub, as a moderator's change has. How many dates
    it retyped."""
    done = {
        (data or {}).get("batch")
        for data in db.scalars(select(AuditEntry.data).where(AuditEntry.action == SEED_RETYPED_EVENTS))
    }
    n = 0
    for batch, events in RETYPED_EVENTS.items():
        if batch in done:
            continue
        retyped = 0
        for event_id, (was, now) in sorted(events.items()):
            event = db.get(CalendarEvent, event_id)
            if event is None or event.type != was:
                continue
            event.type = now
            data = {"title": event.title, "fields": ["type"], "was": was, "batch": batch, "via": "cli"}
            audit.record(db, None, "calendar.update", "calendar_event", event.id, data)
            retyped += 1
        audit.record(db, None, SEED_RETYPED_EVENTS, None, None, {"batch": batch, "events": retyped, "via": "cli"})
        n += retyped
    db.flush()
    return n


# ── newsletter ───────────────────────────────────────────────────────────────────────────────


def seed_issue(raw: dict[str, Any]) -> IssueCreate:
    """An issue from the seed file, checked against the API's schema."""
    return IssueCreate.model_validate(raw)


def load_newsletter(db: Session) -> int:
    """Issues come in as drafts: they were written around placeholder editors and wait for a moderator's review."""
    deleted = {
        s
        for s in db.scalars(select(AuditEntry.data["slug"].astext).where(AuditEntry.action == "newsletter.delete"))
        if s
    }
    skip = set(db.scalars(select(NewsletterIssue.slug))) | deleted
    n = 0
    for raw in read("newsletter"):
        if raw["slug"] in skip:
            continue
        db.add(newsletter.new_draft(seed_issue(raw)))
        skip.add(raw["slug"])
        n += 1
    db.flush()
    return n


# ── career ───────────────────────────────────────────────────────────────────────────────────


def load_career(db: Session) -> int:
    """Once, as starting content: after that the document is its editors' (PUT /career), and is never loaded over."""
    if db.get(ContentDoc, career.CAREER_KEY) is not None:
        return 0
    doc = CareerDoc.model_validate(read("career"))
    db.add(ContentDoc(key=career.CAREER_KEY, data=career.stored(doc)))
    db.flush()
    return 1


# ── the Drive folders the import reads ───────────────────────────────────────────────────────


@dataclass(frozen=True)
class SeedFolder:
    kind: str
    title: str
    url: str
    author_name: str | None = None


def _clean_name(name: str) -> str:
    """Drops leading symbols, emoji and pictographs ('𓇼🧽🍍 Patrick: Business Edition' -> 'Patrick: Business
    Edition'). Hieroglyphs count as letters in Unicode, so anything outside the Basic Multilingual Plane goes too."""
    i = 0
    while i < len(name) and (not name[i].isalnum() or ord(name[i]) > 0xFFFF):
        i += 1
    return name[i:].strip()


def module_folders(m: dict[str, Any]) -> Iterator[SeedFolder]:
    """A module's shared Drive folders (and files) and students' notes, as the import's sources, each URL once."""
    r: dict[str, Any] = m.get("resources") or {}
    folders: list[SeedFolder] = []
    if r.get("materials"):
        folders.append(SeedFolder("course-materials", "Course materials", r["materials"]))
    if r.get("exercises"):
        folders.append(SeedFolder("exercises", "Exercises", r["exercises"]))
    if r.get("vle"):
        # One folder can hold both: then it is where the past papers are.
        if r["vle"] == r.get("olderExams"):
            folders.append(SeedFolder("past-paper", "VLE and older exams", r["vle"]))
        else:
            folders.append(SeedFolder("vle-materials", "VLE materials", r["vle"]))
    if r.get("olderExams"):
        folders.append(SeedFolder("past-paper", "Past exams", r["olderExams"]))
    if r.get("cheatSheet"):
        folders.append(SeedFolder("cheat-sheet", "Cheat sheet", r["cheatSheet"]))
    for note in m.get("notes") or []:
        url, raw = note.get("url"), (note.get("name") or "").strip()
        if not url or not raw:
            continue
        author = (note.get("author") or "").strip() or None
        name = _clean_name(raw) or raw
        title = f"{author}'s notes" if author and author == raw else name
        folders.append(SeedFolder("notes", title, url, author))

    seen: set[str] = set()
    for folder in folders:
        if not folder.url.startswith("https://") or folder.url in seen:
            continue
        seen.add(folder.url)
        yield folder


def load_drive_folders(db: Session) -> int:
    """The modules' Drive folders, for the import (DriveFolder): new ones are added, existing ones left as they are."""
    modules = set(db.scalars(select(Module.id)))
    known = set(db.execute(select(DriveFolder.module_id, DriveFolder.url)).tuples())
    n = 0
    for spec in read("modules"):
        if spec["id"] not in modules:
            continue
        for folder in module_folders(spec):
            if (spec["id"], folder.url) in known:
                continue
            db.add(
                DriveFolder(
                    module_id=spec["id"],
                    kind=folder.kind,
                    title=folder.title,
                    url=folder.url,
                    author_name=folder.author_name,
                )
            )
            known.add((spec["id"], folder.url))
            n += 1
    db.flush()
    return n


# Drive folders the hub no longer reads (module id, the folder's link): MT1186's topic workbooks, which repeat the
# lessons. The seed deletes the folder from any database that has it and removes the files the import brought from it.
RETIRED_FOLDERS: frozenset[tuple[str, str]] = frozenset(
    {("mathematics", "https://drive.google.com/drive/folders/13n0MsLtWx7b8jhtll4B6spZwtVenGWbk?sort=13&direction=a")}
)


def remove_retired_folders(db: Session) -> int:
    """RETIRED_FOLDERS, wherever they still are: their library files become `removed` (nothing serves them; the daily
    sweep deletes them from the bucket, services/library.py sweep_files) and the folder goes, so the import never reads
    it again. Their import keys stay on the rows, so the files never come back. How many files it removed."""
    n = 0
    for module_id, url in RETIRED_FOLDERS:
        folder = db.scalar(select(DriveFolder).where(DriveFolder.module_id == module_id, DriveFolder.url == url))
        if folder is None:
            continue
        from_it = select(LibraryItem).where(LibraryItem.drive_folder_id == folder.id)
        for item in db.scalars(from_it.where(LibraryItem.status != ItemStatus.removed)):
            item.status = ItemStatus.removed
            n += 1
        db.delete(folder)
    db.flush()
    return n


# Files the Drive import brought in that the library doesn't keep, by import key: the second copy of ST2187's October
# 2025 paper (the same paper, saved twice).
RETIRED_FILES: frozenset[str] = frozenset({"drive/business-analytics/1tDw9xCyvImiJz-pSWIciypp6DZMDJmis"})
# Files the import filed under the wrong kind, by import key: ST2195's 2023 preliminary paper with its solutions.
REFILED: dict[str, LibraryKind] = {"drive/programming-data-science/1cJLMAhOalmMn_fAjTMiKOmskY7sNk8GW": "exam-solutions"}


def fix_library_files(db: Session) -> int:
    """RETIRED_FILES become `removed` and REFILED files take their kind, wherever they are still as imported. Neither is
    a past paper any more, so their question tags go. Their import keys stay, so the import never brings them back.
    How many files it changed."""
    n = 0
    keys = RETIRED_FILES | REFILED.keys()
    for item in db.scalars(select(LibraryItem).where(LibraryItem.import_key.in_(keys))):
        if item.import_key in RETIRED_FILES and item.status != ItemStatus.removed:
            item.status = ItemStatus.removed
        elif item.import_key in REFILED and item.kind == "past-paper":
            item.kind = REFILED[item.import_key]
        else:
            continue
        db.execute(delete(PaperQuestion).where(PaperQuestion.item_id == item.id))
        n += 1
    db.flush()
    return n


def tidy_home_blocks(db: Session) -> int:
    """Saved site settings keep to the blocks Home has: a block that is gone leaves Home's default layout. 1 when it
    changed them."""
    row = db.get(ContentDoc, "site")
    blocks = row.data.get("homeBlocks") if row is not None and isinstance(row.data, dict) else None
    if row is None or not isinstance(blocks, list):
        return 0
    kept = [b for b in blocks if b in get_args(HomeBlock)]
    if kept == blocks:
        return 0
    row.data = {**row.data, "homeBlocks": kept}
    row.version += 1
    db.flush()
    return 1


# ── Daily ────────────────────────────────────────────────────────────────────────────────────

DAILY = DATA / "daily"


def daily_guess_words() -> list[str]:
    """The word game's starting guess list: a dictionary's five-letter words, public like any word list."""
    return [w.upper() for w in (DAILY / "guesses.txt").read_text(encoding="utf-8").split()]


def load_daily(db: Session) -> int:
    """The themes, once, into a Daily that has none (out of the rotation until they have puzzles), and the word game's
    guess list into a Daily whose list is short. The puzzles (answers, groups, questions, vocabulary) stay out of the
    public repository: they come from a content file (`python -m app.cli daily-content import FILE`) or from Manage."""
    added = 0
    if db.scalar(select(DailyTheme.id).limit(1)) is None:
        themes = json.loads((DAILY / "themes.json").read_text(encoding="utf-8"))
        for position, t in enumerate(themes):
            db.add(DailyTheme(id=t["id"], title=t["title"], blurb=t["blurb"], position=position, in_rotation=False))
        added += len(themes)
    added += top_up_guess_list(db)
    db.flush()
    return added


# A guess list shorter than this never got the shipped one (a content file loaded first brings its answers only), and
# the word game refuses everyday guesses. Editors take words off a full list one by one, never this many.
SHORT_GUESS_LIST = 5_000


def guess_list_size(db: Session) -> int:
    return db.scalar(select(func.count()).select_from(DailyGuessWord)) or 0


def top_up_guess_list(db: Session) -> int:
    """The shipped guess list, into a list that is short; a full list keeps the words editors took off it. How many
    words it added."""
    if guess_list_size(db) >= SHORT_GUESS_LIST:
        return 0
    return add_guess_words(db, daily_guess_words())


def add_guess_words(db: Session, words: Sequence[str]) -> int:
    """The words the guess list lacks, added; how many."""
    if not words:
        return 0
    before = guess_list_size(db)
    db.execute(pg_insert(DailyGuessWord).on_conflict_do_nothing(), [{"word": w} for w in words])
    return guess_list_size(db) - before


# ── past questions ───────────────────────────────────────────────────────────────────────────


def load_chapter_outlines(db: Session) -> int:
    """What each module's study guide says its chapters cover (services/chapter_outlines.py), for Claude's tags."""
    return chapter_outlines.load(db, read(chapter_outlines.SEED_FILE))


def load_paper_questions(db: Session) -> int:
    """Claude's tags of past papers' questions (`python -m app.cli export-question-tags` writes the file), on the
    papers this install has: services/question_tagging.py import_tags() says what it leaves out."""
    return question_tagging.import_tags(db, read(question_tagging.SEED_FILE))


def load_report_answers(db: Session) -> int:
    """Whether each examiners' report already read works through its questions, and where each question starts
    (services/report_answers.py). It reads them all again each time, so a new install or a changed reader is never
    left with stale pages; how many reports."""
    return report_answers.backfill(db)[0]


# Order matters: Drive folders and calendar events refer to modules, the tags to chapters and papers.
SECTIONS: dict[str, Callable[[Session], int]] = {
    "modules": load_modules,
    "broken-chapters": remove_broken_chapters,
    "new-lessons": load_new_lessons,
    "retired-lessons": remove_retired_lessons,
    "unit-codes": load_unit_codes,
    "chapter-order": load_chapter_order,
    "lesson-order": load_lesson_order,
    "chapter-words": load_chapter_words,
    "chapter-outlines": load_chapter_outlines,
    "retired-events": remove_retired_events,  # before the calendar: a checked date may take a made-up one's id
    "calendar": load_calendar,
    "retyped-events": retype_events,  # after the calendar: a new install loads the new type and has nothing to retype
    "newsletter": load_newsletter,
    "career": load_career,
    "drive-folders": load_drive_folders,
    "retired-folders": remove_retired_folders,
    "library-files": fix_library_files,
    "home-blocks": tidy_home_blocks,
    "daily": load_daily,
    "paper-questions": load_paper_questions,
    "report-answers": load_report_answers,
}


def load_all(db: Session, only: str | None = None) -> dict[str, int]:
    """-> {section: rows inserted}."""
    report: dict[str, int] = {}
    for name, fn in SECTIONS.items():
        if only and name != only:
            continue
        report[name] = fn(db)
    return report
