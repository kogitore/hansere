from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.params import Flag, Ids, Limit, Offset
from app.api.responses import ERROR_401, ERROR_403, ERROR_404, ERROR_422
from app.auth import current_user, require_core
from app.db import get_session
from app.schemas import Page, Scorecard
from app.services import scorecards

router = APIRouter(prefix="/scorecards", tags=["scorecards"])


@router.get(
    "",
    operation_id="list_scorecards",
    response_model=Page[Scorecard],
    responses={**ERROR_401, **ERROR_403, **ERROR_422},
)
def list_scorecards(
    user: Annotated[object, Depends(require_core)],
    as_of: date | None = None,
    supplier_id: Ids = None,
    low_confidence: Flag = None,
    limit: Limit = 20,
    offset: Offset = 0,
    session: Session = Depends(get_session),
) -> Page[Scorecard]:
    return scorecards.list_scorecards(
        session,
        user,
        as_of,
        supplier_id,
        low_confidence,
        limit,
        offset,
    )


@router.get(
    "/{supplier_id}",
    operation_id="get_scorecard",
    response_model=Scorecard,
    responses={**ERROR_401, **ERROR_404, **ERROR_422},
)
def get_scorecard(
    supplier_id: int,
    user: Annotated[object, Depends(current_user)],
    as_of: date | None = None,
    session: Session = Depends(get_session),
) -> Scorecard:
    return scorecards.get_scorecard(session, user, supplier_id, as_of)
