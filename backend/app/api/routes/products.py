from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.params import Flag, Ids, Limit, Offset
from app.api.responses import ERROR_401, ERROR_403, ERROR_404, ERROR_404_409
from app.auth import require_core
from app.db import get_session
from app.schemas import (
    Page,
    Product,
    ProductCreate,
    ProductPurchaseOrderLine,
    ProductUpdate,
    PurchaseOrderStatus,
)
from app.services import products

router = APIRouter(prefix="/products", tags=["products"])


@router.get(
    "",
    operation_id="list_products",
    response_model=Page[Product],
    responses={**ERROR_401, **ERROR_403},
)
def list_products(
    _user: Annotated[object, Depends(require_core)],
    q: str | None = None,
    supplier_id: Ids = None,
    include_inactive: bool = False,
    is_active: Flag = None,
    limit: Limit = 20,
    offset: Offset = 0,
    session: Session = Depends(get_session),
) -> Page[Product]:
    return products.list_products(
        session,
        q,
        supplier_id,
        include_inactive,
        is_active,
        limit,
        offset,
    )


@router.post(
    "",
    operation_id="create_product",
    response_model=Product,
    status_code=201,
    responses={**ERROR_401, **ERROR_403, **ERROR_404_409},
)
def create_product(
    payload: ProductCreate,
    _user: Annotated[object, Depends(require_core)],
    session: Session = Depends(get_session),
) -> Product:
    return products.create_product(session, payload)


@router.get(
    "/{product_id}",
    operation_id="get_product",
    response_model=Product,
    responses={**ERROR_401, **ERROR_403, **ERROR_404},
)
def get_product(
    product_id: int,
    _user: Annotated[object, Depends(require_core)],
    session: Session = Depends(get_session),
) -> Product:
    return products.get_product(session, product_id)


@router.get(
    "/{product_id}/purchase-order-lines",
    operation_id="list_product_purchase_order_lines",
    response_model=Page[ProductPurchaseOrderLine],
    responses={**ERROR_401, **ERROR_403, **ERROR_404},
)
def list_product_purchase_order_lines(
    product_id: int,
    _user: Annotated[object, Depends(require_core)],
    status: Annotated[list[PurchaseOrderStatus] | None, Query()] = None,
    open_only: bool = False,
    limit: Limit = 20,
    offset: Offset = 0,
    session: Session = Depends(get_session),
) -> Page[ProductPurchaseOrderLine]:
    return products.list_product_purchase_order_lines(
        session,
        product_id,
        status,
        open_only,
        limit,
        offset,
    )


@router.patch(
    "/{product_id}",
    operation_id="update_product",
    response_model=Product,
    responses={**ERROR_401, **ERROR_403, **ERROR_404_409},
)
def update_product(
    product_id: int,
    payload: ProductUpdate,
    _user: Annotated[object, Depends(require_core)],
    session: Session = Depends(get_session),
) -> Product:
    return products.update_product(session, product_id, payload)
