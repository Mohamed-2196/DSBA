"""Signed-in browsers. The session cookie holds a random token; its row only holds the token's SHA-256.

Sign-in always makes a new session (the browser's previous one is revoked); core.security's CSRF middleware gives
the browser the CSRF cookie bound to it, and a fresh one when the session cookie is cleared. A user keeps at most
MAX_LIVE sessions (security review finding 16).

Step-up (decision D2): adding a password to an account that signs in with Google, linking Google, deleting the account
and the admin-only changes need a session that started less than STEP_UP_WINDOW ago: a sign-in (with a password or
with Google), or a renewal after the account's password (POST /me/step-up). A session alone, however old, is not
enough."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta

from fastapi import Request, Response
from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.orm import Session

from app.config import get_settings
from app.core.errors import ApiError, unauthenticated
from app.core.security import client_ip, hash_token, new_token, set_session_cookie
from app.core.time import utcnow
from app.models import PushSubscription, User, UserSession
from app.schemas.auth import SessionInfo
from app.services import known_browsers

USER_AGENT_MAX = 300
MAX_LIVE = 20  # live sessions per user; the least recently used ones beyond that are revoked
RETENTION = timedelta(days=30)  # ended sessions are kept this long (who signed in from where), as `cli sweep` does
STEP_UP_WINDOW = timedelta(minutes=10)


def create(db: Session, user: User, request: Request, response: Response) -> UserSession:
    """A new session for `user`, with the cookie set on `response`. The caller commits."""
    now = utcnow()
    token = new_token()
    sess = UserSession(
        id=uuid.uuid4(),
        user_id=user.id,
        token_hash=hash_token(token),
        created_at=now,
        last_seen_at=now,
        expires_at=now + timedelta(days=get_settings().session_days),
        ip=client_ip(request),
        user_agent=user_agent(request),
    )
    db.add(sess)
    set_session_cookie(response, token, sess.expires_at)
    return sess


def renew(db: Session, user: User, current: UserSession | None, request: Request, response: Response) -> UserSession:
    """Replaces this browser's session with a new one (sign-in, step-up): revokes the old row, creates the new one,
    tidies up, keeps the user under MAX_LIVE sessions and makes the browser known to the account
    (known_browsers.remember). The caller commits.

    The same person's browser keeps its notifications (web push, tied to the session): they move to the new session,
    as the page doesn't reload after a step-up to subscribe again. Signed in as someone else, they stay with the old
    session and stop, so nobody gets another person's pushes."""
    if current is not None:
        revoke(current)
    db.flush()
    purge(db, user.id, utcnow())
    sess = create(db, user, request, response)
    db.flush()
    if current is not None and current.user_id == user.id:
        db.execute(
            update(PushSubscription)
            .where(PushSubscription.session_id == current.id, PushSubscription.user_id == user.id)
            .values(session_id=sess.id)
        )
    cap(db, user.id)
    known_browsers.remember(db, user, request, response)
    return sess


def user_agent(request: Request) -> str | None:
    raw = request.headers.get("user-agent", "")
    cleaned = "".join(ch for ch in raw if ch.isprintable())[:USER_AGENT_MAX].strip()
    return cleaned or None


def revoke(sess: UserSession) -> None:
    if sess.revoked_at is None:
        sess.revoked_at = utcnow()


def revoke_others(db: Session, user_id: uuid.UUID, keep: UserSession | None) -> int:
    """Signs the user out everywhere except `keep` (after a change to how they sign in). -> sessions revoked."""
    others = [s for s in live(db, user_id) if keep is None or s.id != keep.id]
    for other in others:
        revoke(other)
    return len(others)


def cap(db: Session, user_id: uuid.UUID) -> None:
    """Revokes the least recently used live sessions beyond MAX_LIVE (call after flushing a new one)."""
    for old in live(db, user_id)[MAX_LIVE:]:
        revoke(old)


def purge(db: Session, user_id: uuid.UUID, now: datetime) -> None:
    """Deletes the user's sessions that ended (expired or revoked) more than RETENTION ago."""
    ended = now - RETENTION
    db.execute(
        delete(UserSession).where(
            UserSession.user_id == user_id,
            or_(UserSession.expires_at < ended, UserSession.revoked_at < ended),
        )
    )


def live(db: Session, user_id: uuid.UUID) -> list[UserSession]:
    """The user's sessions that still work, most recently used first."""
    now = utcnow()
    q = (
        select(UserSession)
        .where(UserSession.user_id == user_id, UserSession.revoked_at.is_(None), UserSession.expires_at > now)
        .order_by(func.coalesce(UserSession.last_seen_at, UserSession.created_at).desc(), UserSession.id)
    )
    return list(db.scalars(q))


def lock_account(db: Session, user_id: uuid.UUID) -> None:
    """Takes the account's row lock until the transaction ends. Whatever makes access that outlives a session (a
    calendar or widget link, an AI app) and whatever ends it (signin.end_other_access) take it first, so the two
    never interleave (SEC-66).

    Lock order: this comes before the account's reset links (password_resets). A takeover, using a reset link and
    making one all take it first; one that locked a link and then waited here could deadlock with one that holds
    this and waits for the link (COM-307)."""
    db.execute(select(User.id).where(User.id == user_id).with_for_update())


def hold_live(db: Session, user: User, sess: UserSession | None) -> None:
    """Before making access that outlives this session: takes the account's lock, then checks again that this
    request's session still works. A request that was signed in when it started can't make a link after a sign-out
    everywhere that finished meanwhile (SEC-66). Errors: unauthenticated (401)."""
    lock_account(db, user.id)
    still = sess is not None and db.scalar(
        select(UserSession.id).where(
            UserSession.id == sess.id,
            UserSession.user_id == user.id,
            UserSession.revoked_at.is_(None),
            UserSession.expires_at > utcnow(),
        )
    )
    if not still:
        raise unauthenticated()


def step_up_left(sess: UserSession | None) -> int:
    """Seconds this session may still make the changes that need a recent confirmation (0: none)."""
    if sess is None:
        return 0
    left = sess.created_at + STEP_UP_WINDOW - utcnow()
    return max(0, int(left.total_seconds()))


def require_step_up(sess: UserSession | None) -> None:
    """403 step_up_required unless this session started less than STEP_UP_WINDOW ago (decision D2)."""
    if step_up_left(sess) <= 0:
        raise ApiError(
            403,
            "step_up_required",
            "For your security, confirm it's you first: enter your password, or continue with Google.",
        )


def info(sess: UserSession, current: UserSession | None) -> SessionInfo:
    return SessionInfo(
        id=sess.id,
        created_at=sess.created_at,
        last_seen_at=sess.last_seen_at,
        user_agent=sess.user_agent,
        ip=str(sess.ip) if sess.ip is not None else None,
        current=current is not None and sess.id == current.id,
    )
