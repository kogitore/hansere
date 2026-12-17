from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.responses import ERROR_401, ERROR_403, ERROR_404, ERROR_409
from app.auth import current_user, require_core
from app.db import get_session
from app.schemas import RejectionReason, RejectionReasonCreate, RejectionReasonUpdate
from app.services import rejection_reasons as rejection_reason_service

router = APIRouter(prefix="/rejection-reasons", tags=["rejection-reasons"])


@router.get(
    "",
    operation_id="list_rejection_reasons",
    response_model=list[RejectionReason],
    responses=ERROR_401,
)
def list_rejection_reasons(
    _user: Annotated[object, Depends(current_user)],
    include_inactive: bool = False,
    session: Session = Depends(get_session),
) -> list[RejectionReason]:
    return rejection_reason_service.list_rejection_reasons(session, include_inactive)


@router.post(
    "",
    operation_id="create_rejection_reason",
    response_model=RejectionReason,
    status_code=201,
    responses={**ERROR_401, **ERROR_403, **ERROR_409},
)
def create_rejection_reason(
    payload: RejectionReasonCreate,
    _user: Annotated[object, Depends(require_core)],
    session: Session = Depends(get_session),
) -> RejectionReason:
    return rejection_reason_service.create_rejection_reason(session, payload)


@router.patch(
    "/{rejection_reason_id}",
    operation_id="update_rejection_reason",
    response_model=RejectionReason,
    responses={**ERROR_401, **ERROR_403, **ERROR_404},
)
def update_rejection_reason(
    rejection_reason_id: int,
    payload: RejectionReasonUpdate,
    _user: Annotated[object, Depends(require_core)],
    session: Session = Depends(get_session),
) -> RejectionReason:
    return rejection_reason_service.update_rejection_reason(session, rejection_reason_id, payload)
