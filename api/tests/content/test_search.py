"""Site-wide search. The module catalogue comes from the seed; everything else is made here, so editing the seeded
calendar, library or newsletter never breaks these tests (code quality review CQ-7)."""

from __future__ import annotations

import datetime as dt
from collections.abc import Callable
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.text import snippet
from app.core.time import bahrain_today, utcnow
from app.models import (
    CalendarEvent,
    ForumThread,
    IssueStatus,
    ItemSource,
    ItemStatus,
    LibraryItem,
    LibraryText,
    Module,
    NewsletterIssue,
    PostStatus,
    TextStatus,
    User,
)
from app.services.forum.text import to_plain_text
from app.services.search import words
from tests.content.conftest import API

Clients = Callable[..., TestClient]
ST2133 = "advanced-stats-distribution"


def _link(slug: str, title: str, kind: str, module_id: str = ST2133, year: int = 2) -> LibraryItem:
    return LibraryItem(
        slug=slug,
        source=ItemSource.link,
        kind=kind,
        title=title,
        module_id=module_id,
        year=year,
        url=f"https://drive.example.com/{slug}",
        status=ItemStatus.published,
        published_at=utcnow(),
    )


def _issue(slug: str, number: int, title: str, date: dt.date, text: str, status: IssueStatus) -> NewsletterIssue:
    return NewsletterIssue(
        slug=slug,
        number=number,
        title=title,
        date=date,
        cover={"tone": "navy", "lines": []},
        dek="The first issue of the year.",
        summary="",
        editors=["The editors"],
        sections=[{"id": "story", "title": "Our story", "blocks": [{"type": "p", "text": text, "lead": False}]}],
        status=status,
        published_at=utcnow() if status == IssueStatus.published else None,
    )


@pytest.fixture
def content(db: Session, student: User, modules: dict[str, Module]) -> None:
    db.add_all(
        [
            ForumThread(
                slug="how-do-i-find-the-mgf-of-a-gamma-distribution",
                title="How do I find the MGF of a gamma distribution?",
                body="I keep getting **stuck** on [question 3](https://example.com/q3). Any `tips` for the *MGF*?",
                category="year-2",
                module_id=ST2133,
                author_id=student.id,
                reply_count=1,
            ),
            ForumThread(
                slug="hidden-gamma-spam",
                title="Cheap gamma distribution answers",
                body="spam",
                category="general",
                author_id=student.id,
                status=PostStatus.hidden,
            ),
            LibraryItem(
                slug="pending-gamma-notes",
                source=ItemSource.file,
                kind="notes",
                title="Gamma distribution notes",
                status=ItemStatus.pending,
                uploaded_by=student.id,
            ),
            _link("st2133-course-materials", "Course materials", "course-materials"),
            _link("st2133-past-exams", "Past exams", "past-paper"),
            _link("st2133-saras-notes", "Sara's notes", "notes"),
            _link("ec1002-course-materials", "Course materials", "course-materials", "economics", 1),
            CalendarEvent(
                id="2026-10-30-advanced-stats-distribution-exam",
                date=dt.date(2026, 10, 30),
                title="ST2133 Distribution Theory (October exam)",
                type="exam",
                year=2,
                module_id=ST2133,
                unit_code="ST2133",
            ),
            CalendarEvent(
                id="2026-12-01-machine-learning-mock",
                date=dt.date(2026, 12, 1),
                title="Machine Learning mock exam",
                type="mock",
                year=3,
                module_id="machine-learning",
                sample=True,
            ),
            _issue(
                "launch-edition",
                1,
                "Launch edition",
                dt.date(2026, 10, 6),
                "Our team reached the final of the CFA Research Challenge in Dubai.",
                IssueStatus.published,
            ),
            _issue("pilot", 0, "The pilot", dt.date(2026, 9, 1), "Testing testing, one two.", IssueStatus.draft),
        ]
    )
    db.commit()


def search(client: TestClient, q: str, **params: Any) -> dict[str, Any]:
    r = client.get(f"{API}/search", params={"q": q, **params})
    assert r.status_code == 200, r.text
    body: dict[str, Any] = r.json()
    return body


def titles(hits: list[dict[str, Any]]) -> list[str]:
    return [h["title"] for h in hits]


