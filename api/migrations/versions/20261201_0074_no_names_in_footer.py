"""the footer and About name no one: no contributors, and the © line reads "DSBA Hub"

Revision ID: 0074
Revises: 0073
Create Date: 2026-12-01 09:00:00

Site settings saved before (content_docs 'site') get what the seed (app/seed/data/site.json) now has: an empty
contributors list, so the footer and About show no names, and "DSBA Hub" after the © years. The students who shared
notes stay on About. Going down leaves the settings as they are: the names aren't kept here.
"""

from __future__ import annotations

import json
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0074"
down_revision: str | None = "0073"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

COPYRIGHT_HOLDER = "DSBA Hub"


def upgrade() -> None:
    db = op.get_bind()
    row = db.execute(sa.text("SELECT data FROM content_docs WHERE key = 'site'")).first()
    if row is None or not isinstance(row[0], dict):
        return
    data = {**row[0], "contributors": [], "copyrightHolder": COPYRIGHT_HOLDER}
    db.execute(
        sa.text("UPDATE content_docs SET data = CAST(:data AS jsonb), version = version + 1 WHERE key = 'site'"),
        {"data": json.dumps(data)},
    )


def downgrade() -> None:
    pass
