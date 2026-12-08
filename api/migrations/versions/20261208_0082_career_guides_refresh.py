"""Career Navigator: the nine guides as the Researcher re-checked them on 8 December 2026

Revision ID: 0082
Revises: 0081
Create Date: 2026-12-08 12:00:00

A week after the Careers tab shipped, the business analyst guide still said Citi's 2027 graduate programme was open
and linked its posting, which Citi had taken down (COM-502). The Researcher re-checked every posting in the nine guides
on 8 December 2026 and rewrote careers.json: Citi leads with its early careers page, closed postings say so, and
time-bound lines carry their dates. A saved Career Navigator document (content_docs 'career') gets:

- each role its new `guide`, from 20261208_0082_career_guides_refresh.json beside this file (careers.json's `roles`,
  as it is), but only while the role's guide is still the one 0079 loaded (20261201_0079_career_guides.json). If an
  editor changed a guide, it stays as it is, and the log names the role. A role with no guide, or one the Researcher
  has no guide for, stays as it is too.

The row is locked before it is read, so a Manage save in progress lands first and stays. The version goes up, so an
editor with the old one open is asked to load it again. The seed (app/seed/data/career.json) already has the new
guides for a new install. Going back puts 0079's guide back on a role whose guide is still this migration's.
"""

from __future__ import annotations

import copy
import json
import logging
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import sqlalchemy as sa
from alembic import op

revision: str = "0082"
down_revision: str | None = "0081"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

log = logging.getLogger("alembic.runtime.migration")

HERE = Path(__file__).parent
OLD_FILE = HERE / "20261201_0079_career_guides.json"
NEW_FILE = HERE / "20261208_0082_career_guides_refresh.json"


def _read(path: Path) -> dict[str, dict[str, Any]]:
    data: dict[str, dict[str, Any]] = json.loads(path.read_text(encoding="utf-8"))
    return data


def old_guides() -> dict[str, dict[str, Any]]:
    """Each role's guide by role id, as 0079 loaded it (careers.json of 30 Nov / 1 Dec 2026)."""
    return _read(OLD_FILE)


def new_guides() -> dict[str, dict[str, Any]]:
    """Each role's guide by role id, as the Researcher re-checked it on 8 Dec 2026."""
    return _read(NEW_FILE)


def refreshed(doc: dict[str, Any], *, back: bool = False) -> dict[str, Any]:
    """The document with the 8 December guides (back: with 0079's). A guide changes only while it is the other
    file's, word for word; a guide an editor changed stays, and the log names its role. Safe to run twice."""
    old, new = old_guides(), new_guides()
    before, after = (new, old) if back else (old, new)
    roles = []
    for r in doc.get("roles", []):
        rid = r.get("id", "") if isinstance(r, dict) else ""
        guide = r.get("guide") if isinstance(r, dict) else None
        if rid in before and rid in after and guide is not None:
            if guide == before[rid]:
                r = {**r, "guide": copy.deepcopy(after[rid])}
            elif guide != after[rid] and not back:
                log.warning("Career Navigator: the %s guide was edited, so it stays", rid)
        roles.append(r)
    return {**doc, "roles": roles}


def _apply(back: bool) -> None:
    db = op.get_bind()
    # FOR UPDATE: a Manage save that holds the row commits first and is read here, not written over (COM-504).
    row = db.execute(sa.text("SELECT data FROM content_docs WHERE key = 'career' FOR UPDATE")).first()
    if row is None or not isinstance(row[0], dict):
        return  # a new install loads the seed, which has the new guides
    data = refreshed(row[0], back=back)
    if data == row[0]:
        return  # nothing left to change: the version stays, so no editor is asked to reload
    db.execute(
        sa.text(
            "UPDATE content_docs SET data = CAST(:data AS jsonb), version = version + 1, updated_at = now(), "
            "updated_by = NULL WHERE key = 'career'"
        ),
        {"data": json.dumps(data)},
    )


def upgrade() -> None:
    _apply(back=False)


def downgrade() -> None:
    _apply(back=True)
