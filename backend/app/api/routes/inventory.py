from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.params import Flag, Ids, Limit, Offset
from app.api.responses import ERROR_401, ERROR_403
from app.auth import require_core
from app.db import get_session
from app.schemas import InventoryItem, InventoryMovement, MovementType, Page
from app.services import inventory

router = APIRouter(prefix="/inventory", tags=["inventory"])


@router.get(
    "",
    operation_id="list_inventory",
    response_model=Page[InventoryItem],
    responses={**ERROR_401, **ERROR_403},
)
def list_inventory(
    _user: Annotated[object, Depends(require_core)],
    warehouse_id: Ids = None,
    product_id: Ids = None,
    q: str | None = None,
    below_reorder: Flag = None,
    limit: Limit = 20,
    offset: Offset = 0,
    session: Session = Depends(get_session),
) -> Page[InventoryItem]:
    return inventory.list_inventory(
        session,
        warehouse_id,
        product_id,
        q,
        below_reorder,
        limit,
        offset,
    )


@router.get(
    "/movements",
    operation_id="list_inventory_movements",
    response_model=Page[InventoryMovement],
    responses={**ERROR_401, **ERROR_403},
)
def list_inventory_movements(
    _user: Annotated[object, Depends(require_core)],
    product_id: Ids = None,
    warehouse_id: Ids = None,
    movement_type: Annotated[list[MovementType] | None, Query()] = None,
    limit: Limit = 20,
    offset: Offset = 0,
    session: Session = Depends(get_session),
) -> Page[InventoryMovement]:
    return inventory.list_inventory_movements(
        session,
        product_id,
        warehouse_id,
        movement_type,
        limit,
        offset,
    )
