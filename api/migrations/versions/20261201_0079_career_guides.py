# ruff: noqa: RUF001 - the page's words use typographic apostrophes, as the seed does
"""Career Navigator: a guide for each career (the Careers tab), and the 1 December re-check

Revision ID: 0079
Revises: 0078
Create Date: 2026-12-01 16:00:00

The founder, 1 Dec 2026 (COM-369, card 62d56628): each of the nine careers gets a character that answers seven
questions from the Researcher's checked script, and the page takes the audit's fixes. A saved Career Navigator
document (content_docs 'career') gets:

- each role its `guide`: the role's entry in the Researcher's careers.json (COM-379, facts checked 30 Nov 2026),
  as it is, from 20261201_0079_career_guides.json beside this file. Only a role that has no guide yet gets one, and
  only a role the seed has (by id);
- six employers' and five certificates' fixes (COM-379's audit, section 5): each employer or certificate changes
  only while every one of its fields still has the seed's old or new words; if an editor changed any of them, the
  whole item stays as it is, and the log says which field;
- the line under the title (intro) names the Gulf and the world, and the date the links were checked becomes
  1 December 2026, each only while it has the seed's old words.

The seed (app/seed/data/career.json) already has all of this for a new install. Going back takes off the guides
this migration added (a guide still equal to the file's) and puts the old words back where a field still has the
new ones.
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

revision: str = "0079"
down_revision: str | None = "0078"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

log = logging.getLogger("alembic.runtime.migration")

GUIDES_FILE = Path(__file__).with_name("20261201_0079_career_guides.json")


def guides() -> dict[str, dict[str, Any]]:
    """Each role's guide by role id, as the Researcher's careers.json has it."""
    data: dict[str, dict[str, Any]] = json.loads(GUIDES_FILE.read_text(encoding="utf-8"))
    return data


# The page's own words: key -> (before, after).
PAGE: dict[str, tuple[str, str]] = {
    "intro": (
        "Where to apply, which certificates help, and what to study next.",
        "Nine careers, with employers in Bahrain, the Gulf and worldwide.",
    ),
    "checkedOn": ("8 November 2026", "1 December 2026"),
}

CITI_POSTING = (
    "https://citi.wd5.myworkdayjobs.com/2/job/Seef--Bahrain/"
    "Technology---Application-Development--Full-Time-Analyst--Bahrain---Seef-2027_261005223"
)

# Employers by id: field -> (before, after).
EMPLOYERS: dict[str, dict[str, tuple[Any, Any]]] = {
    "citi": {
        "offers": (
            [{"type": "graduate", "name": "Full Time Analyst Program, Technology"}],
            [{"type": "graduate", "name": "Full Time Analyst, Bahrain - Seef 2027"}],
        ),
        "why": (
            "Graduate analysts join Citi’s technology hub in Bahrain to build software, with exposure to cloud and data analytics.",
            "Citi’s 2027 Full Time Analyst programme in Seef is open. Graduate analysts join its technology hub to build software, with exposure to cloud and data analytics.",
        ),
        "url": ("https://jobs.citi.com/early-career-programs", CITI_POSTING),
        "cta": ("roles", "apply"),
    },
    "benefit": {
        "why": (
            "A summer internship at Bahrain’s payments network, with on-the-job training in data services and payment services.",
            "A summer internship for third- and fourth-year students at Bahrain’s payments network, with on-the-job training in data services and payment services.",
        ),
    },
    "zain-bahrain": {
        "offers": (
            [{"type": "internship", "name": "Zain Career Connect"}],
            [{"type": "graduate", "name": "Generation Z trainee roles"}],
        ),
        "why": (
            "A summer internship for university students in teams such as marketing, customer experience, network operations and digital innovation.",
            "Zain posts Generation Z trainee roles through the year, such as Data Analytics Trainee and Digital Analytics Trainee. Check its careers page for the next one.",
        ),
    },
    "kfh-bahrain": {
        "offers": (
            [{"type": "internship", "name": "Summer Internship Programme"}],
            [{"type": "careers", "name": None}],
        ),
        "why": (
            "Hands-on training across a wide range of the bank’s departments, with an induction and a mentor.",
            "Ran a summer internship in 2025; check its page for the next one.",
        ),
    },
    "iga": {
        "why": (
            "A paid year of on-the-job training in the government’s digital teams for Bahraini graduates in IT, computer science or a related field.",
            "iGA has run three batches; the last closed in May 2025. Watch this page for the next.",
        ),
    },
    "sgb": {
        "why": (
            "Three months for Bahraini graduates across banking and finance, digital finance, operations, business development and risk at a digital bank in Bahrain.",
            "SGB took its first group of Bahraini graduates for three months in September 2026.",
        ),
    },
}

# Certificates by id: field -> (before, after).
CERTS: dict[str, dict[str, tuple[Any, Any]]] = {
    "tableau": {
        "name": ("Tableau certification", "Salesforce Certified Tableau Desktop Foundations"),
        "short": ("Tableau", "Tableau Desktop Foundations"),
        "goodFor": (
            "Dashboard-focused analyst and BI roles. Desktop Foundations is the entry exam and Data Analyst is the next level.",
            "Dashboard-focused analyst and BI roles. Tableau Desktop Foundations is the entry exam (USD 75), then Tableau Data Analyst (USD 200).",
        ),
    },
    "gcp-pde": {
        "goodFor": (
            "Designing data processing systems on Google Cloud: pipelines, storage, security and running machine learning models.",
            "A later-career goal, not a student exam: Google recommends 3+ years of industry experience. It covers data pipelines, storage, security and machine learning models on Google Cloud.",
        ),
    },
    "cloudera-generalist": {
        "name": ("Cloudera Data Platform Generalist Certification", "Cloudera Generalist"),
    },
    "udacity-python": {
        "name": ("Programming for Data Science with Python Nanodegree", "Python for Data Science Nanodegree"),
    },
    "aws-ccp": {
        "name": ("AWS Certified Cloud Practitioner", "AWS Certified Cloud Practitioner (CLF-C02)"),
    },
}


def _bare(value: Any) -> Any:
    """The value without null fields: an offer stored with "name": null is the seed's offer without a name."""
    if isinstance(value, dict):
        return {k: _bare(v) for k, v in value.items() if v is not None}
    if isinstance(value, list):
        return [_bare(v) for v in value]
    return value


