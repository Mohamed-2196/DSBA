"""Known browsers (SEC-67): each account's salt for its known-browser cookies, and whose wrong passwords they were

Revision ID: 0080
Revises: 0079
Create Date: 2026-12-07 12:00:00

users.browser_salt signs the account's known-browser cookies (app/services/known_browsers.py). Every account starts
without one: its browsers become known at their next sign-in. sign_in_attempts.browser holds a known browser's id on
its own wrong passwords, so each known browser has its own failure budget. Going back drops both columns, and with
them every known browser.
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0080"
down_revision: str | None = "0079"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("users", sa.Column("browser_salt", sa.String(length=32), nullable=True))
    op.add_column("sign_in_attempts", sa.Column("browser", sa.String(length=32), nullable=True))
    op.create_index(
        "ix_sign_in_attempts_browser_created", "sign_in_attempts", ["kind", "browser", "created_at"], unique=False
    )


def downgrade() -> None:
    op.drop_index("ix_sign_in_attempts_browser_created", table_name="sign_in_attempts")
    op.drop_column("sign_in_attempts", "browser")
    op.drop_column("users", "browser_salt")
