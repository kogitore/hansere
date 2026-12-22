import json
from typing import Annotated

from fastapi import APIRouter, Depends, Request, Security
from sqlalchemy.orm import Session

from app.api.params import Limit, Offset
from app.api.responses import ERROR_401, ERROR_403, ERROR_404, ERROR_409, ERROR_422
from app.auth import _is_guest_token, current_user, session_cookie
from app.db import get_session
from app.errors import DomainError, ForbiddenError
from app.models import tables
from app.schemas import Page, SupplierPublicKey, SupplierPublicKeyCreate
from app.services.supplier_public_keys import (
    MAX_BODY_BYTES,
    confirm_supplier_public_key,
    create_supplier_public_key,
    json_pairs,
    list_supplier_public_keys,
    require_visible_supplier,
    revoke_supplier_public_key,
    text_too_large,
)

_DECODE_ERRORS = (
    json.JSONDecodeError,
    UnicodeDecodeError,
    ValueError,
    RecursionError,
    OverflowError,
)

router = APIRouter(prefix="/suppliers", tags=["public-keys"])

_CREATE_OPENAPI = {
    "requestBody": {
        "required": True,
        "content": {
            "application/json": {"schema": SupplierPublicKeyCreate.model_json_schema()},
        },
    }
}


def refuse_demo_guest(token: str | None) -> None:
    if _is_guest_token(token):
        raise ForbiddenError("Demo accounts cannot change keys")


@router.get(
    "/{supplier_id}/public-keys",
    operation_id="list_supplier_public_keys",
    response_model=Page[SupplierPublicKey],
    responses={**ERROR_401, **ERROR_404},
)
def list_supplier_public_keys_route(
    supplier_id: int,
    user: Annotated[tables.User, Depends(current_user)],
    limit: Limit = 20,
    offset: Offset = 0,
    session: Session = Depends(get_session),
) -> Page[SupplierPublicKey]:
    return list_supplier_public_keys(session, user, supplier_id, limit, offset)


@router.post(
    "/{supplier_id}/public-keys",
    operation_id="create_supplier_public_key",
    response_model=SupplierPublicKey,
    status_code=201,
    responses={**ERROR_401, **ERROR_403, **ERROR_404, **ERROR_409, **ERROR_422},
    openapi_extra=_CREATE_OPENAPI,
)
async def create_supplier_public_key_route(
    supplier_id: int,
    request: Request,
    user: Annotated[tables.User, Depends(current_user)],
    token: Annotated[str | None, Security(session_cookie)],
    session: Session = Depends(get_session),
) -> SupplierPublicKey:
    refuse_demo_guest(token)
    require_visible_supplier(session, user, supplier_id)
    raw = bytearray(MAX_BODY_BYTES)
    view = memoryview(raw)
    filled = 0
    async for chunk in request.stream():
        end = filled + len(chunk)
        if end > MAX_BODY_BYTES:
            raise DomainError(422, "invalid_public_key", "The public key is too large")
        view[filled:end] = chunk
        filled = end
    body = bytes(view[:filled])
    try:
        if body.startswith(b"\xef\xbb\xbf"):
            decoded = body.decode("utf-8-sig")
        else:
            decoded = body.decode("utf-8")
        payload = json.loads(decoded, object_pairs_hook=json_pairs)
    except _DECODE_ERRORS:
        raise DomainError(422, "invalid_public_key", "The request is invalid") from None
    if text_too_large(payload):
        raise DomainError(422, "invalid_public_key", "The public key is too large")
    return create_supplier_public_key(session, user, supplier_id, payload)


@router.post(
    "/{supplier_id}/public-keys/{key_id}/confirm",
    operation_id="confirm_supplier_public_key",
    response_model=SupplierPublicKey,
    responses={**ERROR_401, **ERROR_403, **ERROR_404, **ERROR_409, **ERROR_422},
)
def confirm_supplier_public_key_route(
    supplier_id: int,
    key_id: int,
    user: Annotated[tables.User, Depends(current_user)],
    token: Annotated[str | None, Security(session_cookie)],
    session: Session = Depends(get_session),
) -> SupplierPublicKey:
    refuse_demo_guest(token)
    return confirm_supplier_public_key(session, user, supplier_id, key_id)


@router.post(
    "/{supplier_id}/public-keys/{key_id}/revoke",
    operation_id="revoke_supplier_public_key",
    response_model=SupplierPublicKey,
    responses={**ERROR_401, **ERROR_403, **ERROR_404, **ERROR_409},
)
def revoke_supplier_public_key_route(
    supplier_id: int,
    key_id: int,
    user: Annotated[tables.User, Depends(current_user)],
    token: Annotated[str | None, Security(session_cookie)],
    session: Session = Depends(get_session),
) -> SupplierPublicKey:
    refuse_demo_guest(token)
    return revoke_supplier_public_key(session, user, supplier_id, key_id)
