"""Passwords: hashing, the rules a new one meets, and the limits on sign-in attempts.

- Hashes are argon2id with argon2-cffi's defaults (RFC 9106, low-memory profile), salted per password. A password is
  NFKC-normalised first, so the same password typed on any device matches.
- A new password has PASSWORD_MIN characters or more, isn't one of the 1,000 most common passwords
  (common_passwords.txt), isn't the email address or its first part, and has more than two different characters.
- Checking a password does the same work whether or not the account exists or has a password (a dummy hash stands
  in), and a failure answers the same: nothing tells whether an address has an account.
- Limits (DSBA_SIGN_IN_*, DSBA_SIGN_UPS_*; decision D4), counted in sign_in_attempts under advisory locks, before
  the password is checked: wrong passwords for an address from one network (an IP address, or an IPv6 /64), sign-in
  attempts from one network, and sign-ups from one network per hour and per day. Wrong passwords for an address from
  anywhere make a browser the account doesn't know back off (backoff_wait); a known browser (services/known_browsers.py)
  skips that until its own wrong passwords use up the same free budget, so nobody can lock the owner out (SEC-67) and
  a copied cookie adds at most ten guesses a day per copy. An address is counted by its rate-limit key (name+tag@ and
  Gmail's dots fold together), stored as a keyed hash, the same whether or not it has an account. The rows are swept
  after KEEP_ATTEMPTS."""

from __future__ import annotations

import math
import secrets
import unicodedata
from datetime import datetime, timedelta
from functools import lru_cache
from pathlib import Path

from argon2 import PasswordHasher, profiles
from argon2.exceptions import InvalidHashError, VerificationError
from sqlalchemy import ColumnElement, func, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.core.errors import ApiError, invalid, rate_limited
from app.core.time import utcnow
from app.models import AttemptKind, SignInAttempt
from app.schemas.auth import PASSWORD_MIN
from app.services.identifiers import account_key
from app.services.ratelimit import human_wait, in_ip_bucket, ip_bucket, lock, window_wait

HOUR = timedelta(hours=1)
DAY = timedelta(days=1)
KEEP_ATTEMPTS = timedelta(days=2)  # older rows serve no limit any more: the sweep deletes them
RESET_FAILURES_PER_NETWORK_PER_HOUR = 20
COMMON_PASSWORDS = Path(__file__).with_name("common_passwords.txt")
TOO_MANY = "Too many tries. Try again in {}, or continue with Google."


# ── hashing ─────────────────────────────────────────────────────────────────────────────────


@lru_cache
def hasher() -> PasswordHasher:
    """argon2id. The tests use argon2's cheapest parameters, so hundreds of sign-ins stay fast; every other environment
    uses the defaults."""
    if get_settings().env == "test":
        return PasswordHasher.from_parameters(profiles.CHEAPEST)
    return PasswordHasher()


@lru_cache
def _stand_in() -> str:
    """The hash a password is checked against when the account doesn't exist or has no password: the same work."""
    return hasher().hash(secrets.token_urlsafe(24))


def normalized(password: str) -> str:
    return unicodedata.normalize("NFKC", password)


def hash_password(password: str) -> str:
    return hasher().hash(normalized(password))


def matches(stored: str | None, password: str) -> bool:
    """Whether `password` is the one `stored` hashes. With no stored hash it does the same work and answers False."""
    try:
        ok = hasher().verify(stored or _stand_in(), normalized(password))
    except (VerificationError, InvalidHashError):
        return False
    return ok and stored is not None


# ── rules ───────────────────────────────────────────────────────────────────────────────────


@lru_cache
def common_passwords() -> frozenset[str]:
    lines = COMMON_PASSWORDS.read_text(encoding="utf-8").splitlines()
    return frozenset(line.strip().casefold() for line in lines if line.strip() and not line.startswith("#"))


def _weak(message: str, field: str) -> ApiError:
    return invalid(field, message, code="weak_password")


def check_new(password: str, email: str, field: str = "password") -> None:
    """Raises weak_password (422 on `field`) unless `password` may be a new password for the account `email`."""
    pw = normalized(password)
    folded = pw.casefold()
    if len(pw) < PASSWORD_MIN:
        raise _weak(f"Use at least {PASSWORD_MIN} characters. A few words together are easy to remember.", field)
    if folded in common_passwords() or folded.strip() in common_passwords():
        raise _weak("This is one of the most common passwords. Choose another one.", field)
    local = email.rpartition("@")[0]
    if folded in (email.casefold(), local.casefold()):
        raise _weak("Don't use your email address as your password.", field)
    if len(set(pw)) <= 2:
        raise _weak("Use more than two different characters.", field)


# ── limits ──────────────────────────────────────────────────────────────────────────────────


def _wait(db: Session, where: list[ColumnElement[bool]], limit: int, window: timedelta) -> int:
    return window_wait(db, SignInAttempt.created_at, where, limit=limit, window=window, now=utcnow())