def test_one_search_box_for_everything(content: None, client_for: Clients) -> None:
    res = search(client_for(), "distribution theo", limit=20)
    assert res["query"] == "distribution theo"
    assert titles(res["modules"]) == ["Advanced Statistics: Distribution Theory"]
    module = res["modules"][0]
    assert (module["type"], module["id"], module["url"], module["meta"]) == (
        "module",
        "advanced-stats-distribution",
        "/modules/advanced-stats-distribution",
        "ST2133 · Year 2",
    )
    assert module["snippet"]
    # library items match through their module's name
    assert {h["meta"] for h in res["library"]} == {
        "Course materials · ST2133",
        "Past paper · ST2133",
        "Students\u2019 notes · ST2133",
    }
    assert all(h["url"].startswith("/library/st2133-") for h in res["library"])
    # events by title (the October exam names the module)
    event = next(h for h in res["events"] if "October exam" in h["title"])
    assert event["url"] == "/calendar?date=2026-10-30&event=2026-10-30-advanced-stats-distribution-exam"
    assert event["meta"] == "Exam · Year 2"
    assert event["date"].startswith("2026-10-30T00:00:00")


def test_threads_are_found_with_plain_snippets_and_hidden_ones_never(content: None, client_for: Clients) -> None:
    res = search(client_for(), "mgf gam")
    assert titles(res["threads"]) == ["How do I find the MGF of a gamma distribution?"]
    hit = res["threads"][0]
    assert hit["url"] == "/forum/how-do-i-find-the-mgf-of-a-gamma-distribution"
    assert hit["meta"] == "ST2133 · 1 reply"
    assert hit["snippet"] == "I keep getting stuck on question 3. Any tips for the MGF?"
    everything = search(client_for(), "gamma", limit=20)
    assert "Cheap gamma distribution answers" not in titles(everything["threads"])
    assert "Gamma distribution notes" not in titles(everything["library"])  # pending: not public


def test_issues_are_found_by_their_copy_once_published(content: None, client_for: Clients) -> None:
    res = search(client_for(), "research challenge")
    assert titles(res["issues"]) == ["Launch edition"]
    hit = res["issues"][0]
    assert (hit["url"], hit["meta"]) == ("/newsletter/launch-edition", "Issue 01 · 6 Oct 2026")
    assert "Research Challenge" in hit["snippet"]
    assert search(client_for(), "testing testing")["issues"] == []  # the pilot is still a draft


def test_module_aliases_prefixes_and_types(content: None, client_for: Clients) -> None:
    guest = client_for()
    assert "Introduction to Mathematical Statistics" in titles(search(guest, "stats")["modules"])
    assert titles(search(guest, "metrics")["modules"]) == ["Elements of Econometrics"]
    assert titles(search(guest, "econometr")["modules"]) == ["Elements of Econometrics"]
    assert titles(search(guest, "EC202")["modules"]) == ["Elements of Econometrics"]

    only_modules = search(guest, "econometrics", types=["module"])
    assert only_modules["modules"]
    assert not (only_modules["events"])
    assert not (only_modules["library"])
    assert len(search(guest, "course", types=["library"], limit=2)["library"]) == 2
    assert search(guest, "++") == {
        "query": "++",
        "corrected": None,
        "threads": [],
        "library": [],
        "issues": [],
        "modules": [],
        "lessons": [],
        "events": [],
    }
    assert guest.get(f"{API}/search").status_code == 422
    assert guest.get(f"{API}/search", params={"q": "x", "types": "people"}).status_code == 422
    assert guest.get(f"{API}/search", params={"q": "x", "limit": 51}).status_code == 422


def test_search_takes_the_nicknames_admins_give_modules(
    content: None, client_for: Clients, make_user: Callable[..., User]
) -> None:
    guest = client_for()
    assert search(guest, "probability")["modules"] == []
    admin = client_for(make_user(name="Amina Admin", roles=("student", "admin")))
    site = admin.get(f"{API}/site/edit").json()
    site["data"]["searchNicknames"].append({"id": "probability", "word": "Probability", "finds": "distribution"})
    site["data"]["searchNicknames"] = [n for n in site["data"]["searchNicknames"] if n["word"] != "metrics"]
    assert admin.put(f"{API}/site", json={"version": site["version"], "data": site["data"]}).status_code == 200
    assert titles(search(guest, "probability")["modules"]) == ["Advanced Statistics: Distribution Theory"]
    gone = search(guest, "metrics")  # that nickname went: as typed it finds nothing, only spelling tolerance helps
    assert gone["corrected"], gone


