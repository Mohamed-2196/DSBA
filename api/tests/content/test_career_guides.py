"""Career Navigator's guides (the Careers tab): each career's character script, loaded unchanged from the Researcher's
careers.json, and the 1 December re-check (COM-456). The reference copy of careers.json is the file migration 0081
loads (migrations/versions/20261208_0081_career_guides_refresh.json, the Researcher's 8 December re-check, COM-502),
so the seed, the migration and the page agree."""

from __future__ import annotations

import copy
import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import Module, User
from app.seed.loader import load_career, read
from tests.content.conftest import API

Clients = Callable[..., TestClient]
CAREER = f"{API}/career"
EDIT = f"{API}/career/edit"
CAREERS_JSON = Path(__file__).resolve().parents[2] / "migrations/versions/20261208_0081_career_guides_refresh.json"
ROLES = [
    "data-analyst",
    "data-scientist",
    "business-analyst",
    "bi-developer",
    "risk-analyst",
    "financial-analyst",
    "ml-engineer",
    "product-analyst",
    "consultant",
]


def researcher() -> dict[str, dict[str, Any]]:
    """careers.json → roles, as the Researcher wrote it."""
    data: dict[str, dict[str, Any]] = json.loads(CAREERS_JSON.read_text(encoding="utf-8"))
    return data


