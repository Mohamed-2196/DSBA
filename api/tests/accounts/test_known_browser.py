"""SEC-67 (decision D4): nobody can lock a student out by guessing their password. A browser that signed in to the
account before holds a known-browser cookie and skips the address's back-off, keeping only its per-network limits;
every other browser backs off after ten wrong passwords for the address, with doubling waits. A takeover, a reset
link and a password change make the account's old known-browser cookies count for nothing."""

from __future__ import annotations

import time
import uuid
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine, delete
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import NullPool

from app.core.time import utcnow
from app.models import User
from app.routers import auth as auth_router
from app.routers import me as me_router
from app.services import known_browsers, signin
from tests.accounts.conftest import API, PASSWORD, logout, sign_in_with, sync_csrf

ClientFor = Callable[..., TestClient]
MakeUser = Callable[..., User]
SetOption = Callable[[str, Any], None]
NEW_PASSWORD = "a new long phrase 67"
GUESS = "guess guess guess"


@pytest.fixture(autouse=True)
def from_ip(monkeypatch: pytest.MonkeyPatch) -> None:
    """Requests come from the address in their X-Test-IP header (the test client has none); no header: 192.0.2.1."""

    def ip(request: Any) -> str:
        return str(request.headers.get("x-test-ip", "192.0.2.1"))

    monkeypatch.setattr(auth_router, "client_ip", ip)
    monkeypatch.setattr(me_router, "client_ip", ip)


def _net(i: int) -> dict[str, str]:
    return {"x-test-ip": f"203.0.113.{i}"}


def _try(c: TestClient, email: str, password: str, net: dict[str, str]) -> Any:
    r = c.post(f"{API}/auth/sign-in", json={"email": email, "password": password}, headers=net)
    sync_csrf(c)
    return r


def _spray(client_for: ClientFor, email: str, failures: int = 50, networks: int = 5) -> list[int]:
    """`failures` wrong passwords for `email`, spread over `networks` networks, from browsers that never signed in."""
    attacker = client_for()
    return [_try(attacker, email, GUESS, _net(i % networks)).status_code for i in range(failures)]


def _browser_cookie(r: Any) -> str:
    headers: list[str] = r.headers.get_list("set-cookie")
    return next(h for h in headers if h.startswith("dsba_browser="))


# ── the known browser ────────────────────────────────────────────────────────────────────────


def test_a_known_browser_signs_in_during_an_attack(client_for: ClientFor, make_user: MakeUser) -> None:
    """The review's proof: 50 wrong passwords from 5 networks answered 429 to the owner's right password everywhere."""
    make_user(email="x@example.com", password=PASSWORD)
    owner = client_for()
    assert _try(owner, "x@example.com", PASSWORD, {"x-test-ip": "198.51.100.5"}).status_code == 200

    codes = _spray(client_for, "x@example.com")
    assert set(codes) <= {422, 429}
    assert codes.count(422) == 10  # ten free, then the waits

    assert _try(owner, "x@example.com", PASSWORD, {"x-test-ip": "198.51.100.77"}).status_code == 200
    stranger = _try(client_for(), "x@example.com", PASSWORD, {"x-test-ip": "198.51.100.78"})
    assert stranger.status_code == 429
    assert "continue with Google" in stranger.json()["error"]["message"]


def test_the_cookie(client_for: ClientFor, make_user: MakeUser) -> None:
    user = make_user(email="cookie@example.com", password=PASSWORD)
    r = sign_in_with(client_for(), "cookie@example.com")
    cookie = _browser_cookie(r)
    assert "HttpOnly" in cookie
    assert "SameSite=lax" in cookie
    assert "Path=/" in cookie
    assert "Max-Age=31536000" in cookie  # a year, renewed with every sign-in
    value = cookie.split(";")[0].removeprefix("dsba_browser=")
    assert "cookie" not in value  # nothing of the address
    assert user.id.hex not in value  # nor the account's id: it names nobody on a shared computer


def test_signing_out_forgets_this_account_only(client_for: ClientFor, make_user: MakeUser) -> None:
    """A shared lab computer: whoever signs out on it is no longer known there; the others still are."""
    make_user(email="lab-a@example.com", password=PASSWORD)
    make_user(email="lab-b@example.com", password=PASSWORD)
    lab = client_for()
    assert sign_in_with(lab, "lab-a@example.com").status_code == 200
    assert sign_in_with(lab, "lab-b@example.com").status_code == 200
    assert logout(lab).status_code == 204

    _spray(client_for, "lab-a@example.com")
    _spray(client_for, "lab-b@example.com")
    assert _try(lab, "lab-b@example.com", PASSWORD, _net(99)).status_code == 429
    assert _try(lab, "lab-a@example.com", PASSWORD, _net(99)).status_code == 200
    assert logout(lab).status_code == 204
    assert lab.cookies.get("dsba_browser") is None  # the last account out: no cookie left


