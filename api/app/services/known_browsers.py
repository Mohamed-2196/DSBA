"""Known browsers (SEC-67, decision D4): OWASP's device-cookie pattern, so wrong passwords from elsewhere never lock
the owner out.

Every sign-in (password, Google, a reset link, confirming it's you) and every password change gives the browser a
cookie that says it signed in to the account: a tag for the account (a keyed hash of its id, so the cookie names
nobody), a random nonce of this browser's own, when it was made, and an HMAC of the id, the account's salt
(users.browser_salt), the nonce and that time, all under the server's secret. A browser holding a valid one (made
within MAX_AGE) skips the address's back-off (services/passwords.py) and keeps its per-network limits, until it has
had as many wrong passwords of its own in a day as everyone gets free (its failures are counted by browser_id(), on
sign_in_attempts.browser): then it backs off like any other. So a copied cookie (a lab computer left signed in) adds
at most ten guesses a day per copy, on top of the address's, and can't lock out the owner's other browsers, which have
nonces of their own.

One cookie holds the newest MAX_ACCOUNTS accounts signed in on that browser, for a shared laptop. It is HttpOnly,
SameSite=Lax and Secure behind HTTPS, and lasts MAX_AGE from the last sign-in. Signing out on the browser takes that
account out of it (forget()). A session that only expired leaves the entry there until a password change, a reset
link or a takeover, or for a year from when it was made (checked on the server, so a copy expires too); with its own
failure budget, a copy of it adds at most ten guesses a day.

signin.end_other_access (a takeover, a reset link, a password change) clears the salt, so every cookie made before
counts for nothing; the next sign-in makes a new salt (atomically: two first sign-ins at once share one)."""

from __future__ import annotations

import hashlib
import hmac
import secrets
import time
import uuid
from datetime import timedelta
from typing import NamedTuple

from fastapi import Request, Response
from sqlalchemy import func, update
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import set_committed_value

from app.config import get_settings
from app.models import User

MAX_ACCOUNTS = 5
MAX_AGE = timedelta(days=365)
_JOIN = "~"  # between accounts
_SPLIT = "."  # between an account's tag, the browser's nonce, when it was made and the HMAC


class _Entry(NamedTuple):
    tag: str
    nonce: str
    made: str  # Unix seconds
    mac: str


def _hmac(message: str) -> str:
    key = get_settings().secret_key.get_secret_value().encode()
    return hmac.new(key, message.encode(), hashlib.sha256).hexdigest()


def _tag(user_id: uuid.UUID) -> str:
    """Which account an entry is for, without saying whose it is (the cookie outlives signing in on a shared
    computer)."""
    return _hmac(f"known-browser-account:{user_id.hex}")[:32]


def _mac(user_id: uuid.UUID, salt: str, nonce: str, made: str) -> str:
    return _hmac(f"known-browser:{user_id.hex}:{salt}:{nonce}:{made}")


def _fresh(made: str) -> bool:
    return made.isdigit() and 0 <= time.time() - int(made) <= MAX_AGE.total_seconds()


def _entries(raw: str | None) -> list[_Entry]:
    """The entries in a cookie's value, newest first; anything malformed is left out."""
    entries = []
    for part in (raw or "").split(_JOIN)[:MAX_ACCOUNTS]:
        bits = part.split(_SPLIT)
        if len(bits) == 4 and all(bits):
            entries.append(_Entry(*bits))
    return entries


def browser_id(user: User | None, raw: str | None) -> str | None:
    """This browser's id for `user` when the cookie's value `raw` says it signed in to the account since its salt last
    changed, else None (every address without an account). The id is a keyed hash of the browser's nonce: what
    sign_in_attempts.browser holds."""
    if user is None or user.browser_salt is None:
        return None
    tag = _tag(user.id)
    for entry in _entries(raw):
        want = _mac(user.id, user.browser_salt, entry.nonce, entry.made)
        if entry.tag == tag and hmac.compare_digest(entry.mac, want) and _fresh(entry.made):
            return _hmac(f"known-browser-id:{entry.nonce}")[:32]
    return None


def cookie(request: Request) -> str | None:
    """The request's known-browser cookie, for browser_id()."""
    return request.cookies.get(get_settings().browser_cookie)


def _salt(db: Session, user: User) -> str:
    """The account's salt, made now when it has none. In one statement, so two first sign-ins at once share one salt
    instead of the later one voiding the earlier one's cookie."""
    db.flush()  # a salt end_other_access cleared in this transaction is cleared in the row first
    salt = db.scalar(
        update(User)
        .where(User.id == user.id)
        .values(browser_salt=func.coalesce(User.browser_salt, secrets.token_hex(16)))
        .returning(User.browser_salt)
        .execution_options(synchronize_session=False)
    )
    if salt is None:
        raise RuntimeError(f"user {user.id} is gone")
    set_committed_value(user, "browser_salt", salt)
    return salt


def remember(db: Session, user: User, request: Request, response: Response) -> None:
    """Marks this browser as known to `user`, with a new nonce (a fresh budget of its own: the password was just
    right), keeping the other accounts it knows, newest first. The caller commits."""
    nonce, made = secrets.token_hex(16), str(int(time.time()))
    tag = _tag(user.id)
    others = [entry for entry in _entries(cookie(request)) if entry.tag != tag]
    entry = _Entry(tag, nonce, made, _mac(user.id, _salt(db, user), nonce, made))
    _set(response, [entry, *others][:MAX_ACCOUNTS])


def forget(user_id: uuid.UUID, request: Request, response: Response) -> None:
    """Signing out on this browser: it is no longer known to that account (a shared computer), still to the others."""
    tag = _tag(user_id)
    entries = _entries(cookie(request))
    if any(entry.tag == tag for entry in entries):
        _set(response, [entry for entry in entries if entry.tag != tag])


def _set(response: Response, entries: list[_Entry]) -> None:
    s = get_settings()
    if not entries:
        response.delete_cookie(
            s.browser_cookie, path="/", domain=s.cookie_domain, secure=s.cookie_secure, httponly=True, samesite="lax"
        )
        return
    response.set_cookie(
        s.browser_cookie,
        _JOIN.join(_SPLIT.join(entry) for entry in entries),
        max_age=int(MAX_AGE.total_seconds()),
        httponly=True,
        secure=s.cookie_secure,
        samesite="lax",
        domain=s.cookie_domain,
        path="/",
    )


def forget_all(user: User) -> None:
    """Every known-browser cookie of the account stops counting. The caller commits."""
    user.browser_salt = None
