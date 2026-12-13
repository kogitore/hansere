from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.responses import ERROR_401, ERROR_403, ERROR_404, ERROR_409
from app.auth import current_user, require_core
from app.db import get_session
from app.schemas import LeadTime, LeadTimeUpsert
from app.services import lead_times

router = APIRouter(prefix="/lead-times", tags=["lead-times"])


@router.get(
    "",
    operation_id="list_lead_times",
    response_model=list[LeadTime],
    responses=ERROR_401,
)
def list_lead_times(
    user: Annotated[object, Depends(current_user)],
    supplier_id: int | None = None,
    product_id: int | None = None,
    session: Session = Depends(get_session),
) -> list[LeadTime]:
    return lead_times.list_lead_times(session, user, supplier_id, product_id)


@router.put(
    "",
    operation_id="upsert_lead_time",
    response_model=LeadTime,
    responses={**ERROR_401, **ERROR_403, **ERROR_404, **ERROR_409},
)
def upsert_lead_time(
    payload: LeadTimeUpsert,
    user: Annotated[object, Depends(require_core)],
    session: Session = Depends(get_session),
) -> LeadTime:
    return lead_times.upsert_lead_time(session, user, payload)


@router.delete(
    "/{lead_time_id}",
    operation_id="delete_lead_time",
    status_code=204,
    response_model=None,
    responses={**ERROR_401, **ERROR_403, **ERROR_404},
)
def delete_lead_time(
    lead_time_id: int,
    user: Annotated[object, Depends(require_core)],
    session: Session = Depends(get_session),
) -> None:
    lead_times.delete_lead_time(session, user, lead_time_id)
