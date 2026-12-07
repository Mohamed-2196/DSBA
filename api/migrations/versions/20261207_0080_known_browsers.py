"""Known browsers (SEC-67): each account's salt for its known-browser cookies

Revision ID: 0080
Revises: 0079
Create Date: 2026-12-07 12:00:00

users.browser_salt signs the account's known-browser cookies (app/services/known_browsers.py). Every account starts
without one: its browsers become known at their next sign-in. Going back drops the column, and with it every known
browser.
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


def downgrade() -> None:
    op.drop_column("users", "browser_salt")
