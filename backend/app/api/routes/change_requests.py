from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.responses import ERROR_401, ERROR_403, ERROR_404, ERROR_409
from app.auth import current_user
from app.db import get_session
from app.schemas import ChangeDecision, ChangeRequest
from app.services import change_requests

router = APIRouter(prefix="/change-requests", tags=["change-requests"])


@router.post(
    "/{change_request_id}/accept",
    operation_id="accept_change_request",
    response_model=ChangeRequest,
    responses={**ERROR_401, **ERROR_403, **ERROR_404, **ERROR_409},
)
def accept_change_request(
    change_request_id: int,
    payload: ChangeDecision,
    user: Annotated[object, Depends(current_user)],
    session: Session = Depends(get_session),
) -> ChangeRequest:
    return change_requests.accept_change_request(session, user, change_request_id, payload)


@router.post(
    "/{change_request_id}/reject",
    operation_id="reject_change_request",
    response_model=ChangeRequest,
    responses={**ERROR_401, **ERROR_403, **ERROR_404, **ERROR_409},
)
def reject_change_request(
    change_request_id: int,
    payload: ChangeDecision,
    user: Annotated[object, Depends(current_user)],
    session: Session = Depends(get_session),
) -> ChangeRequest:
    return change_requests.reject_change_request(session, user, change_request_id, payload)


@router.post(
    "/{change_request_id}/withdraw",
    operation_id="withdraw_change_request",
    response_model=ChangeRequest,
    responses={**ERROR_401, **ERROR_403, **ERROR_404, **ERROR_409},
)
def withdraw_change_request(
    change_request_id: int,
    user: Annotated[object, Depends(current_user)],
    session: Session = Depends(get_session),
) -> ChangeRequest:
    return change_requests.withdraw_change_request(session, user, change_request_id)