def backoff_wait(db: Session, key: str) -> int:
    """Seconds a browser the account doesn't know waits before its next password for the address `key` (0: none). The
    first DSBA_SIGN_IN_FREE_FAILURES_PER_ADDRESS wrong passwords in a day are free; after each one past them, the wait
    from that failure starts at DSBA_SIGN_IN_BACKOFF_SECONDS and doubles, up to DSBA_SIGN_IN_BACKOFF_MAX_SECONDS. With
    the defaults (10; 1 minute; 16 minutes) a guesser gets about 100 tries a day, as NIST SP 800-63B §5.2.2 asks."""
    s = get_settings()
    now = utcnow()
    row = db.execute(
        select(func.count(), func.max(SignInAttempt.created_at)).where(
            SignInAttempt.kind == AttemptKind.sign_in_failed,
            SignInAttempt.account_key == key,
            SignInAttempt.created_at > now - DAY,
        )
    ).one()
    count: int = row[0]
    newest: datetime | None = row[1]
    over = count - s.sign_in_free_failures_per_address
    if newest is None or over < 0:
        return 0
    pause = min(s.sign_in_backoff_seconds * 2 ** min(over, 30), s.sign_in_backoff_max_seconds)
    left = (newest + timedelta(seconds=pause) - now).total_seconds()
    return max(0, math.ceil(left))


def _known_and_trusted(db: Session, browser: str | None) -> bool:
    """A known browser skips the address's back-off while its own wrong passwords in a day are fewer than the free
    ones everyone gets (OWASP: the device cookie, not the account, goes into lockout)."""
    if browser is None:
        return False
    own = db.scalar(
        select(func.count()).where(
            SignInAttempt.kind == AttemptKind.sign_in_failed,
            SignInAttempt.browser == browser,
            SignInAttempt.created_at > utcnow() - DAY,
        )
    )
    return (own or 0) < get_settings().sign_in_free_failures_per_address


def check_sign_in(db: Session, email: str, ip: str | None, *, browser: str | None) -> None:
    """Before a password is checked for `email` (signing in, confirming it's you, changing it): 429 rate_limited
    when this network tried too often or too many wrong passwords for the address, or, for a browser the account
    doesn't know (`browser` None, as for every address without an account) or a known one that used up its own
    budget, while it backs off. Takes the locks the attempt's row is then added under (record())."""
    s = get_settings()
    key = account_key(email)
    lock(db, f"sign-in:{key}")
    lock(db, f"sign-in-ip:{ip_bucket(ip)}")
    failed = SignInAttempt.kind == AttemptKind.sign_in_failed
    from_here = in_ip_bucket(SignInAttempt.ip, ip)
    tried = SignInAttempt.kind.in_([AttemptKind.sign_in, AttemptKind.sign_in_failed])
    wait = max(
        _wait(db, [tried, from_here], s.sign_ins_per_network_per_hour, HOUR),
        _wait(
            db,
            [failed, SignInAttempt.account_key == key, from_here],
            s.sign_in_failures_per_address_network_per_hour,
            HOUR,
        ),
        0 if _known_and_trusted(db, browser) else backoff_wait(db, key),
    )
    if wait:
        raise rate_limited(wait, TOO_MANY.format(human_wait(wait)))


def check_sign_up(db: Session, ip: str | None) -> None:
    """Before a sign-up: 429 rate_limited when this network signed up (or tried to) too often."""
    s = get_settings()
    lock(db, f"sign-up-ip:{ip_bucket(ip)}")
    where = [SignInAttempt.kind == AttemptKind.sign_up, in_ip_bucket(SignInAttempt.ip, ip)]
    wait = max(
        _wait(db, where, s.sign_ups_per_network_per_hour, HOUR),
        _wait(db, where, s.sign_ups_per_network_per_day, DAY),
    )
    if wait:
        raise rate_limited(wait, f"Too many new accounts from this network. Try again in {human_wait(wait)}.")


def check_reset(db: Session, ip: str | None) -> None:
    """Before a reset link is tried: 429 rate_limited after many links that didn't work from this network."""
    lock(db, f"reset-ip:{ip_bucket(ip)}")
    where = [SignInAttempt.kind == AttemptKind.reset_failed, in_ip_bucket(SignInAttempt.ip, ip)]
    wait = _wait(db, where, RESET_FAILURES_PER_NETWORK_PER_HOUR, HOUR)
    if wait:
        raise rate_limited(wait, f"Too many tries. Try again in {human_wait(wait)}.")


def record(db: Session, kind: AttemptKind, email: str | None, ip: str | None, browser: str | None = None) -> None:
    """Adds an attempt for the limits to count (the caller commits). `browser`: a known browser's id, on its own wrong
    passwords."""
    key = account_key(email) if email else None
    db.add(SignInAttempt(kind=kind, account_key=key, ip=ip, browser=browser, created_at=utcnow()))