def _swap(item: dict[str, Any], fields: dict[str, tuple[Any, Any]], what: str, back: bool) -> dict[str, Any]:
    """The item with its fields' new words (back: the old ones). All or nothing: if an editor changed any of the
    fields, the item stays as it is, so a card is never half old and half new, and the log says which field."""
    edited = []
    for key, (old, new) in fields.items():
        if _bare(item.get(key)) not in (_bare(old), _bare(new)):
            edited.append(key)
    if edited:
        if not back:
            log.warning("Career Navigator: %s's %s was edited, so it stays", what, ", ".join(edited))
        return item
    out = dict(item)
    for key, (old, new) in fields.items():
        before, after = (new, old) if back else (old, new)
        if _bare(out.get(key)) == _bare(before):
            out[key] = copy.deepcopy(after)
    return out


def rechecked(doc: dict[str, Any], *, back: bool = False) -> dict[str, Any]:
    """The document with the guides and the 1 December fixes (back: without them). Safe to run twice."""
    out = dict(doc)
    for key, change in PAGE.items():  # the page's two lines are separate fixes
        out = _swap(out, {key: change}, "the page", back)
    out["employers"] = [
        _swap(e, EMPLOYERS[e.get("id", "")], str(e.get("id")), back) if e.get("id") in EMPLOYERS else e
        for e in doc.get("employers", [])
    ]
    out["certs"] = [
        _swap(c, CERTS[c.get("id", "")], str(c.get("id")), back) if c.get("id") in CERTS else c
        for c in doc.get("certs", [])
    ]
    new = guides()
    roles = []
    for r in doc.get("roles", []):
        g = new.get(r.get("id", ""))
        if g is not None and not back and r.get("guide") is None:
            r = {**r, "guide": copy.deepcopy(g)}
        elif g is not None and back and r.get("guide") == g:
            r = {k: v for k, v in r.items() if k != "guide"}
        roles.append(r)
    out["roles"] = roles
    return out


def _apply(back: bool) -> None:
    db = op.get_bind()
    row = db.execute(sa.text("SELECT data FROM content_docs WHERE key = 'career'")).first()
    if row is None or not isinstance(row[0], dict):
        return  # a new install loads the seed, which has all of it
    data = rechecked(row[0], back=back)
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
