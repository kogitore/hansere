from typing import Literal

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.db import get_session
from app.schemas import HealthResponse

router = APIRouter(tags=["health"])


@router.get(
    "/health",
    operation_id="health_check",
    response_model=HealthResponse,
)
def health_check(session: Session = Depends(get_session)) -> HealthResponse:
    database: Literal["ok", "unavailable"] = "ok"
    try:
        session.execute(text("SELECT 1"))
    except Exception:
        database = "unavailable"
    return HealthResponse(status="ok", database=database)