def test_dates_not_confirmed_yet_say_so(content: None, client_for: Clients) -> None:
    hits = search(client_for(), "machine learning mock", types=["event"])["events"]
    assert titles(hits) == ["Machine Learning mock exam"]
    assert hits[0]["snippet"] == "Not confirmed yet."  # not "sample date" (ui-ux review UX-13)


def test_thread_snippets_read_as_in_the_forum(db: Session, content: None, student: User, client_for: Clients) -> None:
    """One way to turn a post into plain text (code quality review CQ-6): the forum's. And a thread without a module
    is placed by its category's label, from the forum's taxonomy."""
    body = (
        "## Revision plan\n\n![timetable](/api/v1/media/0b5a3f4e-8c1d-4c55-9a51-3d1c1c2b9e10)\n\n"
        "1. Read *chapter 4*\n2. Try the ==quiz== at [the VLE](https://vle.example.com)\n\n```r\nsummary(fit)\n```"
    )
    db.add(
        ForumThread(
            slug="zebrafinch-revision-plan",
            title="Zebrafinch revision plan",
            body=body,
            category="study-groups",
            author_id=student.id,
        )
    )
    db.commit()
    hit = search(client_for(), "zebrafinch")["threads"][0]
    assert hit["meta"] == "Study groups · 0 replies"
    assert hit["snippet"] == snippet(to_plain_text(body, image_alt=True), ["zebrafinch"])
    assert "timetable" in hit["snippet"]  # a picture leaves its description
    assert "##" not in hit["snippet"]
    assert "](" not in hit["snippet"]


def test_text_helpers() -> None:
    assert words("ST2133: what's the MGF?!") == ["st2133", "what", "s", "the", "mgf"]
    text = "word " * 50 + "needle " + "word " * 50
    cut = snippet(text, ["needle"], radius=20)
    assert cut is not None
    assert cut.startswith("…")
    assert cut.endswith("…")
    assert "needle" in cut
    assert snippet("short text", ["absent"]) == "short text"
    assert snippet(None, ["x"]) is None


def test_search_leaves_out_what_is_switched_off(
    client_for: Callable[..., TestClient],
    make_user: Callable[..., User],
    set_feature: Callable[..., None],
    db: Session,
) -> None:
    from tests.core.helpers import new_thread

    db.add(CalendarEvent(id="2026-11-01-st2133-exam", date=dt.date(2026, 11, 1), title="ST2133 exam", type="exam"))
    db.commit()
    student, boss = make_user(name="Sara Student"), make_user(name="Head Admin", roles=("student", "admin"))
    new_thread(client_for(student), "Past papers please", title="ST2133 revision plan")

    def found(person: User | None) -> tuple[int, int]:
        r = client_for(person).get(f"{API}/search", params={"q": "ST2133"}).json()
        return len(r["threads"]), len(r["events"])

    assert found(student) == (1, 1)
    set_feature("calendar", "off")
    set_feature("forum", "roles", ["rep"])
    assert found(student) == (0, 0)
    assert found(None) == (0, 0)
    assert found(boss) == (1, 1)  # admins see every feature


def test_a_students_own_year_and_whole_words_lead(
    db: Session, modules: dict[str, Module], student: User, client_for: Clients
) -> None:
    """UX-73: a Year 2 student's "exam" leads with Year 2, and a whole word ranks above a prefix ("Exam" before
    "Example"). A guest gets whole words first too, and otherwise the order everyone gets."""
    from tests.lessons import chapters

    today, day = bahrain_today(), dt.timedelta(days=1)
    db.add_all(
        [
            *chapters("economics", [{"title": "Examples of utility", "videos": [{"video_id": "a" * 11}]}]),
            *chapters(ST2133, [{"title": "Example sheet answers", "videos": [{"video_id": "b" * 11}]}]),
            *chapters(ST2133, [{"title": "Exam technique", "videos": [{"video_id": "c" * 11}]}]),
            _link("ec1002-exam-guide", "Exam guide", "notes", "economics", 1),
            _link("st2133-example-sheet", "Example sheet", "notes"),
            _link("st2133-exam-guide", "Exam guide", "notes"),
            CalendarEvent(id="ec1002-exam", date=today + day, title="EC1002 exam", type="exam", year=1),
            CalendarEvent(id="st2133-exam", date=today + 10 * day, title="ST2133 exam", type="exam", year=2),
        ]
    )
    db.commit()

    mine = search(client_for(student), "exam")
    assert titles(mine["lessons"])[:2] == ["Exam technique", "Example sheet answers"]
    found = titles(mine["lessons"])
    assert found.index("Example sheet answers") < found.index("Examples of utility")
    assert [h["url"].split("/")[-1] for h in mine["library"][:2]] == ["st2133-exam-guide", "st2133-example-sheet"]
    assert titles(mine["events"])[0] == "ST2133 exam"

    # Papers they chose (another year's module) come before the rest of their year.
    student.papers = ["economics"]
    db.commit()
    chosen = search(client_for(student), "exam")
    assert titles(chosen["lessons"])[0] == "Examples of utility"
    assert chosen["library"][0]["url"].endswith("/ec1002-exam-guide")

    guest = search(client_for(), "exam")
    seen = titles(guest["lessons"])  # whole words first, then the catalogue's order (Year 1 first)
    assert seen[0] == "Exam technique"
    assert seen.index("Examples of utility") < seen.index("Example sheet answers")
    assert titles(guest["events"])[0] == "EC1002 exam"  # soonest first


