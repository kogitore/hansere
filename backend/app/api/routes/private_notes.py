from typing import Annotated

from fastapi import APIRouter, Depends, Security
from sqlalchemy.orm import Session

from app.api.responses import ERROR_401, ERROR_403, ERROR_404
from app.auth import _is_guest_token, current_user, session_cookie
from app.db import get_session
from app.errors import ForbiddenError
from app.models import tables
from app.schemas import PrivateNote, PrivateNoteCreate
from app.services.private_notes import (
    create_for_purchase_order,
    create_for_supplier,
    list_for_purchase_order,
    list_for_supplier,
)

router = APIRouter(tags=["private-notes"])


@router.get(
    "/suppliers/{supplier_id}/private-notes",
    operation_id="list_supplier_private_notes",
    response_model=list[PrivateNote],
    responses={**ERROR_401, **ERROR_404},
)
def list_supplier_private_notes(
    supplier_id: int,
    user: Annotated[tables.User, Depends(current_user)],
    session: Session = Depends(get_session),
) -> list[PrivateNote]:
    return list_for_supplier(session, user, supplier_id)


@router.post(
    "/suppliers/{supplier_id}/private-notes",
    operation_id="create_supplier_private_note",
    response_model=PrivateNote,
    status_code=201,
    responses={**ERROR_401, **ERROR_403, **ERROR_404},
)
def create_supplier_private_note(
    supplier_id: int,
    payload: PrivateNoteCreate,
    user: Annotated[tables.User, Depends(current_user)],
    token: Annotated[str | None, Security(session_cookie)],
    session: Session = Depends(get_session),
) -> PrivateNote:
    if _is_guest_token(token):
        raise ForbiddenError("Demo accounts cannot add notes")
    return create_for_supplier(session, user, supplier_id, payload.body)


@router.get(
    "/purchase-orders/{purchase_order_id}/private-notes",
    operation_id="list_purchase_order_private_notes",
    response_model=list[PrivateNote],
    responses={**ERROR_401, **ERROR_404},
)
def list_purchase_order_private_notes(
    purchase_order_id: int,
    user: Annotated[tables.User, Depends(current_user)],
    session: Session = Depends(get_session),
) -> list[PrivateNote]:
    return list_for_purchase_order(session, user, purchase_order_id)


@router.post(
    "/purchase-orders/{purchase_order_id}/private-notes",
    operation_id="create_purchase_order_private_note",
    response_model=PrivateNote,
    status_code=201,
    responses={**ERROR_401, **ERROR_403, **ERROR_404},
)
def create_purchase_order_private_note(
    purchase_order_id: int,
    payload: PrivateNoteCreate,
    user: Annotated[tables.User, Depends(current_user)],
    token: Annotated[str | None, Security(session_cookie)],
    session: Session = Depends(get_session),
) -> PrivateNote:
    if _is_guest_token(token):
        raise ForbiddenError("Demo accounts cannot add notes")
    return create_for_purchase_order(session, user, purchase_order_id, payload.body)
