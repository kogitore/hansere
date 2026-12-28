from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.params import Months
from app.api.responses import ERROR_401, ERROR_403, ERROR_422
from app.auth import require_core
from app.db import get_session
from app.schemas import (
    LeadTimeDistribution,
    OnTimeTrend,
    OpenPoAging,
    Scorecard,
    SpendGroupBy,
    SpendReport,
)
from app.services import reports

router = APIRouter(prefix="/reports", tags=["reports"])


@router.get(
    "/supplier-ranking",
    operation_id="report_supplier_ranking",
    response_model=list[Scorecard],
    responses={**ERROR_401, **ERROR_403, **ERROR_422},
)
def report_supplier_ranking(
    user: Annotated[object, Depends(require_core)],
    as_of: date | None = None,
    session: Session = Depends(get_session),
) -> list[Scorecard]:
    return reports.report_supplier_ranking(session, user, as_of)


@router.get(
    "/on-time-trend",
    operation_id="report_on_time_trend",
    response_model=OnTimeTrend,
    responses={**ERROR_401, **ERROR_403, **ERROR_422},
)
def report_on_time_trend(
    user: Annotated[object, Depends(require_core)],
    as_of: date | None = None,
    months: Months = 6,
    session: Session = Depends(get_session),
) -> OnTimeTrend:
    return reports.report_on_time_trend(session, user, as_of, months)


@router.get(
    "/lead-time-distribution",
    operation_id="report_lead_time_distribution",
    response_model=LeadTimeDistribution,
    responses={**ERROR_401, **ERROR_403, **ERROR_422},
)
def report_lead_time_distribution(
    user: Annotated[object, Depends(require_core)],
    as_of: date | None = None,
    session: Session = Depends(get_session),
) -> LeadTimeDistribution:
    return reports.report_lead_time_distribution(session, user, as_of)


@router.get(
    "/open-po-aging",
    operation_id="report_open_po_aging",
    response_model=OpenPoAging,
    responses={**ERROR_401, **ERROR_403, **ERROR_422},
)
def report_open_po_aging(
    user: Annotated[object, Depends(require_core)],
    as_of: date | None = None,
    session: Session = Depends(get_session),
) -> OpenPoAging:
    return reports.report_open_po_aging(session, user, as_of)


@router.get(
    "/spend",
    operation_id="report_spend",
    response_model=SpendReport,
    responses={**ERROR_401, **ERROR_403, **ERROR_422},
)
def report_spend(
    user: Annotated[object, Depends(require_core)],
    as_of: date | None = None,
    group_by: SpendGroupBy = SpendGroupBy.SUPPLIER,
    session: Session = Depends(get_session),
) -> SpendReport:
    return reports.report_spend(session, user, as_of, group_by)
