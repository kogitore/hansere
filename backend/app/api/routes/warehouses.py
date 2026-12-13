from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.params import Flag, Limit, Offset
from app.api.responses import ERROR_401, ERROR_404
from app.auth import current_user
from app.db import get_session
from app.schemas import Page, Warehouse
from app.services import warehouses

router = APIRouter(prefix="/warehouses", tags=["warehouses"])


@router.get(
    "",
    operation_id="list_warehouses",
    response_model=Page[Warehouse],
    responses=ERROR_401,
)
def list_warehouses(
    _user: Annotated[object, Depends(current_user)],
    include_inactive: bool = False,
    is_active: Flag = None,
    limit: Limit = 20,
    offset: Offset = 0,
    session: Session = Depends(get_session),
) -> Page[Warehouse]:
    return warehouses.list_warehouses(session, include_inactive, is_active, limit, offset)


@router.get(
    "/{warehouse_id}",
    operation_id="get_warehouse",
    response_model=Warehouse,
    responses={**ERROR_401, **ERROR_404},
)
def get_warehouse(
    warehouse_id: int,
    _user: Annotated[object, Depends(current_user)],
    session: Session = Depends(get_session),
) -> Warehouse:
    return warehouses.get_warehouse(session, warehouse_id)
