# ruff: noqa: RUF001 - the page's words use typographic apostrophes and dashes, as the seed does
"""Career Navigator: Bahrain openings seen on 7 December 2026

Revision ID: 0080
Revises: 0079
Create Date: 2026-12-07 18:00:00

From a list of Bahrain graduate and internship openings compiled on 7 December 2026, the ones that could be confirmed
on the employer's own site that day (web/src/features/career/SOURCES.md, "Added on 7 December 2026"). A saved Career
Navigator document (content_docs 'career') gets:

- three employers' new words: Bank ABC's fresh graduate pool, EY's Audit Graduate Opportunity and Citi's Summer
  Analyst internship. Citi's 2027 Full Time Analyst posting was gone that day, so the card no longer offers it, and
  its button opens Citi's early careers page instead of a single posting. As in 0079, an employer changes only while
  every one of these fields still has the seed's old or new words; if an editor changed any of them, the whole card
  stays as it is, and the log says which field;
- two new employers after the others, Arab Insurance Group (Arig) and Grant Thornton Bahrain, each once: not when its
  id or its page is there already.

The version goes up, so an editor with the old one open is asked to load it again. The seed
(app/seed/data/career.json) already has all of this for a new install. Going back puts the old words back where a
card still has the new ones, and takes off a new employer that is still as this migration added it (a save in Manage,
which only fills in the defaults, doesn't count as a change).
"""

from __future__ import annotations

import copy
import json
import logging
from collections.abc import Sequence
from typing import Any

import sqlalchemy as sa
from alembic import op

revision: str = "0080"
down_revision: str | None = "0079"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

log = logging.getLogger("alembic.runtime.migration")

# By employer id: each field's (old, new) words.
EMPLOYERS: dict[str, dict[str, tuple[Any, Any]]] = {
    "bank-abc": {
        "offers": (
            [{"type": "careers"}],
            [{"type": "graduate", "name": "Fresh Graduate Opportunities"}],
        ),
        "why": (
            "An international bank headquartered in Bahrain. Its careers page links to its current vacancies.",
            "An international bank headquartered in Bahrain. Fresh graduates apply once to its standing pool, and the "
            "bank gets in touch when a suitable role opens: there is no fixed intake and no closing date.",
        ),
        "url": (
            "https://www.bank-abc.com/en/AboutABC/Pages/Culture-Careers.aspx",
            "https://bankabc.applytojob.com/apply/3ugc0JGuug/Fresh-Graduate-Opportunities",
        ),
        "cta": ("roles", "apply"),
    },
    "ey": {
        "offers": (
            [{"type": "graduate", "name": "Consulting Graduate Program"}],
            [
                {"type": "graduate", "name": "Consulting Graduate Program"},
                {"type": "graduate", "name": "Audit Graduate Opportunity"},
            ],
        ),
        "why": (
            "EY’s early careers board lists a Consulting Graduate Program and an audit graduate opening in Manama, "
            "both for recent graduates who are nationals.",
            "EY’s early careers board lists a Consulting Graduate Program and an Audit Graduate Opportunity in Manama, "
            "both for Bahraini graduates of the last 18 months; the audit one asks for an accounting degree with a "
            "GPA of 3.0 or more.",
        ),
    },
    "citi": {
        "offers": (
            [{"type": "graduate", "name": "Full Time Analyst, Bahrain - Seef 2027"}],
            [{"type": "internship", "name": "Summer Analyst, Bahrain 2027"}],
        ),
        "why": (
            "Citi’s 2027 Full Time Analyst programme in Seef is open. Graduate analysts join its technology hub to "
            "build software, with exposure to cloud and data analytics.",
            "Citi’s technology hub in Seef takes students on a 10-week Summer Analyst internship from June 2027, for "
            "computing, IT and MIS degrees. Its 2027 Full Time Analyst posting for graduates closed in December 2026. "
            "Analysts build software, with exposure to cloud and data analytics.",
        ),
        # The Full Time Analyst posting's page was gone on 7 Dec 2026 ("The page you are looking for doesn't exist"),
        # and the Summer Analyst posting closes on 14 Dec 2026, so the button opens Citi's early careers page, which
        # stays up from one year's postings to the next.
        "url": (
            "https://citi.wd5.myworkdayjobs.com/2/job/Seef--Bahrain/"
            "Technology---Application-Development--Full-Time-Analyst--Bahrain---Seef-2027_261005223",
            "https://jobs.citi.com/early-career-programs",
        ),
        "cta": ("apply", "programme"),
    },
}