def test_a_secure_site_sends_a_secure_cookie(app: FastAPI, make_user: MakeUser, set_option: SetOption) -> None:
    make_user(email="secure@example.com", password=PASSWORD)
    set_option("cookie_secure", True)
    with TestClient(app, base_url="https://testserver") as c:
        c.get(f"{API}/auth/csrf")
        sync_csrf(c)
        assert "Secure" in _browser_cookie(sign_in_with(c, "secure@example.com"))


def test_a_made_up_or_borrowed_cookie_is_unknown(client_for: ClientFor, make_user: MakeUser) -> None:
    make_user(email="target67@example.com", password=PASSWORD)
    make_user(email="other67@example.com", password=PASSWORD)
    borrowed = client_for()
    assert sign_in_with(borrowed, "other67@example.com").status_code == 200  # known to other67, not to target67
    made_up = client_for()
    made_up.cookies.set("dsba_browser", f"{'0' * 32}.{'a' * 64}")

    _spray(client_for, "target67@example.com")
    for c in (borrowed, made_up):
        assert _try(c, "target67@example.com", PASSWORD, _net(99)).status_code == 429


def test_one_browser_knows_several_accounts(client_for: ClientFor, make_user: MakeUser) -> None:
    """A shared laptop: each account that signed in on it is known, the newest five at most."""
    emails = [f"sibling{i}@example.com" for i in range(6)]
    for email in emails:
        make_user(email=email, password=PASSWORD)
    shared = client_for()
    for email in emails:
        assert sign_in_with(shared, email).status_code == 200

    for email in (emails[0], emails[1], emails[5]):
        _spray(client_for, email, failures=12, networks=2)
    assert _try(shared, emails[5], PASSWORD, _net(99)).status_code == 200
    assert _try(shared, emails[1], PASSWORD, _net(99)).status_code == 200  # still one of the newest five
    assert _try(shared, emails[0], PASSWORD, _net(99)).status_code == 429  # pushed out by the five after it


def test_a_known_browser_keeps_its_network_limits(
    client_for: ClientFor, make_user: MakeUser, set_option: SetOption
) -> None:
    make_user(email="mine67@example.com", password=PASSWORD)
    set_option("sign_in_failures_per_address_network_per_hour", 3)
    owner = client_for()
    assert _try(owner, "mine67@example.com", PASSWORD, _net(1)).status_code == 200
    for _ in range(3):
        assert _try(owner, "mine67@example.com", GUESS, _net(1)).status_code == 422
    assert _try(owner, "mine67@example.com", PASSWORD, _net(1)).status_code == 429
    assert _try(owner, "mine67@example.com", PASSWORD, _net(2)).status_code == 200


def test_step_up_from_a_known_browser_during_an_attack(client_for: ClientFor, make_user: MakeUser) -> None:
    """The same rules guard confirming it's you (and changing the password)."""
    student = make_user(email="stepup67@example.com", password=PASSWORD)
    owner = client_for()
    assert sign_in_with(owner, "stepup67@example.com").status_code == 200
    other_session = client_for(student)  # signed in, but this browser never typed the password

    _spray(client_for, "stepup67@example.com")
    assert owner.post(f"{API}/me/step-up", json={"password": PASSWORD}).status_code == 200
    sync_csrf(owner)
    assert other_session.post(f"{API}/me/step-up", json={"password": PASSWORD}).status_code == 429
    change = {"currentPassword": PASSWORD, "newPassword": NEW_PASSWORD}
    assert owner.put(f"{API}/me/password", json=change).status_code == 200


