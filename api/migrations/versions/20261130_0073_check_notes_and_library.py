"""the automatic check for shared notes and library uploads

Revision ID: 0073
Revises: 0072
Create Date: 2026-11-30 12:00:00

- `content_checks` also checks a note shared with a module ('shared_note') and a student's library upload waiting for
  review ('library_item'): its target type grows to 20 characters.
- `shared_notes.check_state`: a shared note whose pictures the check holds from its readers ('checking', 'held').
- The `notes.auto-check` and `library.auto-check` switches are stored off on every install: they need
  DSBA_ANTHROPIC_API_KEY, and the founder decides when each goes on. An admin switches them on in Manage, Access.
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0073"
down_revision: str | None = "0072"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

FEATURES = ("notes.auto-check", "library.auto-check")


def upgrade() -> None:
    op.alter_column("content_checks", "target_type", type_=sa.String(20), existing_nullable=False)
    op.drop_constraint(op.f("ck_content_checks_target_type"), "content_checks", type_="check")
    op.create_check_constraint(
        op.f("ck_content_checks_target_type"),
        "content_checks",
        "target_type IN ('image', 'thread', 'reply', 'shared_note', 'library_item')",
    )
    op.add_column("shared_notes", sa.Column("check_state", sa.String(10)))
    for feature in FEATURES:
        op.execute(
            sa.text(
                "INSERT INTO feature_switches (feature, mode, updated_by, updated_at) "
                "VALUES (:feature, 'off', NULL, now()) "
                "ON CONFLICT (feature) DO UPDATE SET mode = 'off', updated_by = NULL, updated_at = now()"
            ).bindparams(feature=feature)
        )
        op.execute(sa.text("DELETE FROM feature_switch_roles WHERE feature = :feature").bindparams(feature=feature))


def downgrade() -> None:
    for feature in FEATURES:
        op.execute(sa.text("DELETE FROM feature_switch_roles WHERE feature = :feature").bindparams(feature=feature))
        op.execute(sa.text("DELETE FROM feature_switches WHERE feature = :feature").bindparams(feature=feature))
    op.drop_column("shared_notes", "check_state")
    op.execute("DELETE FROM content_checks WHERE target_type IN ('shared_note', 'library_item')")
    op.drop_constraint(op.f("ck_content_checks_target_type"), "content_checks", type_="check")
    op.create_check_constraint(
        op.f("ck_content_checks_target_type"), "content_checks", "target_type IN ('image', 'thread', 'reply')"
    )
    op.alter_column("content_checks", "target_type", type_=sa.String(10), existing_nullable=False)
