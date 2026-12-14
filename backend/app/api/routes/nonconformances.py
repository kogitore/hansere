from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.params import Ids, Limit, Offset
from app.api.responses import ERROR_401, ERROR_403, ERROR_404, ERROR_409
from app.auth import current_user, require_core
from app.db import get_session
from app.schemas import (
    Nonconformance,
    NonconformanceCreate,
    NonconformanceResponse,
    NonconformanceStatus,
    Page,
)
from app.services import nonconformances

router = APIRouter(prefix="/nonconformances", tags=["nonconformances"])


@router.get(
    "",
    operation_id="list_nonconformances",
    response_model=Page[Nonconformance],
    responses=ERROR_401,
)
def list_nonconformances(
    user: Annotated[object, Depends(current_user)],
    status: Annotated[list[NonconformanceStatus] | None, Query()] = None,
    supplier_id: Ids = None,
    product_id: Ids = None,
    limit: Limit = 20,
    offset: Offset = 0,
    session: Session = Depends(get_session),
) -> Page[Nonconformance]:
    return nonconformances.list_nonconformances(
        session,
        user,
        status,
        supplier_id,
        product_id,
        limit,
        offset,
    )


@router.post(
    "",
    operation_id="create_nonconformance",
    response_model=Nonconformance,
    status_code=201,
    responses={**ERROR_401, **ERROR_403, **ERROR_404, **ERROR_409},
)
def create_nonconformance(
    payload: NonconformanceCreate,
    user: Annotated[object, Depends(require_core)],
    session: Session = Depends(get_session),
) -> Nonconformance:
    return nonconformances.create_nonconformance(session, user, payload)


@router.post(
    "/{nonconformance_id}/respond",
    operation_id="respond_nonconformance",
    response_model=Nonconformance,
    responses={**ERROR_401, **ERROR_403, **ERROR_404, **ERROR_409},
)
def respond_nonconformance(
    nonconformance_id: int,
    payload: NonconformanceResponse,
    user: Annotated[object, Depends(current_user)],
    session: Session = Depends(get_session),
) -> Nonconformance:
    return nonconformances.respond_nonconformance(session, user, nonconformance_id, payload)


@router.post(
    "/{nonconformance_id}/close",
    operation_id="close_nonconformance",
    response_model=Nonconformance,
    responses={**ERROR_401, **ERROR_403, **ERROR_404, **ERROR_409},
)
def close_nonconformance(
    nonconformance_id: int,
    user: Annotated[object, Depends(require_core)],
    session: Session = Depends(get_session),
) -> Nonconformance:
    return nonconformances.close_nonconformance(session, user, nonconformance_id)
