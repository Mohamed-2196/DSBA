# ruff: noqa: RUF001 - the page's words use typographic apostrophes, as the seed does
"""Career Navigator: the line under the title and the notes under the lists come down to one short line each

Revision ID: 0078
Revises: 0077
Create Date: 2026-12-01 12:00:00

PR #6's tabs dropped the notes under the lists; the design check (COM-441, F5) brings them back as one muted line
each, keeping what still matters: the logo disclaimer and "check each page" under the employers, and the fees line
and Tamkeen's Tamakkan list under the certificates. The line under the title (intro) described only the vacancies
and wrapped, so it becomes one line about all five tabs (COM-448, G2). A saved Career Navigator document
(content_docs 'career') gets the short lines only where a line still has the seed's old words; a line an editor
changed stays, and the migration logs that it did. The seed (app/seed/data/career.json) already has the short lines
for a new install.

Going back puts the old words back where the line still has the short one.
"""

from __future__ import annotations

import json
import logging
from collections.abc import Sequence
from typing import Any

import sqlalchemy as sa
from alembic import op

revision: str = "0078"
down_revision: str | None = "0077"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

log = logging.getLogger("alembic.runtime.migration")

# key: (the seed's words before, dev and production held them on 1 Dec 2026; the short line)
NOTES: dict[str, tuple[str, str]] = {
    "intro": (
        "Graduate programmes, internships and careers pages at employers in Bahrain.",
        "Where to apply, which certificates help, and what to study next.",
    ),
    "employersNote": (
        "Every button opens the employer’s own careers or programme page in a new tab. Programmes open and close during the year, and many are for Bahraini nationals only, so check each page for dates and entry rules. If you’re Bahraini, Tamkeen’s National Employment Program can pay part of a new graduate’s salary for up to five years; the employer applies for it. The track tags are our guide to the kind of work, not a list of vacancies. Logos belong to their owners and are shown only to identify each organisation; DSBA Hub is not affiliated with or endorsed by any of them.",
        "Logos belong to their owners. DSBA Hub isn’t linked to any of these employers. Dates and entry rules change, so check each page.",
    ),
    "certNote": (
        "Fees, exam dates and entry rules change, so check each official page before you plan around one. Bahraini job seekers can get some of these paid for by Tamkeen’s Tamakkan programme: CFA, FRM and AWS Cloud Practitioner are on its approved list.",
        "Fees, exam dates and entry rules change, so check the official page first. Bahraini job seekers can get CFA, FRM and AWS Cloud Practitioner paid for by Tamkeen’s Tamakkan programme.",
    ),
}


def shortened(doc: dict[str, Any], *, back: bool = False) -> dict[str, Any]:
    """The document with each note that still has the seed's words in its short line (back: the other way round)."""
    out = dict(doc)
    for key, (old, new) in NOTES.items():
        before, after = (new, old) if back else (old, new)
        if out.get(key) == before:
            out[key] = after
        elif out.get(key) != after and not back:
            log.warning("Career Navigator: the %s was edited, so it stays", key)
    return out


def _apply(back: bool) -> None:
    db = op.get_bind()
    row = db.execute(sa.text("SELECT data FROM content_docs WHERE key = 'career'")).first()
    if row is None or not isinstance(row[0], dict):
        return  # a new install loads the seed, which has the short lines
    data = shortened(row[0], back=back)
    if data == row[0]:
        return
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
