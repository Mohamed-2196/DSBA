"""A library file's cover (GET /library/items/{id}/cover): a 302 to a short-lived link to its first page.

A library page asks for many covers at once, so each one must stay small: it reads whether the file's module is
hidden and the cover's key, never the module's chapters, lessons and topics or the file's text (COM-520)."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy import Engine, event
from sqlalchemy.orm import Session

from app.models import LibraryItem, LibraryText, Module, User
from app.models.library import ItemStatus, TextStatus
from tests.content.conftest import API

Clients = Callable[..., TestClient]
Share = Callable[..., dict[str, Any]]
MODULE = "economics"


@contextmanager
def statements(engine: Engine) -> Iterator[list[str]]:
    seen: list[str] = []

    def record(conn: Any, cursor: Any, statement: str, *args: Any) -> None:
        seen.append(statement)

    event.listen(engine, "before_cursor_execute", record)
    try:
        yield seen
    finally:
        event.remove(engine, "before_cursor_execute", record)


def _with_cover(db: Session, item_id: str, *, body: str = "Question 1 " * 2000) -> str:
    key = f"covers/{item_id}.webp"
    db.add(LibraryText(item_id=item_id, status=TextStatus.done, body=body, cover_key=key))
    db.commit()
    return key


def _cover(c: TestClient, item_id: str) -> Any:
    return c.get(f"{API}/library/items/{item_id}/cover", follow_redirects=False)


def test_a_cover_redirects_to_its_picture_and_a_file_without_one_is_not_found(
    client_for: Clients, moderator: User, modules: dict[str, Module], share_file: Share, db: Session
) -> None:
    with_cover = share_file(client_for(moderator), title="EC1002 ZA May 2024", kind="past-paper", module_id=MODULE)
    without = share_file(client_for(moderator), title="EC1002 ZB May 2024", kind="past-paper", module_id=MODULE)
    key = _with_cover(db, with_cover["id"])

    r = _cover(client_for(), with_cover["id"])
    assert r.status_code == 302
    assert key in r.headers["location"]
    assert "max-age" in r.headers["cache-control"]
    assert _cover(client_for(), without["id"]).status_code == 404


def test_a_cover_reads_neither_the_modules_contents_nor_the_files_text(
    client_for: Clients, moderator: User, modules: dict[str, Module], share_file: Share, db: Session, engine: Engine
) -> None:
    item = share_file(client_for(moderator), title="EC1002 ZA May 2024", kind="past-paper", module_id=MODULE)
    _with_cover(db, item["id"])
    guest = client_for()
    assert _cover(guest, item["id"]).status_code == 302  # warm: anything done once per process is done
    db.expunge_all()  # the request shares this session: nothing it needs may already be loaded

    with statements(engine) as seen:
        assert _cover(guest, item["id"]).status_code == 302
    sql = "\n".join(seen).lower()
    for table in ("chapters", "lessons", "chapter_topics"):
        assert f"from {table}" not in sql, f"a cover loaded {table}"
    assert "library_texts.body" not in sql
    assert "library_texts.search_vector" not in sql
    assert len(seen) <= 3, seen


def test_a_hidden_modules_cover_is_not_found_by_students_but_staff_see_it(
    client_for: Clients,
    student: User,
    moderator: User,
    admin: User,
    modules: dict[str, Module],
    share_file: Share,
    db: Session,
) -> None:
    item = share_file(client_for(moderator), title="EC1002 ZA May 2024", kind="past-paper", module_id=MODULE)
    _with_cover(db, item["id"])
    module = db.get(Module, MODULE)
    assert module is not None
    module.hidden = True
    db.commit()

    assert _cover(client_for(), item["id"]).status_code == 404
    assert _cover(client_for(student), item["id"]).status_code == 404
    assert _cover(client_for(admin), item["id"]).status_code == 302  # staff who didn't upload it: the staff rule
    assert _cover(client_for(moderator), item["id"]).status_code == 302  # its uploader


def test_a_removed_files_cover_is_not_found_even_by_the_librarys_managers(
    client_for: Clients, moderator: User, admin: User, modules: dict[str, Module], share_file: Share, db: Session
) -> None:
    item = share_file(client_for(moderator), title="EC1002 ZA May 2024", kind="past-paper", module_id=MODULE)
    _with_cover(db, item["id"])
    row = db.get(LibraryItem, item["id"])
    assert row is not None
    row.status = ItemStatus.removed
    db.commit()

    assert client_for(admin).get(f"{API}/library/items/{item['id']}").status_code == 200  # managers still see the file
    assert _cover(client_for(admin), item["id"]).status_code == 404
    assert _cover(client_for(moderator), item["id"]).status_code == 404