def test_a_copied_cookie_backs_off_like_a_stranger(client_for: ClientFor, make_user: MakeUser) -> None:
    """A lab computer left signed in: whoever copies its cookie gets the same ten free guesses as anyone, then backs
    off from every network, and the owner's own browser at home still signs in (each browser has its own nonce)."""
    make_user(email="copied@example.com", password=PASSWORD)
    lab, home = client_for(), client_for()
    assert sign_in_with(lab, "copied@example.com").status_code == 200
    assert sign_in_with(home, "copied@example.com").status_code == 200
    copy = client_for()
    copy.cookies.set("dsba_browser", lab.cookies["dsba_browser"])

    codes = [_try(copy, "copied@example.com", GUESS, _net(i % 30)).status_code for i in range(300)]
    assert codes.count(422) == 10
    assert codes[10:] == [429] * 290
    assert _try(copy, "copied@example.com", PASSWORD, _net(99)).status_code == 429
    assert _try(home, "copied@example.com", PASSWORD, _net(98)).status_code == 200


def test_a_known_browser_spends_its_own_budget(client_for: ClientFor, make_user: MakeUser) -> None:
    """Ten typos on the owner's own browser use up its budget: then it backs off like everyone (the right password from
    another network, so the per-network limit doesn't stop it first)."""
    make_user(email="typos@example.com", password=PASSWORD)
    owner = client_for()
    assert _try(owner, "typos@example.com", PASSWORD, _net(1)).status_code == 200
    for i in range(10):
        assert _try(owner, "typos@example.com", GUESS, _net(i % 2)).status_code == 422
    assert _try(owner, "typos@example.com", PASSWORD, _net(3)).status_code == 429  # its budget is spent: back-off
    other = client_for()
    assert sign_in_with(other, "typos@example.com").status_code == 429  # the address backs off for strangers too


def test_signing_in_again_gives_a_fresh_budget(client_for: ClientFor, make_user: MakeUser) -> None:
    """The right password renews the cookie with a new nonce: its own ten free typos start again."""
    make_user(email="again@example.com", password=PASSWORD)
    owner = client_for()
    assert _try(owner, "again@example.com", PASSWORD, _net(1)).status_code == 200
    for i in range(9):
        assert _try(owner, "again@example.com", GUESS, _net(10 + i % 3)).status_code == 422
    assert _try(owner, "again@example.com", PASSWORD, _net(20)).status_code == 200
    for i in range(10):
        assert _try(owner, "again@example.com", GUESS, _net(30 + i % 3)).status_code == 422
    assert _try(owner, "again@example.com", GUESS, _net(40)).status_code == 429


