"""Known browsers (SEC-67, decision D4): OWASP's device-cookie pattern, so wrong passwords from elsewhere never lock
the owner out.

Every sign-in (password, Google, a reset link, confirming it's you) and every password change gives the browser a
cookie that says it signed in to the account: a tag for the account (a keyed hash of its id, so the cookie names
nobody) and an HMAC of its id with the account's salt (users.browser_salt), both under the server's secret. A
browser holding one for the account skips the address's back-off (services/passwords.py) and keeps only its
per-network limits. One cookie holds the newest MAX_ACCOUNTS accounts signed in on that browser, for a shared laptop.
It is HttpOnly, SameSite=Lax and Secure behind HTTPS, and lasts MAX_AGE from the last sign-in. Signing out on the
browser takes that account out of it (forget()): a shared lab computer doesn't stay known to everyone who used it.

signin.end_other_access (a takeover, a reset link, a password change) clears the salt, so every cookie made before
counts for nothing; the next sign-in makes a new salt."""

from __future__ import annotations

import hashlib
import hmac
import secrets
import uuid
from datetime import timedelta

from fastapi import Request, Response

from app.config import get_settings
from app.models import User

MAX_ACCOUNTS = 5
MAX_AGE = timedelta(days=365)
_JOIN = "~"  # between accounts
_SPLIT = "."  # between an account's tag and its HMAC


def _hmac(message: str) -> str:
    key = get_settings().secret_key.get_secret_value().encode()
    return hmac.new(key, message.encode(), hashlib.sha256).hexdigest()


def _tag(user_id: uuid.UUID) -> str:
    """Which account a pair is for, without saying whose it is (the cookie outlives signing in on a shared computer)."""
    return _hmac(f"known-browser-account:{user_id.hex}")[:32]


def _mac(user: User, salt: str) -> str:
    return _hmac(f"known-browser:{user.id.hex}:{salt}")


def _entries(raw: str | None) -> list[tuple[str, str]]:
    """The (account tag, HMAC) pairs in a cookie's value, newest first; anything malformed is left out."""
    pairs = []
    for part in (raw or "").split(_JOIN)[:MAX_ACCOUNTS]:
        uid, _, mac = part.partition(_SPLIT)
        if uid and mac:
            pairs.append((uid, mac))
    return pairs


def is_known(user: User | None, raw: str | None) -> bool:
    """Whether the cookie's value `raw` says this browser signed in to `user` since its salt last changed."""
    if user is None or user.browser_salt is None:
        return False
    want = _mac(user, user.browser_salt)
    tag = _tag(user.id)
    return any(t == tag and hmac.compare_digest(mac, want) for t, mac in _entries(raw))


def cookie(request: Request) -> str | None:
    """The request's known-browser cookie, for is_known()."""
    return request.cookies.get(get_settings().browser_cookie)


def remember(user: User, request: Request, response: Response) -> None:
    """Marks this browser as known to `user` (making the account's salt when it has none), keeping the other accounts
    it knows, newest first. The caller commits."""
    if user.browser_salt is None:
        user.browser_salt = secrets.token_hex(16)
    tag = _tag(user.id)
    others = [pair for pair in _entries(cookie(request)) if pair[0] != tag]
    _set(response, [(tag, _mac(user, user.browser_salt)), *others][:MAX_ACCOUNTS])


def forget(user_id: uuid.UUID, request: Request, response: Response) -> None:
    """Signing out on this browser: it is no longer known to that account (a shared computer), still to the others."""
    tag = _tag(user_id)
    pairs = _entries(cookie(request))
    if any(t == tag for t, _ in pairs):
        _set(response, [pair for pair in pairs if pair[0] != tag])


def _set(response: Response, pairs: list[tuple[str, str]]) -> None:
    s = get_settings()
    if not pairs:
        response.delete_cookie(
            s.browser_cookie, path="/", domain=s.cookie_domain, secure=s.cookie_secure, httponly=True, samesite="lax"
        )
        return
    response.set_cookie(
        s.browser_cookie,
        _JOIN.join(f"{tag}{_SPLIT}{mac}" for tag, mac in pairs),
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
