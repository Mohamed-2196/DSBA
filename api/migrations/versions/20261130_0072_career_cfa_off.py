# ruff: noqa: RUF001 - the page's words use typographic apostrophes and dashes, as the seed does
"""Career Navigator: the CFA Institute Research Challenge comes off the page

Revision ID: 0072
Revises: 0071
Create Date: 2026-11-30 10:00:00

The founder, 29 Nov 2026: the Research Challenge card is out of date and goes before go-live. A saved Career Navigator
document (content_docs 'career') loses two parts, each only while it still has the seed's words:

- the featured card (`featured` becomes null, so nothing shows beside the page title);
- the financial analyst's own Presenting step, which sent students to that card; the row then shows the skill's
  usual step.

A part an editor changed stays as it is, and the migration logs that it did. The seed (app/seed/data/career.json)
already has the change for a new install. Sources are in web/src/features/career/SOURCES.md.

Going back leaves the document as it is: the card was out of date.
"""

from __future__ import annotations

import json
import logging
from collections.abc import Sequence
from typing import Any

import sqlalchemy as sa
from alembic import op

revision: str = "0072"
down_revision: str | None = "0071"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

log = logging.getLogger("alembic.runtime.migration")

# What the seed had (after 0062) and dev still held on 29 Nov 2026: a part still equal to it is the seed's.
FEATURED: dict[str, Any] = {
    "id": "cfa-research-challenge",
    "kind": "Competition",
    "title": "CFA Institute Research Challenge 2027",
    "organiser": "CFA Institute",
    "mono": "CFA",
    "logo": {"kind": "cert", "id": "cfa"},
    "badge": "This season’s teams are set",
    "open": False,
    "blurb": "Teams of students research a listed company, write an equity research report and present it to judges.",
    "note": "Teams for the 2026–27 season formed in October. Ask the programme office about joining next season.",
    "url": "https://www.cfainstitute.org/insights/events/research-challenge",
}

ROLE = "financial-analyst"
SKILL = "presenting"
STEP: dict[str, Any] = {
    "kind": "opps",
    "text": "Enter the CFA Institute Research Challenge next season and present to a panel.",
}


def retire(data: dict[str, Any]) -> dict[str, Any]:
    """The document without the seed's Research Challenge card and the analyst's step to it. Safe to run twice.

    A featured card or a step that differs from the seed's was an editor's choice: it stays, with a warning in the log.
    """
    data = dict(data)
    featured = data.get("featured")
    if featured == FEATURED:
        data["featured"] = None
    elif featured is not None:
        log.warning("Career Navigator: the featured card was edited, so it stays: %s", featured.get("title"))

    roles = []
    for r in data.get("roles", []):
        close = r.get("close") or {}
        if r.get("id") == ROLE and SKILL in close:
            if close[SKILL] == STEP:
                r = {**r, "close": {k: v for k, v in close.items() if k != SKILL}}
            else:
                log.warning("Career Navigator: the %s's %s step was edited, so it stays", ROLE, SKILL)
        roles.append(r)
    data["roles"] = roles
    return data


def upgrade() -> None:
    db = op.get_bind()
    row = db.execute(sa.text("SELECT data FROM content_docs WHERE key = 'career'")).first()
    if row is None or not isinstance(row[0], dict):
        return  # a new install loads the seed, which has the change
    data = retire(row[0])
    if data == row[0]:
        return  # nothing of the seed's left to take off: the version stays, so no editor is asked to reload
    db.execute(
        sa.text(
            "UPDATE content_docs SET data = CAST(:data AS jsonb), version = version + 1, updated_at = now(), "
            "updated_by = NULL WHERE key = 'career'"
        ),
        {"data": json.dumps(data)},
    )


def downgrade() -> None:
    pass
