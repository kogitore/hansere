from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.responses import ERROR_401, ERROR_403, ERROR_404, ERROR_422
from app.auth import require_core
from app.db import get_session
from app.schemas import SupplierComparison
from app.services import comparison

router = APIRouter(prefix="/products", tags=["products"])


@router.get(
    "/{product_id}/supplier-comparison",
    operation_id="compare_product_suppliers",
    response_model=SupplierComparison,
    responses={**ERROR_401, **ERROR_403, **ERROR_404, **ERROR_422},
)
def compare_product_suppliers(
    product_id: int,
    user: Annotated[object, Depends(require_core)],
    as_of: date | None = None,
    session: Session = Depends(get_session),
) -> SupplierComparison:
    return comparison.compare_product_suppliers(session, user, product_id, as_of)
