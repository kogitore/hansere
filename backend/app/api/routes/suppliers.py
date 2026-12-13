from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.params import Flag, Limit, Offset
from app.api.responses import ERROR_401, ERROR_403, ERROR_404, ERROR_404_409, ERROR_409
from app.auth import current_user, require_core
from app.db import get_session
from app.schemas import Page, Supplier, SupplierCreate, SupplierUpdate
from app.services import suppliers

router = APIRouter(prefix="/suppliers", tags=["suppliers"])


@router.get(
    "",
    operation_id="list_suppliers",
    response_model=Page[Supplier],
    responses=ERROR_401,
)
def list_suppliers(
    user: Annotated[object, Depends(current_user)],
    q: str | None = None,
    include_inactive: bool = False,
    is_active: Flag = None,
    limit: Limit = 20,
    offset: Offset = 0,
    session: Session = Depends(get_session),
) -> Page[Supplier]:
    return suppliers.list_suppliers(
        session,
        user,
        q,
        include_inactive,
        is_active,
        limit,
        offset,
    )


@router.post(
    "",
    operation_id="create_supplier",
    response_model=Supplier,
    status_code=201,
    responses={**ERROR_401, **ERROR_403, **ERROR_409},
)
def create_supplier(
    payload: SupplierCreate,
    _user: Annotated[object, Depends(require_core)],
    session: Session = Depends(get_session),
) -> Supplier:
    return suppliers.create_supplier(session, payload)


@router.get(
    "/{supplier_id}",
    operation_id="get_supplier",
    response_model=Supplier,
    responses={**ERROR_401, **ERROR_404},
)
def get_supplier(
    supplier_id: int,
    user: Annotated[object, Depends(current_user)],
    session: Session = Depends(get_session),
) -> Supplier:
    return suppliers.get_supplier(session, user, supplier_id)


@router.patch(
    "/{supplier_id}",
    operation_id="update_supplier",
    response_model=Supplier,
    responses={**ERROR_401, **ERROR_403, **ERROR_404_409},
)
def update_supplier(
    supplier_id: int,
    payload: SupplierUpdate,
    _user: Annotated[object, Depends(require_core)],
    session: Session = Depends(get_session),
) -> Supplier:
    return suppliers.update_supplier(session, supplier_id, payload)