def test_an_entry_older_than_a_year_is_refused(
    client_for: ClientFor, make_user: MakeUser, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The time it was made is inside the HMAC, so a copy kept for over a year stops counting, whatever its Max-Age."""
    make_user(email="old67@example.com", password=PASSWORD)
    owner = client_for()
    assert _try(owner, "old67@example.com", PASSWORD, _net(1)).status_code == 200
    _spray(client_for, "old67@example.com")
    later = time.time() + known_browsers.MAX_AGE.total_seconds() + 60
    monkeypatch.setattr(known_browsers, "time", SimpleNamespace(time=lambda: later))
    assert _try(owner, "old67@example.com", PASSWORD, _net(99)).status_code == 429


@pytest.fixture
def own_connections(engine: Engine) -> Iterator[sessionmaker[Session]]:
    separate = create_engine(engine.url.render_as_string(hide_password=False), poolclass=NullPool)
    yield sessionmaker(bind=separate, expire_on_commit=False, autoflush=False)
    separate.dispose()


def test_two_first_sign_ins_at_once_share_one_salt(own_connections: sessionmaker[Session]) -> None:
    """Right after migration 0081 (or a reset) the account has no salt; two browsers signing in at once must not
    each make one, or the later commit voids the earlier browser's cookie."""
    user_id = uuid.uuid4()
    with own_connections() as setup:
        setup.add(User(id=user_id, email="twice67@example.com", preferences={}, created_at=utcnow()))
        setup.commit()
    try:
        with own_connections() as first, own_connections() as second, ThreadPoolExecutor(1) as pool:
            salt = known_browsers._salt(first, first.get_one(User, user_id))
            later = pool.submit(lambda: known_browsers._salt(second, second.get_one(User, user_id)))
            time.sleep(0.3)
            assert not later.done()  # it waits for the first one's row
            first.commit()
            assert later.result(timeout=5) == salt
            second.commit()
    finally:
        with own_connections() as cleanup:
            cleanup.execute(delete(User).where(User.id == user_id))
            cleanup.commit()


# ── unknown browsers back off ───────────────────────────────────────────────────────────────


def _retry_after(r: Any) -> int:
    assert r.status_code == 429, r.text
    return int(r.json()["error"]["retryAfter"])


@pytest.mark.parametrize("email", ["backoff@example.com", "nobody-backoff@example.com"])
def test_unknown_browsers_back_off(
    client_for: ClientFor, make_user: MakeUser, set_option: SetOption, age: Callable[..., None], email: str
) -> None:
    """Free tries, then waits that double up to a cap; an address without an account answers the same (D19)."""
    make_user(email="backoff@example.com", password=PASSWORD)
    set_option("sign_in_free_failures_per_address", 3)
    set_option("sign_in_backoff_seconds", 60)
    set_option("sign_in_backoff_max_seconds", 240)
    c = client_for()
    for i in range(3):
        assert _try(c, email, GUESS, _net(i)).status_code == 422
    for i, wait in enumerate([60, 120, 240, 240]):
        assert wait - 2 <= _retry_after(_try(c, email, GUESS, _net(10 + i))) <= wait
        age(wait - 5)
        assert _retry_after(_try(c, email, GUESS, _net(20 + i))) <= 5
        age(5)
        assert _try(c, email, GUESS, _net(30 + i)).status_code == 422
    age(24 * 3600)  # a day without failures: free again
    for i in range(3):
        assert _try(c, email, GUESS, _net(40 + i)).status_code == 422


def test_the_defaults_allow_about_a_hundred_guesses_a_day(
    client_for: ClientFor, make_user: MakeUser, age: Callable[..., None]
) -> None:
    """NIST SP 800-63B §5.2.2: no more than 100 failed tries before stronger measures. A patient guesser who waits out
    every pause gets at most about 100 a day, whatever networks they use."""
    make_user(email="patient@example.com", password=PASSWORD)
    c = client_for()
    guesses, elapsed = 0, 0
    while elapsed < 24 * 3600:
        r = _try(c, "patient@example.com", GUESS, _net(guesses % 200))
        if r.status_code == 422:
            guesses += 1
            continue
        wait = _retry_after(r)
        age(wait)
        elapsed += wait
    assert 90 <= guesses <= 110


# ── old cookies stop counting ───────────────────────────────────────────────────────────────


def test_a_password_change_retires_other_known_browsers(client_for: ClientFor, make_user: MakeUser) -> None:
    make_user(email="change67@example.com", password=PASSWORD)
    old, mine = client_for(), client_for()
    assert sign_in_with(old, "change67@example.com").status_code == 200
    assert sign_in_with(mine, "change67@example.com").status_code == 200
    change = {"currentPassword": PASSWORD, "newPassword": NEW_PASSWORD}
    assert mine.put(f"{API}/me/password", json=change).status_code == 200

    _spray(client_for, "change67@example.com")
    assert _try(old, "change67@example.com", NEW_PASSWORD, _net(99)).status_code == 429
    assert _try(mine, "change67@example.com", NEW_PASSWORD, _net(99)).status_code == 200


def test_a_reset_link_retires_known_browsers(client_for: ClientFor, make_user: MakeUser, db: Session) -> None:
    student = make_user(email="reset67@example.com", password=PASSWORD)
    old = client_for()
    assert sign_in_with(old, "reset67@example.com").status_code == 200
    admin = make_user(email="admin67@example.com", roles=["admin"])
    token = signin.issue_reset_link(db, admin, student, None).url.split("#token=")[1]
    db.commit()
    fresh = client_for()
    r = fresh.post(f"{API}/auth/password-reset", json={"token": token, "newPassword": NEW_PASSWORD})
    assert r.status_code == 200, r.text
    sync_csrf(fresh)

    _spray(client_for, "reset67@example.com")
    assert _try(old, "reset67@example.com", NEW_PASSWORD, _net(99)).status_code == 429
    assert _try(fresh, "reset67@example.com", NEW_PASSWORD, _net(99)).status_code == 200


def test_ending_other_access_rotates_the_salt(client_for: ClientFor, make_user: MakeUser, db: Session) -> None:
    """A Google takeover ends other access too (signin._take_over): the squatter's known browsers stop counting."""
    student = make_user(email="takeover67@example.com", password=PASSWORD)
    squatter = client_for()
    assert sign_in_with(squatter, "takeover67@example.com").status_code == 200
    db.refresh(student)
    assert student.browser_salt is not None
    signin.end_other_access(db, student)
    db.commit()
    assert student.browser_salt is None

    _spray(client_for, "takeover67@example.com")
    assert _try(squatter, "takeover67@example.com", PASSWORD, _net(99)).status_code == 429
