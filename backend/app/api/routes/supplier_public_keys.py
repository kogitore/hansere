import json
from typing import Annotated

from fastapi import APIRouter, Depends, Request, Security
from sqlalchemy.orm import Session
from starlette.requests import ClientDisconnect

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


def _larger_public_key_buffer(buf: bytearray, filled: int, needed: int) -> bytearray:
    grown = bytearray(min(MAX_BODY_BYTES, max(needed, len(buf) * 2)))
    target = memoryview(grown)
    source = memoryview(buf)
    target[:filled] = source[:filled]
    del target
    del source
    return grown


def _text_from_public_key_buffer(buf: bytearray, filled: int) -> str:
    view = memoryview(buf)
    start = 3 if filled >= 3 and view[:3] == b"\xef\xbb\xbf" else 0
    text = ""
    try:
        while start < filled:
            end = min(filled, start + 4096)
            while end < filled and (view[end] & 0xC0) == 0x80:
                end += 1
            piece = str(view[start:end], "utf-8")
            text += piece
            del piece
            start = end
    except UnicodeDecodeError:
        raise DomainError(422, "invalid_public_key", "The request is invalid") from None
    finally:
        del view
    return text


async def _public_key_text(request: Request) -> str:
    buf: bytearray | None = None
    filled = 0
    receive = request.receive
    while True:
        message = await receive()
        if message["type"] == "http.disconnect":
            del message
            raise ClientDisconnect()
        chunk = message.get("body", b"")
        more = bool(message.get("more_body", False))
        del message
        if chunk:
            needed = filled + len(chunk)
            if needed > MAX_BODY_BYTES:
                del chunk
                raise DomainError(422, "invalid_public_key", "The public key is too large")
            if buf is None:
                buf = bytearray(min(MAX_BODY_BYTES, max(4096, needed)))
            elif needed > len(buf):
                buf = _larger_public_key_buffer(buf, filled, needed)
            window = memoryview(buf)
            window[filled:needed] = chunk
            del window
            filled = needed
        del chunk
        if not more:
            break
    if buf is None:
        return ""
    text = _text_from_public_key_buffer(buf, filled)
    del buf
    return text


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
    try:
        payload = json.loads(await _public_key_text(request), object_pairs_hook=json_pairs)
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
