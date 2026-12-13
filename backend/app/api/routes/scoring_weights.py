from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.params import Limit, Offset
from app.api.responses import ERROR_401, ERROR_403, ERROR_422
from app.auth import require_core
from app.db import get_session
from app.schemas import (
    Page,
    ScoringDimension,
    ScoringWeightAuditEntry,
    ScoringWeights,
    ScoringWeightsUpdate,
)
from app.services import scoring_weights

router = APIRouter(prefix="/scoring/weights", tags=["scoring-weights"])


@router.get(
    "",
    operation_id="get_scoring_weights",
    response_model=ScoringWeights,
    responses={**ERROR_401, **ERROR_403},
)
def get_scoring_weights(
    user: Annotated[object, Depends(require_core)],
    session: Session = Depends(get_session),
) -> ScoringWeights:
    return scoring_weights.get_scoring_weights(session, user)


@router.put(
    "",
    operation_id="update_scoring_weights",
    response_model=ScoringWeights,
    responses={**ERROR_401, **ERROR_403, **ERROR_422},
)
def update_scoring_weights(
    payload: ScoringWeightsUpdate,
    user: Annotated[object, Depends(require_core)],
    session: Session = Depends(get_session),
) -> ScoringWeights:
    return scoring_weights.update_scoring_weights(session, user, payload)


@router.post(
    "/reset",
    operation_id="reset_scoring_weights",
    response_model=ScoringWeights,
    responses={**ERROR_401, **ERROR_403},
)
def reset_scoring_weights(
    user: Annotated[object, Depends(require_core)],
    session: Session = Depends(get_session),
) -> ScoringWeights:
    return scoring_weights.reset_scoring_weights(session, user)


@router.get(
    "/audit",
    operation_id="list_scoring_weight_audit",
    response_model=Page[ScoringWeightAuditEntry],
    responses={**ERROR_401, **ERROR_403},
)
def list_scoring_weight_audit(
    user: Annotated[object, Depends(require_core)],
    dimension: Annotated[list[ScoringDimension] | None, Query()] = None,
    limit: Limit = 20,
    offset: Offset = 0,
    session: Session = Depends(get_session),
) -> Page[ScoringWeightAuditEntry]:
    return scoring_weights.list_scoring_weight_audit(session, user, dimension, limit, offset)