NEW: list[dict[str, Any]] = [
    {
        "id": "arig",
        "name": "Arab Insurance Group (Arig)",
        "mono": "ARIG",
        "sector": "Insurance",
        "offers": [
            {"type": "internship"},
            {"type": "graduate", "name": "Graduate Development Program"},
        ],
        "tracks": ["quant", "business"],
        "why": "A reinsurer in Manama that takes interns all year, from university students to young professionals, "
        "in insurance, finance, accounting, IT and more: email its HR team, as its page says. It also runs an "
        "18-month Graduate Development Program.",
        "url": "https://www.arig.net/careers/internship/",
        "cta": "programme",
    },
    {
        "id": "grant-thornton",
        "name": "Grant Thornton Bahrain",
        "mono": "GT",
        "sector": "Audit & consulting",
        "offers": [{"type": "graduate", "name": "Trainee – Audit and Assurance"}],
        "tracks": ["consulting", "business"],
        "why": "Trainee roles in audit and assurance in Seef for graduates in accounting, finance or a related field, "
        "with a GPA of 3.0 or more and good Excel: audit fieldwork, drafting financial statements and meeting clients.",
        "url": "https://careers-page.com/grant-thornton-bahrain",
        "cta": "roles",
    },
]


def _bare(value: Any) -> Any:
    """The value without null fields: an offer stored with "name": null is the seed's offer without a name."""
    if isinstance(value, dict):
        return {k: _bare(v) for k, v in value.items() if v is not None}
    if isinstance(value, list):
        return [_bare(v) for v in value]
    return value


def _as_added(employer: dict[str, Any]) -> Any:
    """The employer compared the way this migration added it: a save in Manage writes every field, so `"hidden":
    false` (the default) and `"logo": null` don't count as an editor's change."""
    return _bare({"hidden": False, **employer})


def _swap(item: dict[str, Any], fields: dict[str, tuple[Any, Any]], back: bool) -> dict[str, Any]:
    """The employer with its fields' new words (back: the old ones). All or nothing: if an editor changed any of the
    fields, the card stays as it is, and the log says which field."""
    edited = [key for key, (old, new) in fields.items() if _bare(item.get(key)) not in (_bare(old), _bare(new))]
    if edited:
        if not back:
            log.warning("Career Navigator: %s's %s was edited, so it stays", item.get("id"), ", ".join(edited))
        return item
    out = dict(item)
    for key, (old, new) in fields.items():
        out[key] = copy.deepcopy(old if back else new)
    return out


def updated(doc: dict[str, Any], *, back: bool = False) -> dict[str, Any]:
    """The document with the 7 December openings (back: without them). Safe to run twice."""
    employers = [
        _swap(e, EMPLOYERS[e["id"]], back) if isinstance(e, dict) and e.get("id") in EMPLOYERS else e
        for e in doc.get("employers", [])
    ]
    if back:
        added = [_as_added(n) for n in NEW]
        employers = [e for e in employers if not isinstance(e, dict) or _as_added(e) not in added]
    else:
        ids = {e.get("id") for e in employers if isinstance(e, dict)}
        urls = {e.get("url") for e in employers if isinstance(e, dict)}
        employers += [copy.deepcopy(n) for n in NEW if n["id"] not in ids and n["url"] not in urls]
    return {**doc, "employers": employers}


def _apply(back: bool) -> None:
    db = op.get_bind()
    # FOR UPDATE: first runs on production in the same deploy as 0082, so a Manage save in progress lands first (COM-506).
    row = db.execute(sa.text("SELECT data FROM content_docs WHERE key = 'career' FOR UPDATE")).first()
    if row is None or not isinstance(row[0], dict):
        return  # a new install loads the seed, which has all of it
    data = updated(row[0], back=back)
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