def test_a_misspelt_query_is_corrected_when_it_finds_nothing(
    db: Session, modules: dict[str, Module], client_for: Clients
) -> None:
    """ST-54: "hypothisis" finds the hypothesis notes, and says it searched for "hypothesis"."""
    db.add_all([_link("st2133-hypothesis-testing", "Hypothesis testing notes", "notes")])
    db.commit()
    guest = client_for()

    fixed = search(guest, "Hypothisis testng")
    assert fixed["query"] == "Hypothisis testng"
    assert fixed["corrected"] == "hypothesis testing"
    assert titles(fixed["library"]) == ["Hypothesis testing notes"]

    exact = search(guest, "hypothesis")
    assert exact["corrected"] is None
    assert titles(exact["library"]) == ["Hypothesis testing notes"]

    # Nothing close: the empty results stand, uncorrected; codes and short words are never "corrected".
    for q in ("zqxwvk", "ST9999", "hyp"):
        nothing = search(guest, q)
        assert nothing["corrected"] is None, q


ST2134 = "advanced-stats-inferential"
POINT_ESTIMATION = "dzzxifwd"  # ST2134's chapter, with the seed's words for search ('mle', 'cramer rao', …)


def test_chapter_words_find_the_chapter_and_its_past_questions(
    db: Session, modules: dict[str, Module], student: User, client_for: Clients, set_feature: Callable[..., None]
) -> None:
    """IDEA-50: "MLE" finds ST2134's Point Estimation (a Year 2 student's own module first), says why, and how many
    past questions are tagged with it; a word in two parts ("cramer rao") does too, and a chapter's title still
    finds it."""
    from app.models import PaperQuestion

    paper = _link("st2134-may-2024", "ST2134 May 2024", "past-paper", ST2134)
    paper.exam_year = 2024
    db.add(paper)
    db.flush()
    db.add_all([PaperQuestion(item_id=paper.id, chapter_id=POINT_ESTIMATION, question=n) for n in (1, 3)])
    db.commit()

    # past questions by topic switched off: no count
    off = search(client_for(student), "MLE", types=["lesson"])["lessons"]
    assert (off[0]["id"], off[0]["meta"]) == (POINT_ESTIMATION, "ST2134 · Chapter")
    set_feature("library.questions", "everyone")
    hits = search(client_for(student), "MLE", types=["lesson"])["lessons"]
    assert hits[0]["id"] == POINT_ESTIMATION
    assert (hits[0]["title"], hits[0]["meta"]) == ("Point Estimation", "ST2134 · Chapter · 2 past questions")
    assert hits[0]["snippet"] == "Also: mle"
    assert hits[0]["url"].startswith(f"/modules/{ST2134}/lessons/")
    assert "hhfxb62g" in [h["id"] for h in hits]  # ST1215's Point Estimation has the word too

    guest = search(client_for(), "cramer rao", types=["lesson"])["lessons"]
    assert guest[0]["id"] == POINT_ESTIMATION
    assert guest[0]["snippet"] == "Also: cramer rao"
    titled = search(client_for(), "point estimation", types=["lesson"])["lessons"]
    assert POINT_ESTIMATION in [h["id"] for h in titled]
    assert next(h for h in titled if h["id"] == POINT_ESTIMATION)["snippet"] is None


