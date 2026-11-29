"""Notes on a lesson's page switched off

Revision ID: 0071
Revises: 0067
Create Date: 2026-11-30 09:00:00

A lesson's page without note-taking (founder, 29 Nov): its own switch, inside Notes, is stored off on every install,
for admins too, until an admin switches it on in Manage, Access. The notebook, its notes and their lessons stay as
they are. Going back removes the switch, which that code doesn't know.
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0071"
down_revision: str | None = "0067"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

FEATURE = "notes.lesson"


def upgrade() -> None:
    """Stores the switch off, with no setter and no roles, as a change from the command line does."""
    op.execute(
        sa.text(
            "INSERT INTO feature_switches (feature, mode, updated_by, updated_at) VALUES (:feature, 'off', NULL, now()) "
            "ON CONFLICT (feature) DO UPDATE SET mode = 'off', updated_by = NULL, updated_at = now()"
        ).bindparams(feature=FEATURE)
    )
    op.execute(sa.text("DELETE FROM feature_switch_roles WHERE feature = :feature").bindparams(feature=FEATURE))


def downgrade() -> None:
    op.execute(sa.text("DELETE FROM feature_switch_roles WHERE feature = :feature").bindparams(feature=FEATURE))
    op.execute(sa.text("DELETE FROM feature_switches WHERE feature = :feature").bindparams(feature=FEATURE))