def by_id(items: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    return {i["id"]: i for i in items}


def test_the_reference_file_has_nine_careers_seven_questions_each_and_134_bubbles() -> None:
    roles = researcher()
    assert list(roles) == ROLES
    assert all(len(r["script"]) == 7 for r in roles.values())
    assert sum(len(a["bubbles"]) for r in roles.values() for a in r["script"]) == 134


def test_the_page_serves_every_careers_guide_exactly_as_the_researcher_wrote_it(
    client_for: Clients, db: Session
) -> None:
    load_career(db)
    db.commit()
    body = client_for().get(CAREER).json()["data"]
    roles = by_id(body["roles"])
    for rid, guide in researcher().items():
        assert roles[rid]["guide"] == guide, rid  # every key and every word, nothing added or left out


def test_the_page_has_no_sample_text_and_no_research_challenge(client_for: Clients, db: Session) -> None:
    load_career(db)
    db.commit()
    text = client_for().get(CAREER).text
    assert text.count("sample") == 0
    assert text.count("Research Challenge") == 0


def test_no_guide_says_citis_closed_graduate_posting_is_open(client_for: Clients, db: Session) -> None:
    """COM-502 (8 Dec 2026): Citi's 2027 Full Time Analyst posting closed on 5 Dec and was gone by 7 Dec. No bubble or
    summary says a programme "is open now", and the business analyst's Citi row leads with Citi's early careers page,
    the link the page shows. The closed posting stays only as a later evidence row that says it closed."""
    load_career(db)
    db.commit()
    body = client_for().get(CAREER)
    assert body.text.count("is open now") == 0
    ba = by_id(body.json()["data"]["roles"])["business-analyst"]["guide"]
    citi = next(e for e in ba["employers"] if e["key"] == "bh-citi")
    assert citi["source"] == citi["evidence"][0]["url"] == "https://jobs.citi.com/early-career-programs"
    dead = [ev for ev in citi["evidence"] if "Full-Time-Analyst--Bahrain---Seef-2027" in ev["url"]]
    assert [ev["date"].startswith("posted 2026-11-09; closed 2026-12-05") for ev in dead] == [True]
    text = " ".join(b["text"] for a in ba["script"] for b in a["bubbles"]) + ba["summary"]
    assert "open until 5 December" not in text


def test_the_page_shows_the_ten_audit_updates(client_for: Clients, db: Session) -> None:
    """COM-379's audit, section 5a and 5d, and the page's own two lines (COM-456)."""
    load_career(db)
    db.commit()
    data = client_for().get(CAREER).json()["data"]
    employers, certs = by_id(data["employers"]), by_id(data["certs"])

    citi = employers["citi"]
    # 0080 (7 Dec 2026): the Full Time Analyst posting closed, so Citi offers the Summer Analyst internship, and the
    # button opens its early careers page, which outlasts any one posting
    assert "Its 2027 Full Time Analyst posting for graduates closed" in citi["why"]
    assert citi["offers"] == [{"type": "internship", "name": "Summer Analyst, Bahrain 2027"}]
    assert (citi["url"], citi["cta"]) == ("https://jobs.citi.com/early-career-programs", "programme")
    assert "for third- and fourth-year students" in employers["benefit"]["why"]
    assert employers["zain-bahrain"]["offers"] == [{"type": "graduate", "name": "Generation Z trainee roles"}]
    assert employers["kfh-bahrain"]["why"] == "Ran a summer internship in 2025; check its page for the next one."
    assert employers["kfh-bahrain"]["offers"] == [{"type": "careers", "name": None}]
    assert employers["iga"]["why"] == (
        "iGA has run three batches; the last closed in May 2025. Watch this page for the next."
    )
    assert employers["sgb"]["why"] == (
        "SGB took its first group of Bahraini graduates for three months in September 2026."
    )

    assert certs["tableau"]["name"] == "Salesforce Certified Tableau Desktop Foundations"
    assert "Tableau Data Analyst" in certs["tableau"]["goodFor"]
    assert "later-career goal" in certs["gcp-pde"]["goodFor"]
    assert "3+ years of industry experience" in certs["gcp-pde"]["goodFor"]
    assert certs["cloudera-generalist"]["name"] == "Cloudera Generalist"
    assert certs["udacity-python"]["name"].startswith("Python for Data Science")
    assert "CLF-C02" in certs["aws-ccp"]["name"]

    assert "in Bahrain, the Gulf and worldwide" in data["intro"]
    assert data["checkedOn"] == "1 December 2026"


def test_every_certificate_and_skill_a_guide_names_is_on_the_page() -> None:
    """A guide's certificate with an existingId jumps to that card, and each skillId is one of the page's skills."""
    seed = read("career")
    cert_ids, skill_ids = {c["id"] for c in seed["certs"]}, set(seed["skills"])
    for r in seed["roles"]:
        g = r["guide"]
        assert {c["existingId"] for c in g["certs"] if c["existingId"]} <= cert_ids, r["id"]
        assert {s["skillId"] for s in g["skills"] if s["skillId"]} <= skill_ids, r["id"]


def test_an_editors_save_keeps_every_guide_intact(
    client_for: Clients, admin: User, modules: dict[str, Module], db: Session
) -> None:
    """The Career editor saves the whole document: what it loaded comes back with the guides as they were, after a
    change elsewhere (an employer's text) and after a role's own fields change."""
    load_career(db)
    db.commit()
    c = client_for(admin)
    loaded = c.get(EDIT).json()
    data = copy.deepcopy(loaded["data"])
    data["employers"][0]["why"] = "An editor's own words."
    analyst = next(r for r in data["roles"] if r["id"] == "data-analyst")
    analyst["about"] = "An editor's own about."
    r = c.put(CAREER, json={"version": loaded["version"], "data": data})
    assert r.status_code == 200, r.text
    after = by_id(client_for().get(CAREER).json()["data"]["roles"])
    for rid, guide in researcher().items():
        assert after[rid]["guide"] == guide, rid
    assert after["data-analyst"]["about"] == "An editor's own about."
    assert by_id(c.get(EDIT).json()["data"]["roles"])["data-analyst"]["guide"] == researcher()["data-analyst"]


def test_a_role_without_a_guide_and_a_broken_guide(
    client_for: Clients, admin: User, modules: dict[str, Module], db: Session
) -> None:
    """A role an editor adds has no guide (the tab shows its about only); a guide that breaks the shape is refused."""
    c = client_for(admin)
    d = copy.deepcopy(read("career"))
    new_role = {**{k: v for k, v in d["roles"][0].items() if k != "guide"}, "id": "new-role", "label": "New"}
    d["roles"].append(new_role)
    assert c.put(CAREER, json={"version": 0, "data": d}).status_code == 200
    assert by_id(client_for().get(CAREER).json()["data"]["roles"])["new-role"]["guide"] is None

    bad = copy.deepcopy(d)
    bad["roles"][0]["guide"]["script"][0]["bubbles"] = []
    r = c.put(CAREER, json={"version": 1, "data": bad})
    assert r.status_code == 422, r.text
    assert set(r.json()["error"]["fields"]) == {"data.roles.0.guide.script.0.bubbles"}