def test_a_question_about_a_date_finds_the_dates(
    db: Session, modules: dict[str, Module], student: User, client_for: Clients
) -> None:
    """ST-73: "when is my exam" finds the student's exam, and "ST2134 exam" that module's, though neither title says
    "when", "my" or "exam"; filler alone finds no dates."""
    today, day = bahrain_today(), dt.timedelta(days=1)
    db.add_all(
        [
            CalendarEvent(
                id="st2134-final",
                date=today + 5 * day,
                title="Statistical Inference",
                type="exam",
                year=2,
                module_id=ST2134,
                unit_code="ST2134",
            ),
            CalendarEvent(id="ec1002-final", date=today + 2 * day, title="Economics", type="exam", year=1),
            CalendarEvent(id="st2134-deadline", date=today + day, title="ST2134 coursework", type="deadline", year=2),
        ]
    )
    db.commit()
    mine = search(client_for(student), "when is my exam")["events"]
    assert titles(mine)[:2] == ["Statistical Inference", "Economics"]  # their year first
    coded = search(client_for(student), "ST2134 exam")["events"]
    assert titles(coded) == ["Statistical Inference"]
    due = search(client_for(), "when is the deadline")["events"]
    assert titles(due) == ["ST2134 coursework"]
    assert search(client_for(), "when is")["events"] == []


def test_resits_are_found_and_said_to_be_resits(
    db: Session, modules: dict[str, Module], make_user: Callable[..., User], client_for: Clients
) -> None:
    today, day = bahrain_today(), dt.timedelta(days=1)
    db.add_all(
        [
            CalendarEvent(
                id="mt1186-resit",
                date=today + 2 * day,
                title="Mathematical Methods",
                type="exam",
                year=1,
                unit_code="MT1186",
                resit=True,
            ),
            CalendarEvent(id="mt1186-mock", date=today + day, title="Maths mock", type="mock", year=1),
        ]
    )
    db.commit()
    hits = search(client_for(), "when is the resit")["events"]
    assert [(h["title"], h["meta"]) for h in hits] == [("Mathematical Methods", "Resit · Year 1 module")]
    # a Year 1 student's own dates come first: the mock, not their year's modules' resit
    year1 = search(client_for(make_user(year=1)), "when is my exam")["events"]
    assert titles(year1) == ["Maths mock", "Mathematical Methods"]
    year2 = search(client_for(make_user(year=2)), "when is my exam")["events"]
    assert titles(year2) == ["Mathematical Methods", "Maths mock"]


# ── library files found by the words inside them (COM-334) ───────────────────────────────────

MT3095 = "further-maths-economists"
FILLER = "the examiners expected candidates to show their working clearly and to state each step " * 20


def _with_text(db: Session, slug: str, title: str, kind: str, module_id: str, body: str, age_days: int) -> None:
    """A published file whose title doesn't say the query, with its text read: found only inside."""
    item = _link(slug, title, kind, module_id, 3 if module_id == MT3095 else 2)
    item.published_at = utcnow() - dt.timedelta(days=age_days)
    db.add(item)
    db.flush()
    db.add(LibraryText(item_id=item.id, status=TextStatus.done, body=body))


def _modules_of(hits: list[dict[str, Any]]) -> list[str]:
    return [h["url"].split("/")[-1].split("?")[0].split("-")[0] for h in hits]


def test_files_found_inside_rank_by_how_well_their_text_matches(
    db: Session, modules: dict[str, Module], client_for: Clients
) -> None:
    """Nine newer MT3095 reports say "jacobian" once in passing; the older ST2133 guide works through it. The guide
    comes first: the text's match decides, not the date. A title match still comes before both."""
    for n in range(9):
        _with_text(
            db,
            f"mt3095-report-{n}",
            f"Report {2010 + n}",
            "examiners-report",
            MT3095,
            f"{FILLER} the jacobian {FILLER}",
            age_days=n,
        )
    _with_text(
        db,
        "st2133-guide",
        "Subject guide",
        "notes",
        ST2133,
        "Transformations. The Jacobian of the transformation. Compute the jacobian determinant; the absolute "
        "value of the jacobian scales the joint density. Jacobian examples follow.",
        age_days=400,
    )
    db.commit()
    hits = search(client_for(), "jacobian", types="library", limit=10)["library"]
    assert hits[0]["url"] == "/library/st2133-guide"

    db.add(_link("st2134-jacobian-sheet", "Jacobian cheat sheet", "notes", "advanced-stats-inferential"))
    db.commit()
    hits = search(client_for(), "jacobian", types="library", limit=10)["library"]
    assert [h["url"] for h in hits[:2]] == ["/library/st2134-jacobian-sheet", "/library/st2133-guide"]


