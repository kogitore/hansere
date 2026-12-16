import secrets
from datetime import UTC, datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.auth import _token_hash
from app.errors import DomainError, NotFoundError
from app.models import tables
from app.schemas import ApiToken, ApiTokenCreate, ApiTokenCreated, Page
from app.services.pagination import page, paginate_scalars
from app.services.transactions import write_transaction

_MAX_READABLE_EXPIRES_AT = datetime.max.replace(tzinfo=UTC) - timedelta(hours=14)


def _item(row: tables.ApiToken) -> ApiToken:
    return ApiToken(
        id=row.id,
        prefix=row.token_prefix,
        label=row.label,
        can_read=row.can_read,
        can_write=row.can_write,
        expires_at=row.expires_at,
        revoked_at=row.revoked_at,
    )


def create_api_token(
    session: Session,
    user: tables.User,
    payload: ApiTokenCreate,
) -> ApiTokenCreated:
    if payload.expires_at.tzinfo is None:
        payload = payload.model_copy(update={"expires_at": payload.expires_at.replace(tzinfo=UTC)})
    try:
        utc_expires_at = payload.expires_at.astimezone(UTC)
    except (OverflowError, ValueError):
        utc_expires_at = None
    if utc_expires_at is None or utc_expires_at > _MAX_READABLE_EXPIRES_AT:
        raise DomainError(422, "invalid_expires_at", "expires_at must be in the future")
    if payload.expires_at <= datetime.now(UTC):
        raise DomainError(422, "invalid_expires_at", "expires_at must be in the future")
    plaintext = secrets.token_urlsafe(32)
    row = tables.ApiToken(
        user_id=user.id,
        token_hash=_token_hash(plaintext),
        token_prefix=plaintext[:8],
        label=payload.label,
        can_read=True,
        can_write=payload.can_write,
        expires_at=payload.expires_at,
    )
    with write_transaction(session):
        session.add(row)
        session.flush()
    return ApiTokenCreated(
        id=row.id,
        token=plaintext,
        prefix=row.token_prefix,
        label=row.label,
        can_read=row.can_read,
        can_write=row.can_write,
        expires_at=row.expires_at,
        revoked_at=row.revoked_at,
    )


def list_api_tokens(
    session: Session,
    user: tables.User,
    limit: int,
    offset: int,
) -> Page[ApiToken]:
    statement = select(tables.ApiToken).where(tables.ApiToken.user_id == user.id)
    rows, total = paginate_scalars(
        session,
        statement,
        limit=limit,
        offset=offset,
        order_by=(tables.ApiToken.id,),
    )
    return page([_item(row) for row in rows], total, limit=limit, offset=offset)


def revoke_api_token(session: Session, user: tables.User, token_id: int) -> None:
    now = datetime.now(UTC)
    with write_transaction(session):
        updated = session.scalar(
            update(tables.ApiToken)
            .where(
                tables.ApiToken.id == token_id,
                tables.ApiToken.user_id == user.id,
                tables.ApiToken.revoked_at.is_(None),
            )
            .values(revoked_at=now)
            .returning(tables.ApiToken.id)
        )
        if updated is not None:
            return
        found = session.scalar(
            select(tables.ApiToken.id).where(
                tables.ApiToken.id == token_id,
                tables.ApiToken.user_id == user.id,
            )
        )
        if found is None:
            raise NotFoundError("API token not found")
