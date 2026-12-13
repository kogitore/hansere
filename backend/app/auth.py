import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from typing import Annotated

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from fastapi import Depends, Response, Security
from fastapi.security import APIKeyCookie
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.db import get_session
from app.errors import DomainError, ForbiddenError, NotFoundError, UnauthorizedError
from app.login_limit import LoginLimiter
from app.models import tables
from app.schemas import AuthOptions, CurrentUser, DemoAccount, DemoAccountOption, LoginRequest
from app.services.transactions import write_transaction

_COOKIE = "hansere_session"
_COOKIE_MAX_AGE = 43200
_SESSION_TTL = timedelta(hours=12)
_INVALID_CREDENTIALS = "Invalid username or password"
_GUEST_PREFIX = "demo."

session_cookie = APIKeyCookie(
    name=_COOKIE,
    scheme_name="sessionCookie",
    auto_error=False,
)

_hasher = PasswordHasher()
_DUMMY_HASH = _hasher.hash("hansere-unknown-user")


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def _password_matches(password_hash: str, password: str) -> bool:
    try:
        return bool(_hasher.verify(password_hash, password))
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _is_guest_token(token: str | None) -> bool:
    return token is not None and token.startswith(_GUEST_PREFIX)


def _invalid_credentials() -> DomainError:
    return DomainError(401, "invalid_credentials", _INVALID_CREDENTIALS)


def _too_many_attempts() -> DomainError:
    return DomainError(429, "too_many_attempts", "Too many failed logins. Try again later.")


def _user_out(user: tables.User, *, is_guest: bool) -> CurrentUser:
    supplier = user.supplier
    return CurrentUser(
        id=user.id,
        username=user.username,
        display_name=user.display_name,
        role=user.role,
        supplier_id=user.supplier_id,
        supplier_name=None if supplier is None else supplier.name,
        is_guest=is_guest,
    )


def current_user(
    token: Annotated[str | None, Security(session_cookie)],
    session: Annotated[Session, Depends(get_session)],
) -> tables.User:
    if not token:
        raise UnauthorizedError()
    row = session.scalar(
        select(tables.UserSession)
        .where(tables.UserSession.token_hash == _token_hash(token))
        .options(joinedload(tables.UserSession.user).joinedload(tables.User.supplier))
    )
    if row is None:
        raise UnauthorizedError()
    expires_at = row.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=UTC)
    if expires_at <= datetime.now(UTC):
        with write_transaction(session):
            session.delete(row)
        raise UnauthorizedError()
    if not row.user.is_active:
        raise UnauthorizedError()
    return row.user


def require_core(user: Annotated[tables.User, Depends(current_user)]) -> tables.User:
    if user.role != "core":
        raise ForbiddenError()
    return user


def _start_session(
    session: Session, user: tables.User, response: Response, *, secure: bool, prefix: str
) -> None:
    token = prefix + secrets.token_urlsafe(32)
    now = datetime.now(UTC)
    with write_transaction(session):
        session.add(
            tables.UserSession(
                user=user,
                token_hash=_token_hash(token),
                created_at=now,
                expires_at=now + _SESSION_TTL,
            )
        )
        session.flush()
    response.set_cookie(
        key=_COOKIE,
        value=token,
        max_age=_COOKIE_MAX_AGE,
        path="/",
        secure=secure,
        httponly=True,
        samesite="lax",
    )


def login(
    session: Session,
    payload: LoginRequest,
    response: Response,
    *,
    secure: bool,
    limiter: LoginLimiter,
    host: str,
) -> CurrentUser:
    keys = limiter.keys(host, payload.username)
    retry_after = limiter.blocked(keys)
    if retry_after is not None:
        raise _too_many_attempts()
    user = session.scalar(
        select(tables.User)
        .where(tables.User.username == payload.username)
        .options(joinedload(tables.User.supplier))
    )
    if user is None:
        _password_matches(_DUMMY_HASH, payload.password)
        password_ok = False
    else:
        password_ok = _password_matches(user.password_hash, payload.password) and user.is_active
    if user is None or not password_ok:
        limiter.fail(keys)
        raise _invalid_credentials()
    limiter.clear(keys[1])
    _start_session(session, user, response, secure=secure, prefix="")
    return _user_out(user, is_guest=False)


def _demo_users(session: Session) -> list[tables.User]:
    order = [account.value for account in DemoAccount]
    rows = session.scalars(
        select(tables.User)
        .where(tables.User.username.in_(order), tables.User.is_active.is_(True))
        .options(joinedload(tables.User.supplier))
    ).all()
    return sorted(rows, key=lambda row: order.index(row.username))


def auth_options(session: Session, *, demo_login: bool) -> AuthOptions:
    if not demo_login:
        return AuthOptions(demo_accounts=[])
    return AuthOptions(
        demo_accounts=[
            DemoAccountOption(
                account=DemoAccount(row.username),
                role=row.role,
                display_name=row.display_name,
                supplier_name=None if row.supplier is None else row.supplier.name,
            )
            for row in _demo_users(session)
        ]
    )


def _guest_session(session: Session, token: str | None) -> tables.UserSession | None:
    if token is None or not _is_guest_token(token):
        return None
    return session.scalar(
        select(tables.UserSession)
        .where(tables.UserSession.token_hash == _token_hash(token))
        .options(joinedload(tables.UserSession.user).joinedload(tables.User.supplier))
    )


def _holds(row: tables.UserSession, account: DemoAccount) -> bool:
    expires_at = row.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=UTC)
    return (
        expires_at > datetime.now(UTC) and row.user.is_active and row.user.username == account.value
    )


def demo_login(
    session: Session,
    account: DemoAccount,
    response: Response,
    *,
    secure: bool,
    token: str | None,
    limiter: LoginLimiter,
    host: str,
) -> CurrentUser:
    held = _guest_session(session, token)
    if held is not None and _holds(held, account):
        return _user_out(held.user, is_guest=True)
    demo_keys = limiter.demo_keys(host)
    retry_after = limiter.blocked(demo_keys)
    if retry_after is not None:
        raise _too_many_attempts()
    user = session.scalar(
        select(tables.User)
        .where(tables.User.username == account.value, tables.User.is_active.is_(True))
        .options(joinedload(tables.User.supplier))
    )
    if user is None:
        raise NotFoundError("Demo account not found")
    if held is not None:
        with write_transaction(session):
            session.delete(held)
    _start_session(session, user, response, secure=secure, prefix=_GUEST_PREFIX)
    limiter.fail(demo_keys)
    return _user_out(user, is_guest=True)


def logout(session: Session, token: str | None, response: Response, *, secure: bool) -> None:
    if token:
        row = session.scalar(
            select(tables.UserSession).where(tables.UserSession.token_hash == _token_hash(token))
        )
        if row is not None:
            with write_transaction(session):
                session.delete(row)
    response.delete_cookie(_COOKIE, path="/", samesite="lax", secure=secure)


def get_current_user(user: tables.User, token: str | None) -> CurrentUser:
    return _user_out(user, is_guest=_is_guest_token(token))
