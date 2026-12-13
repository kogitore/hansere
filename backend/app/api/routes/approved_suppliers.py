from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.params import Flag, Ids, Limit, Offset
from app.api.responses import ERROR_401, ERROR_403, ERROR_404, ERROR_409
from app.auth import current_user, require_core
from app.db import get_session
from app.schemas import ApprovedSupplier, ApprovedSupplierCreate, ApprovedSupplierUpdate, Page
from app.services import approved_suppliers

router = APIRouter(prefix="/approved-suppliers", tags=["approved-suppliers"])


@router.get(
    "",
    operation_id="list_approved_suppliers",
    response_model=Page[ApprovedSupplier],
    responses=ERROR_401,
)
def list_approved_suppliers(
    user: Annotated[object, Depends(current_user)],
    product_id: Ids = None,
    supplier_id: Ids = None,
    shipping_method_id: Ids = None,
    include_inactive: bool = False,
    is_active: Flag = None,
    limit: Limit = 20,
    offset: Offset = 0,
    session: Session = Depends(get_session),
) -> Page[ApprovedSupplier]:
    return approved_suppliers.list_approved_suppliers(
        session,
        user,
        product_id,
        supplier_id,
        shipping_method_id,
        include_inactive,
        is_active,
        limit,
        offset,
    )


@router.post(
    "",
    operation_id="create_approved_supplier",
    response_model=ApprovedSupplier,
    status_code=201,
    responses={**ERROR_401, **ERROR_403, **ERROR_404, **ERROR_409},
)
def create_approved_supplier(
    payload: ApprovedSupplierCreate,
    user: Annotated[object, Depends(require_core)],
    session: Session = Depends(get_session),
) -> ApprovedSupplier:
    return approved_suppliers.create_approved_supplier(session, user, payload)


@router.patch(
    "/{approved_supplier_id}",
    operation_id="update_approved_supplier",
    response_model=ApprovedSupplier,
    responses={**ERROR_401, **ERROR_403, **ERROR_404},
)
def update_approved_supplier(
    approved_supplier_id: int,
    payload: ApprovedSupplierUpdate,
    user: Annotated[object, Depends(require_core)],
    session: Session = Depends(get_session),
) -> ApprovedSupplier:
    return approved_suppliers.update_approved_supplier(
        session,
        user,
        approved_supplier_id,
        payload,
    )
