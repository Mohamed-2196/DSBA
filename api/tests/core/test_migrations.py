"""The migrations, checked on a throwaway database: what the baseline seeds and what the database refuses."""

from __future__ import annotations

import copy
import importlib.util
import json
import logging
import threading
import time
import uuid
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest
from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import Connection, Engine, create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import IntegrityError

from app.schemas.career import CareerDoc
from app.seed.loader import read
from tests.conftest import ADMIN_URL

API_ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def scratch() -> Iterator[tuple[Config, Engine]]:
    name = f"dsba_migrate_{uuid.uuid4().hex[:10]}"
    admin = create_engine(ADMIN_URL, isolation_level="AUTOCOMMIT")
    with admin.connect() as c:
        c.execute(text(f'CREATE DATABASE "{name}"'))
    url = make_url(ADMIN_URL).set(database=name).render_as_string(hide_password=False)
    cfg = Config(str(API_ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(API_ROOT / "migrations"))
    cfg.attributes["database_url"] = url
    cfg.attributes["configure_logger"] = False
    engine = create_engine(url)
    try:
        yield cfg, engine
    finally:
        engine.dispose()
        with admin.connect() as c:
            c.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
        admin.dispose()


def _before(cfg: Config, revision: str) -> str:
    """The revision that `revision` follows, so a test of one migration holds wherever the chain puts it."""
    down = ScriptDirectory.from_config(cfg).get_revision(revision).down_revision
    assert isinstance(down, str)
    return down


def test_the_baseline_seeds_what_the_api_needs(scratch: tuple[Config, Engine]) -> None:
    """The roles and their boxes, every switch, Mini Noora's limits, and the forum's categories and tags."""
    cfg, engine = scratch
    command.upgrade(cfg, "head")
    with engine.connect() as c:
        roles = c.execute(text("SELECT slug, name, badge, built_in, locked FROM roles ORDER BY position")).tuples()
        assert roles.all() == [
            ("admin", "Admin", "Admin", True, True),
            ("rep", "Rep", "Student rep", True, False),
            ("student", "Student", None, True, False),
            ("newsletter-manager", "Newsletter manager", "Newsletter", False, False),
            ("content-manager", "Content manager", "Content", False, False),
        ]
        boxes = c.execute(
            text(
                "SELECT r.slug, string_agg(b.box, ',' ORDER BY b.box) FROM roles r "
                "LEFT JOIN role_boxes b ON b.role_id = r.id GROUP BY r.slug"
            )
        ).tuples()
        assert dict(boxes.all()) == {
            "admin": None,
            "content-manager": "calendar.manage,career.edit,content.edit,guides.edit",
            "newsletter-manager": "newsletter.manage",
            "rep": (
                "calendar.manage,forum.moderate,guides.edit,library.manage,newsletter.manage,requests.manage,"
                "stats.view,summary.share"
            ),
            "student": "forum.post,library.upload,newsletter.react,reports.create",
        }
        switches = dict(c.execute(text("SELECT feature, mode FROM feature_switches")).tuples().all())
        features = (
            "forum",
            "library",
            "library.uploads",
            "newsletter",
            "calendar",
            "career",
            "grades",
            "push",
        )
        assert switches == dict.fromkeys(features, "everyone") | {
            "notes": "off",
            "board": "off",
            "board.plan": "off",
            "requests": "off",
            "forum.anonymous": "off",
            "forum.follow": "off",
            "newsletter.polls": "off",
            "career.seniors": "off",
            "noora": "off",
            "noora.ai": "off",
            "library.questions": "off",
            "summary": "off",
            "requests.autoclose": "off",
            "forum.help-below": "off",
            "modules.video-suggestions": "off",
            "library.daily-question": "off",
            "requests.done": "off",
            "daily": "off",
            "mcp": "off",
            "forum.auto-check": "off",
            "notes.lesson": "off",
            "career.cv": "off",
            "notes.auto-check": "off",
            "library.auto-check": "off",
        }
        limits = c.execute(text("SELECT id, daily_questions, monthly_budget_cents FROM noora_limits")).tuples()
        assert limits.all() == [(1, 30, 2500)]
        categories = c.execute(
            text("SELECT id, short, year, icon FROM forum_categories WHERE NOT retired ORDER BY position")
        ).tuples()
        assert categories.all() == [
            ("year-1", "Year 1", 1, None),
            ("year-2", "Year 2", 2, None),
            ("year-3", "Year 3", 3, None),
            ("study-groups", "Study group", None, "people"),
            ("general", "General", None, "chat"),
        ]
        tags = c.execute(text("SELECT id FROM forum_tags WHERE NOT retired ORDER BY position")).scalars()
        assert tags.all() == [
            "exam-prep",
            "past-papers",
            "coursework",
            "formula-sheet",
            "r",
            "python",
            "excel",
            "exams",
            "calculators",
            "module-choice",
            "campus",
            "lost-and-found",
        ]


def test_the_database_refuses_what_the_contract_does_not_list(scratch: tuple[Config, Engine]) -> None:
    """Kinds, types, reasons, cohorts and switch modes are checked by the database itself, and a report is open
    unless it says otherwise."""
    cfg, engine = scratch
    command.upgrade(cfg, "head")
    ids = {"thread": uuid.uuid4(), "user": uuid.uuid4()}
    with engine.begin() as c:
        c.execute(text("INSERT INTO users (id, email) VALUES (:user, 'reporter@example.com')"), ids)
        c.execute(
            text(
                "INSERT INTO forum_threads (id, slug, title, body, category, status) "
                "VALUES (:thread, 'a-thread', 'A thread', 'Text', 'general', 'visible')"
            ),
            ids,
        )
        c.execute(
            text(
                "INSERT INTO reports (id, reporter_id, target_type, target_id, reason) "
                "VALUES (gen_random_uuid(), :user, 'thread', :thread, 'spam')"
            ),
            ids,
        )
        assert c.execute(text("SELECT status FROM reports")).scalar_one() == "open"
    library = "INSERT INTO library_items (id, slug, source, kind, title, status, year) VALUES (gen_random_uuid(), "
    report = "INSERT INTO reports (id, reporter_id, target_type, target_id, reason, status) VALUES (gen_random_uuid(), "
    paper = (
        "INSERT INTO library_items (id, slug, source, kind, title, status, exam_year, exam_session, zone) "
        "VALUES (gen_random_uuid(), 'a-paper', 'file', 'past-paper', 'A paper', 'published', "
    )
    request = "INSERT INTO requests (id, kind, title, exam_year, zone) VALUES (gen_random_uuid(), 'paper', 'A paper', "
    refused = {
        "ck_library_items_kind": f"{library}'novel', 'file', 'novel', 'A novel', 'pending', NULL)",
        "ck_library_items_year_range": f"{library}'year-4', 'file', 'notes', 'Notes', 'pending', 4)",
        "ck_calendar_events_type": "INSERT INTO calendar_events (id, date, title, type) "
        "VALUES ('a-party', '2026-10-13', 'A party', 'party')",
        "ck_reports_target_type": f"{report}:user, 'post', :thread, 'spam', 'dismissed')",
        "ck_reports_reason": f"{report}:user, 'thread', :thread, 'boring', 'dismissed')",
        "ck_forum_threads_author_year_range": "INSERT INTO forum_threads "
        "(id, slug, title, body, category, status, author_year) "
        "VALUES (gen_random_uuid(), 'year-0', 'Year 0', 'Text', 'general', 'visible', 0)",
        "ck_forum_replies_author_year_range": "INSERT INTO forum_replies (id, thread_id, body, status, author_year) "
        "VALUES (gen_random_uuid(), :thread, 'Text', 'visible', 9)",
        "ck_feature_switches_mode": "UPDATE feature_switches SET mode = 'maybe' WHERE feature = 'forum'",
        # a sitting: an exam year from 1990 to 2100, the May or October session, zone A, B or RTC
        "ck_library_items_exam_year_range": f"{paper}1989, 'may', 'A')",
        "ck_library_items_exam_session": f"{paper}2024, 'june', 'A')",
        "ck_library_items_zone": f"{paper}2024, 'may', 'C')",
        "ck_requests_exam_year_range": f"{request}2101, 'B')",
        "ck_requests_zone": f"{request}2024, 'ZA')",
        "ck_users_zone": "UPDATE users SET zone = 'C' WHERE id = :user",
    }
    for constraint, statement in refused.items():
        with pytest.raises(IntegrityError, match=constraint), engine.begin() as c:
            c.execute(text(statement), ids)


def _switch(c: Connection, feature: str) -> tuple[str, uuid.UUID | None, list[str]] | None:
    """A switch's mode, who last set it, and the roles it is on for; None when there is no such switch."""
    row = c.execute(text("SELECT mode, updated_by FROM feature_switches WHERE feature = :f"), {"f": feature}).first()
    if row is None:
        return None
    roles = c.execute(
        text(
            "SELECT r.slug FROM feature_switch_roles s JOIN roles r ON r.id = s.role_id WHERE s.feature = :f "
            "ORDER BY r.slug"
        ),
        {"f": feature},
    ).scalars()
    return row.mode, row.updated_by, list(roles)


def test_the_suggested_videos_switch_keeps_its_mode_and_roles_under_its_name(scratch: tuple[Config, Engine]) -> None:
    """0034 names the switch like the others, modules.video-suggestions, and keeps what an admin set; going back
    gives it its earlier name with the same setting."""
    cfg, engine = scratch
    command.upgrade(cfg, "0033")
    admin = uuid.uuid4()
    with engine.begin() as c:
        c.execute(text("INSERT INTO users (id, email) VALUES (:id, 'admin@example.com')"), {"id": admin})
        c.execute(
            text("UPDATE feature_switches SET mode = 'roles', updated_by = :id WHERE feature = 'video_suggestions'"),
            {"id": admin},
        )
        c.execute(
            text(
                "INSERT INTO feature_switch_roles (feature, role_id) "
                "SELECT 'video_suggestions', id FROM roles WHERE slug IN ('content-manager', 'rep')"
            )
        )
    set_by_admin = ("roles", admin, ["content-manager", "rep"])
    command.upgrade(cfg, "0034")
    with engine.connect() as c:
        assert _switch(c, "modules.video-suggestions") == set_by_admin
        assert _switch(c, "video_suggestions") is None
    command.downgrade(cfg, "0033")
    with engine.connect() as c:
        assert _switch(c, "video_suggestions") == set_by_admin
        assert _switch(c, "modules.video-suggestions") is None


def test_mini_noora_and_the_daily_puzzles_are_switched_off_whatever_they_were(scratch: tuple[Config, Engine]) -> None:
    """0058 switches them off, roles dropped, on an install where they were on; the switches next to them stay as
    they were; going back gives Mini Noora her first setting and leaves the other two off."""
    cfg, engine = scratch
    command.upgrade(cfg, _before(cfg, "0058"))
    admin = uuid.uuid4()
    with engine.begin() as c:
        c.execute(text("INSERT INTO users (id, email) VALUES (:id, 'admin@example.com')"), {"id": admin})
        c.execute(
            text(
                "UPDATE feature_switches SET mode = 'everyone', updated_by = :id WHERE feature IN ('noora.ai', 'daily')"
            ),
            {"id": admin},
        )
        c.execute(
            text("UPDATE feature_switches SET mode = 'roles', updated_by = :id WHERE feature = 'noora'"), {"id": admin}
        )
        c.execute(
            text("INSERT INTO feature_switch_roles (feature, role_id) SELECT 'noora', id FROM roles WHERE slug = 'rep'")
        )
        c.execute(text("UPDATE feature_switches SET mode = 'everyone' WHERE feature = 'library.daily-question'"))
    command.upgrade(cfg, "0058")
    with engine.connect() as c:
        for feature in ("noora", "noora.ai", "daily"):
            assert _switch(c, feature) == ("off", None, [])
        kept = _switch(c, "library.daily-question")
        assert kept is not None
        assert kept[0] == "everyone"
    command.downgrade(cfg, _before(cfg, "0058"))
    with engine.connect() as c:
        assert _switch(c, "noora") == ("everyone", None, [])
        assert _switch(c, "noora.ai") == ("off", None, [])
        assert _switch(c, "daily") == ("off", None, [])


def test_time_stamps_are_switched_off_whatever_they_were(scratch: tuple[Config, Engine]) -> None:
    """0059 switches time stamps off, roles dropped, on an install where an admin had switched them on (no migration
    stores this switch); the switch next to them stays as it was; going back leaves them off."""
    cfg, engine = scratch
    command.upgrade(cfg, _before(cfg, "0059"))
    admin = uuid.uuid4()
    with engine.begin() as c:
        c.execute(text("INSERT INTO users (id, email) VALUES (:id, 'admin@example.com')"), {"id": admin})
        c.execute(
            text(
                "INSERT INTO feature_switches (feature, mode, updated_by, updated_at) "
                "VALUES ('modules.time-stamps', 'roles', :id, now())"
            ),
            {"id": admin},
        )
        c.execute(
            text(
                "INSERT INTO feature_switch_roles (feature, role_id) "
                "SELECT 'modules.time-stamps', id FROM roles WHERE slug = 'rep'"
            )
        )
        c.execute(text("UPDATE feature_switches SET mode = 'everyone' WHERE feature = 'modules.video-suggestions'"))
    command.upgrade(cfg, "0059")
    with engine.connect() as c:
        assert _switch(c, "modules.time-stamps") == ("off", None, [])
        kept = _switch(c, "modules.video-suggestions")
        assert kept is not None
        assert kept[0] == "everyone"
    command.downgrade(cfg, _before(cfg, "0059"))
    with engine.connect() as c:
        assert _switch(c, "modules.time-stamps") == ("off", None, [])


def test_notes_on_lessons_are_stored_off_whatever_they_were(scratch: tuple[Config, Engine]) -> None:
    """0071 stores the lesson page's notes switch off, roles dropped, also where it was already on for some roles; the
    notes' own switch and every note stay as they were. Going back removes the switch."""
    cfg, engine = scratch
    command.upgrade(cfg, _before(cfg, "0071"))
    with engine.begin() as c:
        c.execute(text("UPDATE feature_switches SET mode = 'everyone' WHERE feature = 'notes'"))
        c.execute(
            text(
                "INSERT INTO feature_switches (feature, mode, updated_by, updated_at) "
                "VALUES ('notes.lesson', 'roles', NULL, now())"
            )
        )
        c.execute(
            text(
                "INSERT INTO feature_switch_roles (feature, role_id) "
                "SELECT 'notes.lesson', id FROM roles WHERE slug = 'rep'"
            )
        )
    command.upgrade(cfg, "0071")
    with engine.connect() as c:
        assert _switch(c, "notes.lesson") == ("off", None, [])
        kept = _switch(c, "notes")
        assert kept is not None
        assert kept[0] == "everyone"
    command.downgrade(cfg, _before(cfg, "0071"))
    with engine.connect() as c:
        assert _switch(c, "notes.lesson") is None


def test_rate_my_cv_is_stored_off_whatever_it_was(scratch: tuple[Config, Engine]) -> None:
    """0075 stores Rate my CV's switch off, roles dropped, also where an install already had it on for some roles; the
    Career Navigator's own switch stays as it was. Going back removes the switch and the CVs' table."""
    cfg, engine = scratch
    command.upgrade(cfg, _before(cfg, "0075"))
    with engine.begin() as c:
        c.execute(
            text(
                "INSERT INTO feature_switches (feature, mode, updated_by, updated_at) "
                "VALUES ('career.cv', 'roles', NULL, now())"
            )
        )
        c.execute(
            text(
                "INSERT INTO feature_switch_roles (feature, role_id) "
                "SELECT 'career.cv', id FROM roles WHERE slug = 'rep'"
            )
        )
    command.upgrade(cfg, "0075")
    with engine.connect() as c:
        assert _switch(c, "career.cv") == ("off", None, [])
        kept = _switch(c, "career")
        assert kept is not None
        assert kept[0] == "everyone"
    command.downgrade(cfg, _before(cfg, "0075"))
    with engine.connect() as c:
        assert _switch(c, "career.cv") is None
        assert c.scalar(text("SELECT to_regclass('cv_reviews')")) is None


def test_plan_my_revision_is_stored_off_and_its_plans_and_unfinished_cards_go(scratch: tuple[Config, Engine]) -> None:
    """0060 stores the revision plans' switch off, roles dropped, also where a development install had switched every
    feature on, and removes every plan with its cards not done yet (cards done stay, without their plan; other cards
    stay as they were). The boards' own switch stays as it was. Going back removes the switch; the plans stay gone."""
    cfg, engine = scratch
    command.upgrade(cfg, _before(cfg, "0060"))
    ids = {
        "owner": uuid.uuid4(),
        "board": uuid.uuid4(),
        "todo": uuid.uuid4(),
        "done": uuid.uuid4(),
        "plan": uuid.uuid4(),
    }
    with engine.begin() as c:
        c.execute(text("UPDATE feature_switches SET mode = 'everyone' WHERE feature = 'board'"))
        c.execute(
            text(
                "INSERT INTO feature_switches (feature, mode, updated_by, updated_at) "
                "VALUES ('board.plan', 'roles', NULL, now())"
            )
        )
        c.execute(
            text(
                "INSERT INTO feature_switch_roles (feature, role_id) "
                "SELECT 'board.plan', id FROM roles WHERE slug = 'rep'"
            )
        )
        c.execute(text("INSERT INTO users (id, email) VALUES (:owner, 'planner@example.com')"), ids)
        c.execute(
            text(
                "INSERT INTO modules (id, name, short_name, year, description, position) "
                "VALUES ('plan-mod', 'Planned', 'P', 1, '', 1)"
            )
        )
        c.execute(
            text(
                "INSERT INTO boards (id, user_id, name, color, template, position) "
                "VALUES (:board, :owner, 'Exams', 'teal', 'study', 1)"
            ),
            ids,
        )
        c.execute(
            text(
                "INSERT INTO board_columns (id, board_id, name, done, position) VALUES "
                "(:todo, :board, 'To do', false, 1), (:done, :board, 'Done', true, 2)"
            ),
            ids,
        )
        c.execute(
            text(
                "INSERT INTO board_plans (id, user_id, module_id, exam_date, paper_every, board_id) "
                "VALUES (:plan, :owner, 'plan-mod', '2027-01-10', 3, :board)"
            ),
            ids,
        )
        for title, column, plan, done in (
            ("Planned, to do", "todo", True, False),
            ("Planned, done", "done", True, True),
            ("Own card", "todo", False, False),
        ):
            c.execute(
                text(
                    "INSERT INTO board_cards (id, user_id, board_id, column_id, position, title, priority, plan_id, "
                    "done_at) VALUES (gen_random_uuid(), :owner, :board, :column, 1, :title, 'none', :plan, "
                    "CASE WHEN :done THEN now() END)"
                ),
                {**ids, "column": ids[column], "title": title, "plan": ids["plan"] if plan else None, "done": done},
            )
    command.upgrade(cfg, "0060")
    with engine.connect() as c:
        assert _switch(c, "board.plan") == ("off", None, [])
        kept = _switch(c, "board")
        assert kept is not None
        assert kept[0] == "everyone"
        assert c.scalar(text("SELECT count(*) FROM board_plans")) == 0
        cards = c.execute(text("SELECT title, plan_id FROM board_cards ORDER BY title")).tuples().all()
        assert cards == [("Own card", None), ("Planned, done", None)]
    command.downgrade(cfg, _before(cfg, "0060"))
    with engine.connect() as c:
        assert _switch(c, "board.plan") is None


def test_boards_made_from_the_revision_template_become_study_boards_and_keep_their_columns(
    scratch: tuple[Config, Engine],
) -> None:
    """0039 offers five templates: a board made from "revision" keeps its columns and is marked as made from
    Study, and "revision" is refused from then on; going back allows it again."""
    cfg, engine = scratch
    before = _before(cfg, "0039")
    command.upgrade(cfg, before)
    ids = {"owner": uuid.uuid4(), "board": uuid.uuid4()}
    with engine.begin() as c:
        c.execute(text("INSERT INTO users (id, email) VALUES (:owner, 'board.owner@example.com')"), ids)
        c.execute(
            text(
                "INSERT INTO boards (id, user_id, name, color, template, position) "
                "VALUES (:board, :owner, 'Exams', 'teal', 'revision', 1)"
            ),
            ids,
        )
        c.execute(
            text(
                "INSERT INTO board_columns (id, board_id, name, done, position) "
                "VALUES (gen_random_uuid(), :board, 'To revise', false, 1)"
            ),
            ids,
        )
    command.upgrade(cfg, "0039")
    with engine.connect() as c:
        assert c.scalar(text("SELECT template FROM boards WHERE id = :board"), ids) == "study"
        assert c.scalar(text("SELECT name FROM board_columns WHERE board_id = :board"), ids) == "To revise"
    with pytest.raises(IntegrityError, match="ck_boards_template"), engine.begin() as c:
        c.execute(text("UPDATE boards SET template = 'revision' WHERE id = :board"), ids)
    command.downgrade(cfg, before)
    with engine.begin() as c:
        c.execute(text("UPDATE boards SET template = 'revision' WHERE id = :board"), ids)


def test_a_saved_career_document_gets_the_november_recheck_and_keeps_an_editors_own_changes(
    scratch: tuple[Config, Engine],
) -> None:
    """0062 removes Bahrain EDB, adds the four new employers once, fixes the changed entries and the CFA card, and
    lists further study, on a document saved before it; an editor's change to an entry it doesn't touch stays, and the
    version goes up. The result is a valid document."""
    cfg, engine = scratch
    command.upgrade(cfg, _before(cfg, "0062"))
    old = _seed_before_0072()
    old["featured"].update(badge="BIBF is taking participants", open=True)
    old["checkedOn"] = "2 October 2026"
    old["employers"] = [e for e in old["employers"] if e["id"] not in {"gulf-air", "iga", "sgb", "bcfc"}]
    old["employers"].insert(
        14,
        {
            "id": "bahrain-edb",
            "name": "Bahrain EDB",
            "mono": "EDB",
            "sector": "Public body",
            "offers": [{"type": "graduate", "name": "Graduate Trainee Programme"}],
            "tracks": ["business"],
            "why": "A one-year programme of practical work at the Economic Development Board.",
            "url": "https://www.bahrainedb.com/about-us/career-opportunities/graduate-trainee-programme",
            "cta": "programme",
        },
    )
    old["employers"][0]["why"] = "An editor's own words."
    del old["furtherStudy"]["options"]
    with engine.begin() as c:
        c.execute(
            text("INSERT INTO content_docs (key, data, version) VALUES ('career', CAST(:data AS jsonb), 3)"),
            {"data": json.dumps(old)},
        )
    command.upgrade(cfg, "0062")
    with engine.connect() as c:
        data, version = c.execute(text("SELECT data, version FROM content_docs WHERE key = 'career'")).one()
    doc = CareerDoc.model_validate(data)
    ids = [e.id for e in doc.employers]
    assert "bahrain-edb" not in ids
    assert ids[-4:] == ["gulf-air", "iga", "sgb", "bcfc"]
    assert len(ids) == len(set(ids))
    assert doc.checked_on == "8 November 2026"
    assert doc.employers[0].why == "An editor's own words."
    by_id = {e.id: e for e in doc.employers}
    assert str(by_id["sico"].url) == "https://sicobank.com/internship"
    assert "BIBF" not in by_id["cbb"].why
    assert doc.featured is not None
    assert "taking participants" not in doc.featured.badge
    google = next(x for x in doc.certs if x.id == "google-da")
    assert str(google.url).startswith("https://www.coursera.org/")
    assert doc.further_study is not None
    assert len(doc.further_study.options) == 6
    assert version == 4
    command.downgrade(cfg, _before(cfg, "0062"))
    with engine.connect() as c:
        assert c.scalar(text("SELECT data->>'checkedOn' FROM content_docs WHERE key = 'career'")) == "8 November 2026"


def _migration(file: str) -> Any:
    """A migration's module, loaded from its file (migration files aren't a package)."""
    path = Path(__file__).parents[2] / "migrations" / "versions" / file
    spec = importlib.util.spec_from_file_location(path.stem, path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _career_refresh() -> Callable[[dict[str, Any]], dict[str, Any]]:
    """0062's refresh()."""
    refresh: Callable[[dict[str, Any]], dict[str, Any]] = _migration("20261108_0062_career_refresh.py").refresh
    return refresh


def _notes_shortened(doc: dict[str, Any]) -> dict[str, Any]:
    """0078's shortened(): the notes under the lists in their one-line form."""
    out: dict[str, Any] = _migration("20261201_0078_career_notes.py").shortened(doc)
    return out


def _postgrad_filled() -> Callable[[dict[str, Any]], dict[str, Any] | None]:
    """0076's filled(): a document with its postgraduate options' kind, region and closing day."""
    fn: Callable[[dict[str, Any]], dict[str, Any] | None] = _migration("20261201_0076_postgrad_filters.py").filled
    return fn


CFA_OFF = "20261130_0072_career_cfa_off.py"
GUIDES = "20261201_0079_career_guides.py"
VACANCIES = "20261207_0080_bahrain_vacancies.py"
REFRESH = "20261208_0082_career_guides_refresh.py"
POSTGRAD = "20261220_0083_more_postgrad.py"


def _seed_before_0083() -> dict[str, Any]:
    """The seed as it was before the 20 December postgraduate options (0083 run backwards on it)."""
    doc: dict[str, Any] = _migration(POSTGRAD).extended(read("career"), back=True)
    return doc


def _seed_before_0082() -> dict[str, Any]:
    """The seed as it was before the 8 December guides (0082 run backwards on it)."""
    doc: dict[str, Any] = _migration(REFRESH).refreshed(_seed_before_0083(), back=True)
    return doc


def _seed_before_0080() -> dict[str, Any]:
    """The seed as it was before the 7 December openings (0080 run backwards on it)."""
    doc: dict[str, Any] = _migration(VACANCIES).updated(_seed_before_0082(), back=True)
    return doc


def _seed_before_0079() -> dict[str, Any]:
    """The seed as it was before the guides and the 1 December re-check (0079 run backwards on it)."""
    doc: dict[str, Any] = _migration(GUIDES).rechecked(_seed_before_0080(), back=True)
    return doc


def _seed_before_0072() -> dict[str, Any]:
    """The seed as it was before the Research Challenge came off: the featured card and the analyst's step to it."""
    doc: dict[str, Any] = _seed_before_0079()
    m = _migration(CFA_OFF)
    doc["featured"] = copy.deepcopy(m.FEATURED)
    analyst = next(r for r in doc["roles"] if r["id"] == "financial-analyst")
    analyst["close"] = {**analyst.get("close", {}), "presenting": copy.deepcopy(m.STEP)}
    return doc


def _seed_before_0062() -> dict[str, Any]:
    """The seed as it was before the re-check: EDB in, the four new employers out, the old notes and further study."""
    doc = _seed_before_0072()
    doc["featured"].update(badge="BIBF is taking participants", open=True)
    doc["employers"] = [e for e in doc["employers"] if e["id"] not in {"gulf-air", "iga", "sgb", "bcfc"}]
    doc["employers"].append(
        {
            "id": "bahrain-edb",
            "name": "Bahrain EDB",
            "mono": "EDB",
            "sector": "Public body",
            "offers": [{"type": "graduate", "name": "Graduate Trainee Programme"}],
            "tracks": ["business"],
            "why": "A one-year programme of practical work at the Economic Development Board.",
            "url": "https://www.bahrainedb.com/about-us/career-opportunities/graduate-trainee-programme",
            "cta": "programme",
        }
    )
    doc["employersNote"] = (
        "Every button opens the employer’s own careers or programme page in a new tab. Programmes open and close during the year and each sets its own entry rules, so check the page for current dates. The track tags are our guide to the kind of work, not a list of vacancies. Logos belong to their owners and are shown only to identify each organisation; DSBA Hub is not affiliated with or endorsed by any of them."  # noqa: E501, RUF001
    )
    doc["certNote"] = "Fees, exam dates and entry rules change, so check each official page before you plan around one."
    doc["furtherStudy"] = {
        "title": "Thinking about an MSc instead?",
        "body": "Most courses publish a minimum degree class and may ask about your maths and statistics modules. Check the entry rules early, and keep an eye on your projected class.",  # noqa: E501
        "action": {"to": "/grades", "label": "Open the grade calculator"},
    }
    return doc


def test_the_november_recheck_keeps_an_edited_document_valid_and_an_editors_own_words() -> None:
    """0062 on documents an editor changed: a new employer gets only the tracks the document has, EDB stays while the
    featured card shows its logo, an edited note or further-study text stays, and further study switched off stays
    off. Each result is a valid document, and running it twice changes nothing."""
    refresh = _career_refresh()
    seed = _seed_before_0079()

    no_quant = _seed_before_0062()
    no_quant["tracks"] = [t for t in no_quant["tracks"] if t["id"] != "quant"]
    for e in no_quant["employers"]:
        e["tracks"] = [t for t in e["tracks"] if t != "quant"]
    out = refresh(no_quant)
    CareerDoc.model_validate(out)
    assert {e["id"]: e["tracks"] for e in out["employers"]}["sgb"] == ["tech"]

    edb_logo = _seed_before_0062()
    edb_logo["featured"]["logo"] = {"kind": "employer", "id": "bahrain-edb"}
    out = refresh(edb_logo)
    CareerDoc.model_validate(out)
    assert "bahrain-edb" in {e["id"] for e in out["employers"]}

    edited = _seed_before_0062()
    edited["certNote"] = "An editor's own note."
    edited["furtherStudy"]["body"] = "An editor's own text."
    out = refresh(edited)
    CareerDoc.model_validate(out)
    assert out["certNote"] == "An editor's own note."
    assert _notes_shortened(out)["employersNote"] == seed["employersNote"]  # 0078 shortens it
    assert out["furtherStudy"]["body"] == "An editor's own text."
    after_0076 = _postgrad_filled()(out) or out
    assert after_0076["furtherStudy"]["options"] == seed["furtherStudy"]["options"]

    off = _seed_before_0062()
    off["furtherStudy"] = None
    assert refresh(off)["furtherStudy"] is None

    plain = refresh(_seed_before_0062())
    assert (_postgrad_filled()(plain) or plain)["furtherStudy"] == seed["furtherStudy"]
    assert _notes_shortened(plain)["certNote"] == seed["certNote"]
    assert refresh(plain) == plain


def test_a_saved_career_document_loses_the_research_challenge(scratch: tuple[Config, Engine]) -> None:
    """0072 takes the featured CFA Research Challenge and the financial analyst's step to it off a saved document that
    still has the seed's words; the rest stays, the version goes up. Going back leaves the document as it is."""
    cfg, engine = scratch
    command.upgrade(cfg, _before(cfg, "0072"))
    saved = _seed_before_0072()
    analyst = next(r for r in saved["roles"] if r["id"] == "financial-analyst")
    analyst["close"]["sql"] = {"kind": "forum", "to": "/forum", "text": "An editor's own step."}
    with engine.begin() as c:
        c.execute(
            text("INSERT INTO content_docs (key, data, version) VALUES ('career', CAST(:data AS jsonb), 3)"),
            {"data": json.dumps(saved)},
        )
    command.upgrade(cfg, "0072")
    with engine.connect() as c:
        data, version = c.execute(text("SELECT data, version FROM content_docs WHERE key = 'career'")).one()
    doc = CareerDoc.model_validate(data)
    assert doc.featured is None
    assert "Research Challenge" not in json.dumps(data)
    roles = {r.id: r for r in doc.roles}
    assert set(roles["financial-analyst"].close) == {"sql"}
    assert version == 4
    command.downgrade(cfg, _before(cfg, "0072"))
    with engine.connect() as c:
        assert c.scalar(text("SELECT data->'featured' FROM content_docs WHERE key = 'career'")) is None


def test_the_research_challenge_stays_where_an_editor_changed_it(caplog: pytest.LogCaptureFixture) -> None:
    """0072 leaves a featured card or a Presenting step an editor changed, and says so in the log; a document that
    no longer has them, or has been through it once, comes out the same with nothing logged."""
    retire = _migration(CFA_OFF).retire

    edited = _seed_before_0072()
    edited["featured"]["badge"] = "Entries open"
    analyst = next(r for r in edited["roles"] if r["id"] == "financial-analyst")
    analyst["close"]["presenting"]["text"] = "Present your project at the BIBF finance club."
    with caplog.at_level(logging.INFO):
        out = retire(copy.deepcopy(edited))
    assert out == edited
    assert len([r for r in caplog.records if r.levelno == logging.WARNING]) == 2

    caplog.clear()
    plain = retire(_seed_before_0072())
    assert CareerDoc.model_validate(plain) == CareerDoc.model_validate(_seed_before_0079())
    with caplog.at_level(logging.INFO):
        assert retire(copy.deepcopy(plain)) == plain
    assert not [r for r in caplog.records if r.levelno == logging.WARNING]

    # dev's real path: what 0062 wrote is what 0072 takes off, so the two migrations' constants agree; 0076, 0077 and
    # 0078 then bring the postgraduate options, the certificates and the notes up to the seed
    after_both = retire(_career_refresh()(_seed_before_0062()))
    after_both = _postgrad_filled()(after_both) or after_both
    after_both = _notes_shortened(_more_certificates()(after_both) or after_both)
    assert CareerDoc.model_validate(after_both) == CareerDoc.model_validate(_seed_before_0079())


def test_push_is_stored_on_for_everyone_unless_an_admin_already_set_it(scratch: tuple[Config, Engine]) -> None:
    """0067 stores the push switch on for everyone where it had none, and keeps a switch an admin already set. Going
    back removes the switch only where 0067 stored it."""
    cfg, engine = scratch
    command.upgrade(cfg, _before(cfg, "0067"))
    with engine.connect() as c:
        assert _switch(c, "push") is None
    command.upgrade(cfg, "0067")
    with engine.connect() as c:
        assert _switch(c, "push") == ("everyone", None, [])
    command.downgrade(cfg, _before(cfg, "0067"))
    with engine.begin() as c:
        assert _switch(c, "push") is None
        c.execute(
            text(
                "INSERT INTO feature_switches (feature, mode, updated_by, updated_at) "
                "VALUES ('push', 'off', NULL, now())"
            )
        )
    command.upgrade(cfg, "0067")
    with engine.connect() as c:
        assert _switch(c, "push") == ("off", None, [])


def test_postgrad_options_get_their_kind_region_and_closing_day_and_an_editors_own_are_kept() -> None:
    """0076 fills the six seeded options by their official page, keeps what an editor set, leaves an option an editor
    added alone, and changes nothing the second time."""
    filled = _postgrad_filled()
    seed = _seed_before_0079()
    bare = copy.deepcopy(seed)
    for o in bare["furtherStudy"]["options"]:
        for key in ("kind", "region", "closes"):
            o.pop(key)
    bare["furtherStudy"]["options"][0]["region"] = "England"  # an editor's own word
    bare["furtherStudy"]["options"].append(
        {"name": "Own course", "note": "Added in Manage.", "url": "https://x.example"}
    )
    out = filled(bare)
    assert out is not None
    CareerDoc.model_validate(out)
    options = out["furtherStudy"]["options"]
    assert (options[0]["kind"], options[0]["region"], options[0]["closes"]) == ("scholarship", "England", "2027-01-06")
    assert options[1:6] == seed["furtherStudy"]["options"][1:6]
    assert options[6] == bare["furtherStudy"]["options"][6]
    assert filled(out) is None
    assert filled({**seed, "furtherStudy": None}) is None


def _more_certificates() -> Callable[[dict[str, Any]], dict[str, Any] | None]:
    """0077's added(): a document with the certificates' fields and the 37 new certificates."""
    spec = importlib.util.spec_from_file_location(
        "more_certificates_0077",
        Path(__file__).parents[2] / "migrations" / "versions" / "20261201_0077_more_certificates.py",
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    fn: Callable[[dict[str, Any]], dict[str, Any] | None] = module.added
    return fn


def test_more_certificates_come_in_once_and_an_editors_own_stay() -> None:
    """0077 gives the eight seeded certificates their field (keeping one an editor set), adds the 37 new ones after
    an editor's own, skips one already there by id or by page, and changes nothing the second time."""
    added = _more_certificates()
    seed = _seed_before_0079()
    before = copy.deepcopy(seed)
    new_ids = [c["id"] for c in seed["certs"][8:]]
    before["certs"] = [{k: v for k, v in c.items() if k != "field"} for c in seed["certs"][:8]]
    before["certs"][0]["field"] = "An editor's own field"
    before["certs"].append(
        {**seed["certs"][8], "id": "own-ibm", "name": "Already added in Manage"}
    )  # same page as one of the new ones
    out = added(before)
    assert out is not None
    CareerDoc.model_validate(out)
    ids = [c["id"] for c in out["certs"]]
    assert out["certs"][0]["field"] == "An editor's own field"
    assert out["certs"][1]["field"] == seed["certs"][1]["field"]
    assert ids[:9] == [c["id"] for c in seed["certs"][:8]] + ["own-ibm"]
    assert ids[9:] == new_ids[1:]  # the first new one's page was there already
    assert added(out) is None
    assert added(seed) is None


def test_more_certificates_name_only_the_roles_the_document_has() -> None:
    """0077 on a document an editor took a role out of: the new certificates leave that role out, and the document
    stays valid (code review COM-440, I1)."""
    added = _more_certificates()
    seed = _seed_before_0079()
    before = copy.deepcopy(seed)
    before["certs"] = seed["certs"][:8]
    gone = "product-analyst"
    assert any(gone in c["roles"] for c in seed["certs"][8:])
    before["roles"] = [r for r in seed["roles"] if r["id"] != gone]
    before["certs"] = [{**c, "roles": [r for r in c["roles"] if r != gone]} for c in before["certs"]]
    CareerDoc.model_validate(before)
    out = added(before)
    assert out is not None
    CareerDoc.model_validate(out)
    assert all(gone not in c["roles"] for c in out["certs"])
    assert len(out["certs"]) == len(seed["certs"])


def test_the_career_notes_come_down_to_one_line_where_they_have_the_seeds_words(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """0078 gives each note under a list its short line where it still has the seed's old words, leaves a note an
    editor changed (and logs it), changes nothing the second time, and going back puts the old words back."""
    m = _migration("20261201_0078_career_notes.py")
    seed = _seed_before_0079()
    old = {**seed, **{k: before for k, (before, _) in m.NOTES.items()}}
    out = m.shortened(old)
    assert CareerDoc.model_validate(out) == CareerDoc.model_validate(seed)
    assert m.shortened(out) == out
    assert m.shortened(out, back=True) == old

    edited = {**old, "certNote": "An editor's own note."}
    with caplog.at_level(logging.INFO):
        out = m.shortened(edited)
    assert out["certNote"] == "An editor's own note."
    assert out["employersNote"] == seed["employersNote"]
    assert len([r for r in caplog.records if r.levelno == logging.WARNING]) == 1


def test_a_saved_career_document_gets_its_guides_and_the_december_recheck(scratch: tuple[Config, Engine]) -> None:
    """0079 on a document saved before it: each of the nine roles gets its guide from careers.json, as it is; the six
    employers, five certificates and the page's two lines change where they still have the seed's words; an editor's
    own words and a role the editor added stay. The version goes up, and the result is the seed plus the editor's
    changes. Going back takes it all off again."""
    cfg, engine = scratch
    command.upgrade(cfg, _before(cfg, "0079"))
    old = CareerDoc.model_validate(_seed_before_0079()).model_dump(mode="json", by_alias=True)  # as dev stores it
    assert all(r["guide"] is None for r in old["roles"])
    sgb = next(e for e in old["employers"] if e["id"] == "sgb")
    sgb["why"] = "An editor's own words."
    old["roles"].append({**old["roles"][0], "id": "own-role", "label": "Own role"})
    with engine.begin() as c:
        c.execute(
            text("INSERT INTO content_docs (key, data, version) VALUES ('career', CAST(:data AS jsonb), 5)"),
            {"data": json.dumps(old)},
        )
    command.upgrade(cfg, "0079")
    with engine.connect() as c:
        data, version = c.execute(text("SELECT data, version FROM content_docs WHERE key = 'career'")).one()
    assert version == 6
    doc = CareerDoc.model_validate(data)
    guides = _migration(GUIDES).guides()
    roles = {r["id"]: r for r in data["roles"]}
    for rid, guide in guides.items():
        assert roles[rid]["guide"] == guide, rid
    assert roles["own-role"]["guide"] is None
    expected = _seed_before_0080()
    next(e for e in expected["employers"] if e["id"] == "sgb")["why"] = "An editor's own words."
    expected["roles"].append({**old["roles"][-1]})
    assert doc == CareerDoc.model_validate(expected)

    command.downgrade(cfg, _before(cfg, "0079"))
    with engine.connect() as c:
        back = c.scalar(text("SELECT data FROM content_docs WHERE key = 'career'"))
    assert CareerDoc.model_validate(back) == CareerDoc.model_validate(old)


def test_the_december_recheck_keeps_an_editors_changes_and_runs_once(caplog: pytest.LogCaptureFixture) -> None:
    """0079 leaves an employer, a certificate, the intro and a guide an editor changed (logging each field it
    leaves), and changes nothing the second time."""
    m = _migration(GUIDES)
    old = _seed_before_0079()
    old["intro"] = "An editor's own intro."
    next(c for c in old["certs"] if c["id"] == "tableau")["name"] = "Tableau (editor)"
    analyst = next(r for r in old["roles"] if r["id"] == "data-analyst")
    analyst["guide"] = {**m.guides()["data-analyst"], "summary": "An editor's own summary."}
    with caplog.at_level(logging.INFO):
        out = m.rechecked(copy.deepcopy(old))
    CareerDoc.model_validate(out)
    assert out["intro"] == "An editor's own intro."
    tableau = next(c for c in out["certs"] if c["id"] == "tableau")
    assert (tableau["name"], tableau["short"]) == ("Tableau (editor)", "Tableau")  # all or nothing: it stays
    assert next(r for r in out["roles"] if r["id"] == "data-analyst")["guide"]["summary"] == "An editor's own summary."
    assert len([r for r in caplog.records if r.levelno == logging.WARNING]) == 2
    caplog.clear()
    with caplog.at_level(logging.INFO):
        assert m.rechecked(copy.deepcopy(out)) == out
    assert len([r for r in caplog.records if r.levelno == logging.WARNING]) == 2  # still the editor's, still said

    plain = m.rechecked(_seed_before_0079())
    assert CareerDoc.model_validate(plain) == CareerDoc.model_validate(_seed_before_0080())
    assert m.rechecked(copy.deepcopy(plain)) == plain
    # dev's real path, from before the November re-check through every career migration to the seed
    path = _migration(CFA_OFF).retire(_career_refresh()(_seed_before_0062()))
    path = _postgrad_filled()(path) or path
    path = m.rechecked(_notes_shortened(_more_certificates()(path) or path))
    path = _migration(REFRESH).refreshed(_migration(VACANCIES).updated(path))
    path = _migration(POSTGRAD).extended(path)
    assert CareerDoc.model_validate(path) == CareerDoc.model_validate(read("career"))


def test_a_saved_career_document_gets_the_december_openings(scratch: tuple[Config, Engine]) -> None:
    """0080 on a document saved before it: Bank ABC, EY and Citi get their new words, Arig and Grant Thornton come in
    after the others, an editor's own card stays, and the version goes up. Going back takes it all off again."""
    cfg, engine = scratch
    command.upgrade(cfg, _before(cfg, "0080"))
    old = CareerDoc.model_validate(_seed_before_0080()).model_dump(mode="json", by_alias=True)  # as dev stores it
    next(e for e in old["employers"] if e["id"] == "ey")["why"] = "An editor's own words."
    with engine.begin() as c:
        c.execute(
            text("INSERT INTO content_docs (key, data, version) VALUES ('career', CAST(:data AS jsonb), 7)"),
            {"data": json.dumps(old)},
        )
    command.upgrade(cfg, "0080")
    with engine.connect() as c:
        data, version = c.execute(text("SELECT data, version FROM content_docs WHERE key = 'career'")).one()
    assert version == 8
    expected = _seed_before_0082()
    ey = next(e for e in expected["employers"] if e["id"] == "ey")
    ey.update(next(e for e in old["employers"] if e["id"] == "ey"))  # all or nothing: the editor's card stays
    assert CareerDoc.model_validate(data) == CareerDoc.model_validate(expected)
    assert [e["id"] for e in data["employers"]][-2:] == ["arig", "grant-thornton"]

    # an admin saves in Manage, which writes every field ("hidden": false, "logo": null); going back still works
    saved = CareerDoc.model_validate(data).model_dump(mode="json", by_alias=True)
    assert next(e for e in saved["employers"] if e["id"] == "arig")["hidden"] is False
    with engine.begin() as c:
        c.execute(
            text("UPDATE content_docs SET data = CAST(:data AS jsonb) WHERE key = 'career'"),
            {"data": json.dumps(saved)},
        )

    command.downgrade(cfg, _before(cfg, "0080"))
    with engine.connect() as c:
        back = c.scalar(text("SELECT data FROM content_docs WHERE key = 'career'"))
    assert CareerDoc.model_validate(back) == CareerDoc.model_validate(old)


def test_the_december_openings_come_in_once(caplog: pytest.LogCaptureFixture) -> None:
    """0080 changes nothing the second time, adds a new employer only when neither its id nor its page is there, and
    logs a card an editor changed."""
    m = _migration(VACANCIES)
    seed = _seed_before_0082()
    assert m.updated(copy.deepcopy(seed)) == seed

    before = _seed_before_0080()
    own_gt = {**m.NEW[1], "id": "own-gt", "name": "Added in Manage"}  # same page as Grant Thornton's
    before["employers"].append(own_gt)
    abc = next(e for e in before["employers"] if e["id"] == "bank-abc")
    abc["cta"] = "programme"  # an editor's own choice
    with caplog.at_level(logging.INFO):
        out = m.updated(before)
    CareerDoc.model_validate(out)
    ids = [e["id"] for e in out["employers"]]
    assert ids.count("arig") == 1
    assert "grant-thornton" not in ids
    assert next(e for e in out["employers"] if e["id"] == "bank-abc") == abc
    assert len([r for r in caplog.records if r.levelno == logging.WARNING]) == 1
    assert m.updated(out, back=True)["employers"] == before["employers"]


def test_a_saved_career_document_gets_the_december_8_guides(scratch: tuple[Config, Engine]) -> None:
    """0082 on a document saved before it (as dev stores it): each of the nine roles whose guide is still 0079's gets
    the Researcher's 8 December guide, word for word; a guide an editor changed and a role the editor added stay. The
    version goes up, the result is the seed plus the editor's changes, and running it again changes nothing. Going
    back puts 0079's guides back."""
    cfg, engine = scratch
    m = _migration(REFRESH)
    command.upgrade(cfg, _before(cfg, "0082"))
    old = CareerDoc.model_validate(_seed_before_0082()).model_dump(mode="json", by_alias=True)
    assert {r["id"]: r["guide"] for r in old["roles"]} == m.old_guides()
    own = next(r for r in old["roles"] if r["id"] == "risk-analyst")
    own["guide"]["summary"] = "An editor's own summary."
    old["roles"].append({**old["roles"][0], "id": "own-role", "label": "Own role", "guide": None})
    with engine.begin() as c:
        c.execute(
            text("INSERT INTO content_docs (key, data, version) VALUES ('career', CAST(:data AS jsonb), 9)"),
            {"data": json.dumps(old)},
        )
    command.upgrade(cfg, "0082")
    with engine.connect() as c:
        data, version = c.execute(text("SELECT data, version FROM content_docs WHERE key = 'career'")).one()
    assert version == 10
    roles = {r["id"]: r for r in data["roles"]}
    for rid, guide in m.new_guides().items():
        if rid != "risk-analyst":
            assert roles[rid]["guide"] == guide, rid
    assert roles["risk-analyst"]["guide"] == own["guide"]  # the editor's guide stays
    assert roles["own-role"]["guide"] is None
    expected = _seed_before_0083()
    next(r for r in expected["roles"] if r["id"] == "risk-analyst")["guide"] = own["guide"]
    expected["roles"].append(old["roles"][-1])
    assert CareerDoc.model_validate(data) == CareerDoc.model_validate(expected)
    text_ = json.dumps(data)
    assert text_.count("is open now") == 0
    assert "open until 5 December 2026" not in text_

    # run again, as a second deploy would: nothing changes, and the version stays
    command.downgrade(cfg, _before(cfg, "0082"))
    with engine.connect() as c:
        back, version = c.execute(text("SELECT data, version FROM content_docs WHERE key = 'career'")).one()
    assert CareerDoc.model_validate(back) == CareerDoc.model_validate(old)
    assert version == 11
    command.upgrade(cfg, "0082")
    with engine.begin() as c:
        c.execute(text("UPDATE alembic_version SET version_num = '0081'"))  # the same migration, a second time
    command.upgrade(cfg, "0082")
    with engine.connect() as c:
        again, version = c.execute(text("SELECT data, version FROM content_docs WHERE key = 'career'")).one()
    assert again == data
    assert version == 12


def test_the_december_8_guides_wait_for_a_manage_save_in_progress(scratch: tuple[Config, Engine]) -> None:
    """0082 locks the career row before it reads it (COM-504). A Manage save that holds the row when the migration
    starts commits first; the migration then reads that save and keeps it, so the editor's words are not lost."""
    cfg, engine = scratch
    command.upgrade(cfg, _before(cfg, "0082"))
    old = CareerDoc.model_validate(_seed_before_0082()).model_dump(mode="json", by_alias=True)
    with engine.begin() as c:
        c.execute(
            text("INSERT INTO content_docs (key, data, version) VALUES ('career', CAST(:data AS jsonb), 9)"),
            {"data": json.dumps(old)},
        )
    errors: list[BaseException] = []

    def migrate() -> None:
        try:
            command.upgrade(cfg, "0082")
        except BaseException as exc:  # handed back to the test thread
            errors.append(exc)

    with engine.begin() as editor:  # a Manage save: lock the row, write, commit later
        data = editor.execute(text("SELECT data FROM content_docs WHERE key = 'career' FOR UPDATE")).scalar_one()
        data["intro"] = "A Manage save made while the migration ran."
        editor.execute(
            text("UPDATE content_docs SET data = CAST(:data AS jsonb), version = version + 1 WHERE key = 'career'"),
            {"data": json.dumps(data)},
        )
        worker = threading.Thread(target=migrate)
        worker.start()
        with engine.connect() as watch:  # wait until the migration is queued behind the editor's lock
            for _ in range(600):
                waiting = watch.execute(
                    text(
                        "SELECT count(*) FROM pg_stat_activity WHERE datname = current_database() "
                        "AND wait_event_type = 'Lock'"
                    )
                ).scalar_one()
                if waiting or not worker.is_alive():
                    break
                time.sleep(0.05)
        assert waiting == 1, errors or "the migration never waited for the editor's lock"
    worker.join(30)
    assert not worker.is_alive()
    assert not errors, errors
    with engine.connect() as c:
        saved, version = c.execute(text("SELECT data, version FROM content_docs WHERE key = 'career'")).one()
    assert saved["intro"] == "A Manage save made while the migration ran."  # the editor's save stays
    assert {r["id"]: r["guide"] for r in saved["roles"]} == _migration(REFRESH).new_guides()
    assert version == 11  # the editor's +1, then the migration's


def test_the_december_8_guides_keep_an_editors_guide_and_run_once(caplog: pytest.LogCaptureFixture) -> None:
    """0082 leaves a guide an editor changed (logging its role), a role with no guide and a role it has no guide for,
    and changes nothing the second time, either way."""
    m = _migration(REFRESH)
    old = _seed_before_0082()
    analyst = next(r for r in old["roles"] if r["id"] == "data-analyst")
    analyst["guide"] = {**analyst["guide"], "summary": "An editor's own summary."}
    del next(r for r in old["roles"] if r["id"] == "consultant")["guide"]
    old["roles"].append({**old["roles"][1], "id": "own-role"})  # 0079's data scientist guide, under its own id
    with caplog.at_level(logging.INFO):
        out = m.refreshed(copy.deepcopy(old))
    CareerDoc.model_validate(out)
    roles = {r["id"]: r for r in out["roles"]}
    assert roles["data-analyst"] == analyst
    assert "guide" not in roles["consultant"]
    assert roles["own-role"]["guide"] == m.old_guides()["data-scientist"]
    assert roles["data-scientist"]["guide"] == m.new_guides()["data-scientist"]
    warnings = [r.getMessage() for r in caplog.records if r.levelno == logging.WARNING]
    assert warnings == ["Career Navigator: the data-analyst guide was edited, so it stays"]
    assert m.refreshed(copy.deepcopy(out)) == out
    assert m.refreshed(m.refreshed(copy.deepcopy(out), back=True), back=True) == old

    seed = _seed_before_0083()
    assert m.refreshed(copy.deepcopy(seed)) == seed
    assert m.refreshed(_seed_before_0082()) == seed


def test_a_saved_career_document_gets_the_december_20_postgraduate_options(scratch: tuple[Config, Engine]) -> None:
    """0083 on a document saved before it (as dev stores it): the new options come after the others, the version goes
    up and the result is the seed. Going back takes them off again."""
    cfg, engine = scratch
    command.upgrade(cfg, _before(cfg, "0083"))
    old = CareerDoc.model_validate(_seed_before_0083()).model_dump(mode="json", by_alias=True)
    assert len(old["furtherStudy"]["options"]) == 6
    with engine.begin() as c:
        c.execute(
            text("INSERT INTO content_docs (key, data, version) VALUES ('career', CAST(:data AS jsonb), 9)"),
            {"data": json.dumps(old)},
        )
    command.upgrade(cfg, "0083")
    with engine.connect() as c:
        data, version = c.execute(text("SELECT data, version FROM content_docs WHERE key = 'career'")).one()
    assert version == 10
    assert CareerDoc.model_validate(data) == CareerDoc.model_validate(read("career"))
    assert data["furtherStudy"]["options"][:6] == old["furtherStudy"]["options"]
    command.downgrade(cfg, _before(cfg, "0083"))
    with engine.connect() as c:
        back, version = c.execute(text("SELECT data, version FROM content_docs WHERE key = 'career'")).one()
    assert back == old
    assert version == 11


def test_the_december_20_postgraduate_options_come_in_once_and_keep_an_editors_own(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """0083 changes nothing the second time, skips an option whose page an editor already listed, keeps an edited text
    (and logs it), and leaves further study that is switched off alone."""
    m = _migration(POSTGRAD)
    seed = read("career")
    assert m.extended(copy.deepcopy(seed)) == seed

    old = _seed_before_0083()
    own = {"name": "Added in Manage", "note": "Own words.", "url": "https://pe.gatech.edu/degrees/analytics"}
    old["furtherStudy"]["options"].append(own)
    old["furtherStudy"]["body"] = "An editor's own text."
    with caplog.at_level(logging.INFO):
        out = m.extended(copy.deepcopy(old))
    CareerDoc.model_validate(out)
    options = out["furtherStudy"]["options"]
    assert options[6] == own
    assert [o["url"] for o in options].count(own["url"]) == 1
    assert len(options) == len(seed["furtherStudy"]["options"])
    assert out["furtherStudy"]["body"] == "An editor's own text."
    assert [r.getMessage() for r in caplog.records if r.levelno == logging.WARNING] == [
        "Career Navigator: the further-study text was edited, so it stays"
    ]
    assert m.extended(copy.deepcopy(out)) == out
    assert m.extended(out, back=True) == old

    off = {**seed, "furtherStudy": None}
    assert m.extended(off) == off