def test_one_module_does_not_fill_the_first_rows(
    db: Session, modules: dict[str, Module], make_user: Callable[..., User], client_for: Clients
) -> None:
    """Twelve MT3095 reports each work through the jacobian; one ST2133 paper mentions it once. The first three rows
    still show both modules, and a student who sits MT3095 still gets an MT3095 file first."""
    for n in range(12):
        _with_text(
            db,
            f"mt3095-report-{n}",
            f"Report {2010 + n}",
            "examiners-report",
            MT3095,
            "The jacobian matrix. Most candidates found the jacobian; the jacobian determinant was " * 3,
            age_days=n,
        )
    _with_text(
        db, "st2133-paper-2013", "Paper 2013", "past-paper", ST2133, f"{FILLER} the jacobian {FILLER}", age_days=900
    )
    db.commit()
    guest = search(client_for(), "jacobian", types="library", limit=10)["library"]
    assert "st2133" in _modules_of(guest[:3])
    assert len(set(_modules_of(guest[:3]))) == 2

    sitter = make_user(year=3)
    sitter.papers = [MT3095]
    db.commit()
    mine = search(client_for(sitter), "jacobian", types="library", limit=10)["library"]
    assert _modules_of(mine)[0] == "mt3095"
    assert len(set(_modules_of(mine[:3]))) == 2


def test_the_palette_can_ask_for_more_than_ten_files(
    db: Session, modules: dict[str, Module], client_for: Clients
) -> None:
    for n in range(30):
        _with_text(db, f"mt3095-report-{n}", f"Report {2000 + n}", "examiners-report", MT3095, "the jacobian", n)
    db.commit()
    hits = search(client_for(), "jacobian", types="library", limit=50)["library"]
    assert len(hits) == 30
    assert len({h["id"] for h in hits}) == 30


def test_a_module_with_more_matches_than_the_pool_still_leaves_room_for_another(
    db: Session, modules: dict[str, Module], client_for: Clients
) -> None:
    """COM-335: 151 MT3095 reports that work through the jacobian outrank one ST2133 paper that mentions it once. The
    paper is still in the first 3 rows, and the 10-file and 50-file lists start alike."""
    strong = "The jacobian matrix. Most candidates found the jacobian; the jacobian determinant was " * 3
    for n in range(151):
        _with_text(db, f"mt3095-report-{n}", f"Report {n}", "examiners-report", MT3095, strong, age_days=n)
    _with_text(db, "st2133-paper-2013", "Paper 2013", "past-paper", ST2133, f"{FILLER} the jacobian {FILLER}", 900)
    db.commit()
    ten = search(client_for(), "jacobian", types="library", limit=10)["library"]
    fifty = search(client_for(), "jacobian", types="library", limit=50)["library"]
    assert "st2133" in _modules_of(ten[:3])
    assert [h["id"] for h in fifty[:10]] == [h["id"] for h in ten]
    assert len(fifty) == 50


def test_a_module_whose_best_files_came_early_can_still_break_a_later_run(
    db: Session, modules: dict[str, Module], client_for: Clients
) -> None:
    """COM-337: equal matches, newest first: 17 ST2133 files, 134 MT3095 files, then 17 older ST2133 files. The first
    17 ST2133 files are used up early, and the later ones still break up MT3095's run in a 50-file list."""
    body = "the jacobian"
    slugs = [("st2133-new", ST2133, 17), ("mt3095", MT3095, 134), ("st2133-old", ST2133, 17)]
    age = 0
    for prefix, module_id, count in slugs:
        for n in range(count):
            _with_text(db, f"{prefix}-{n}", f"File {age}", "notes", module_id, body, age_days=age)
            age += 1
    db.commit()
    fifty = search(client_for(), "jacobian", types="library", limit=50)["library"]
    ten = search(client_for(), "jacobian", types="library", limit=10)["library"]
    mods = _modules_of(fifty)
    assert all(len(set(mods[i : i + 3])) == 2 for i in range(len(mods) - 2))
    assert mods.count("st2133") == 25
    assert [h["id"] for h in fifty[:10]] == [h["id"] for h in ten]
