"""Career Navigator: more postgraduate options, checked on 20 December 2026

Revision ID: 0083
Revises: 0082
Create Date: 2026-12-20 18:00:00

From a list of master's degrees and University of London awards, the ones that could be confirmed on the university's
own page (web/src/features/career/SOURCES.md, "Postgraduate options added on 20 December 2026"). A saved Career
Navigator document (content_docs 'career') gets, from 20261220_0083_more_postgrad.json beside this file:

- the new options after the others, each only if the document has no option with the same page yet, so one an editor
  added by hand isn't listed twice;
- the new text beside them, which says when the dates and fees were checked, but only while it still has the seed's
  old words. If an editor changed it, it stays, and the log says so.

A document with further study switched off stays off. The row is locked before it is read, so a Manage save in
progress lands first and stays. The version goes up, so an editor with the old one open is asked to load it again.
The seed (app/seed/data/career.json) already has all of this for a new install.

Going back takes off the options that are still as this migration added them and puts the old text back where it is
still the new one. The previous release refuses a `certificate` option and a list of more than 12, so one of these
that an editor changed has to be taken off in Manage before going back.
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

revision: str = "0083"
down_revision: str | None = "0082"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

log = logging.getLogger("alembic.runtime.migration")

FILE = Path(__file__).parent / "20261220_0083_more_postgrad.json"


def additions() -> dict[str, Any]:
    """`options` (the new ones, as the seed has them) and the text beside them: `oldBody` and `newBody`."""
    data: dict[str, Any] = json.loads(FILE.read_text(encoding="utf-8"))
    return data


def extended(doc: dict[str, Any], *, back: bool = False) -> dict[str, Any]:
    """The document with the new options and text (back: without them). Safe to run twice."""
    study = doc.get("furtherStudy")
    if not isinstance(study, dict):
        return doc
    new = additions()
    options = list(study.get("options") or [])
    if back:
        options = [o for o in options if o not in new["options"]]
    else:
        pages = {o.get("url") for o in options}
        options += [copy.deepcopy(o) for o in new["options"] if o["url"] not in pages]
    before, after = (new["newBody"], new["oldBody"]) if back else (new["oldBody"], new["newBody"])
    body = study.get("body")
    if body == before:
        body = after
    elif body != after and not back:
        log.warning("Career Navigator: the further-study text was edited, so it stays")
    return {**doc, "furtherStudy": {**study, "body": body, "options": options}}


def _apply(back: bool) -> None:
    db = op.get_bind()
    # FOR UPDATE: a Manage save that holds the row commits first and is read here, not written over.
    row = db.execute(sa.text("SELECT data FROM content_docs WHERE key = 'career' FOR UPDATE")).first()
    if row is None or not isinstance(row[0], dict):
        return  # a new install loads the seed, which has them
    data = extended(row[0], back=back)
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
