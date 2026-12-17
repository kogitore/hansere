from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.params import Ids, Limit, Offset
from app.api.responses import ERROR_401, ERROR_403, ERROR_404, ERROR_404_409, ERROR_409
from app.auth import current_user, require_core
from app.db import get_session
from app.schemas import (
    ChangeField,
    ChangeRequest,
    ChangeRequestCreate,
    ChangeRequestStatus,
    GoodsReceipt,
    GoodsReceiptCreate,
    Page,
    PromiseConfirmation,
    PromiseStatus,
    PurchaseOrder,
    PurchaseOrderCreate,
    PurchaseOrderStatus,
    PurchaseOrderSummary,
    Shipment,
    ShipmentCreate,
    UserRole,
)
from app.services import change_requests, goods_receipts, purchase_orders, shipments

router = APIRouter(prefix="/purchase-orders", tags=["purchase-orders"])


@router.get(
    "",
    operation_id="list_purchase_orders",
    response_model=Page[PurchaseOrderSummary],
    responses=ERROR_401,
)
def list_purchase_orders(
    user: Annotated[object, Depends(current_user)],
    status: Annotated[list[PurchaseOrderStatus] | None, Query()] = None,
    promise_status: Annotated[list[PromiseStatus] | None, Query()] = None,
    supplier_id: Ids = None,
    warehouse_id: Ids = None,
    shipping_method_id: Ids = None,
    limit: Limit = 20,
    offset: Offset = 0,
    session: Session = Depends(get_session),
) -> Page[PurchaseOrderSummary]:
    return purchase_orders.list_purchase_orders(
        session,
        user,
        status,
        promise_status,
        supplier_id,
        warehouse_id,
        shipping_method_id,
        limit,
        offset,
    )


@router.post(
    "",
    operation_id="create_purchase_order",
    response_model=PurchaseOrder,
    status_code=201,
    responses={**ERROR_401, **ERROR_403, **ERROR_404_409},
)
def create_purchase_order(
    payload: PurchaseOrderCreate,
    _user: Annotated[object, Depends(require_core)],
    session: Session = Depends(get_session),
) -> PurchaseOrder:
    return purchase_orders.create_purchase_order(session, payload)


@router.get(
    "/{purchase_order_id}",
    operation_id="get_purchase_order",
    response_model=PurchaseOrder,
    responses={**ERROR_401, **ERROR_404},
)
def get_purchase_order(
    purchase_order_id: int,
    user: Annotated[object, Depends(current_user)],
    session: Session = Depends(get_session),
) -> PurchaseOrder:
    return purchase_orders.get_purchase_order(session, user, purchase_order_id)


@router.put(
    "/{purchase_order_id}",
    operation_id="update_purchase_order",
    response_model=PurchaseOrder,
    responses={**ERROR_401, **ERROR_403, **ERROR_404_409},
)
def update_purchase_order(
    purchase_order_id: int,
    payload: PurchaseOrderCreate,
    _user: Annotated[object, Depends(require_core)],
    session: Session = Depends(get_session),
) -> PurchaseOrder:
    return purchase_orders.update_purchase_order(session, purchase_order_id, payload)


@router.post(
    "/{purchase_order_id}/submit",
    operation_id="submit_purchase_order",
    response_model=PurchaseOrder,
    responses={**ERROR_401, **ERROR_403, **ERROR_404_409},
)
def submit_purchase_order(
    purchase_order_id: int,
    user: Annotated[object, Depends(require_core)],
    session: Session = Depends(get_session),
) -> PurchaseOrder:
    return purchase_orders.submit_purchase_order(session, purchase_order_id, user)


@router.post(
    "/{purchase_order_id}/cancel",
    operation_id="cancel_purchase_order",
    response_model=PurchaseOrder,
    responses={**ERROR_401, **ERROR_403, **ERROR_404_409},
)
def cancel_purchase_order(
    purchase_order_id: int,
    _user: Annotated[object, Depends(require_core)],
    session: Session = Depends(get_session),
) -> PurchaseOrder:
    return purchase_orders.cancel_purchase_order(session, purchase_order_id)


@router.post(
    "/{purchase_order_id}/receipts",
    operation_id="create_goods_receipt",
    response_model=GoodsReceipt,
    status_code=201,
    responses={**ERROR_401, **ERROR_403, **ERROR_404_409},
)
def create_goods_receipt(
    purchase_order_id: int,
    payload: GoodsReceiptCreate,
    user: Annotated[object, Depends(require_core)],
    session: Session = Depends(get_session),
) -> GoodsReceipt:
    return goods_receipts.create_goods_receipt(session, user, purchase_order_id, payload)


@router.post(
    "/{purchase_order_id}/promise",
    operation_id="confirm_purchase_order_promise",
    response_model=PurchaseOrder,
    responses={**ERROR_401, **ERROR_403, **ERROR_404, **ERROR_409},
)
def confirm_purchase_order_promise(
    purchase_order_id: int,
    payload: PromiseConfirmation,
    user: Annotated[object, Depends(current_user)],
    session: Session = Depends(get_session),
) -> PurchaseOrder:
    return change_requests.confirm_purchase_order_promise(
        session,
        user,
        purchase_order_id,
        payload,
    )


@router.post(
    "/{purchase_order_id}/shipments",
    operation_id="create_shipment",
    response_model=Shipment,
    status_code=201,
    responses={**ERROR_401, **ERROR_403, **ERROR_404, **ERROR_409},
)
def create_shipment(
    purchase_order_id: int,
    payload: ShipmentCreate,
    user: Annotated[object, Depends(current_user)],
    session: Session = Depends(get_session),
) -> Shipment:
    return shipments.create_shipment(session, user, purchase_order_id, payload)


@router.get(
    "/{purchase_order_id}/change-requests",
    operation_id="list_change_requests",
    response_model=Page[ChangeRequest],
    responses={**ERROR_401, **ERROR_404},
)
def list_change_requests(
    purchase_order_id: int,
    user: Annotated[object, Depends(current_user)],
    field: Annotated[list[ChangeField] | None, Query()] = None,
    proposed_by_role: Annotated[list[UserRole] | None, Query()] = None,
    status: Annotated[list[ChangeRequestStatus] | None, Query()] = None,
    supplier_id: Ids = None,
    limit: Limit = 20,
    offset: Offset = 0,
    session: Session = Depends(get_session),
) -> Page[ChangeRequest]:
    return change_requests.list_change_requests(
        session,
        user,
        purchase_order_id,
        field,
        status,
        proposed_by_role,
        supplier_id,
        limit,
        offset,
    )


@router.post(
    "/{purchase_order_id}/change-requests",
    operation_id="create_change_request",
    response_model=ChangeRequest,
    status_code=201,
    responses={**ERROR_401, **ERROR_403, **ERROR_404, **ERROR_409},
)
def create_change_request(
    purchase_order_id: int,
    payload: ChangeRequestCreate,
    user: Annotated[object, Depends(current_user)],
    session: Session = Depends(get_session),
) -> ChangeRequest:
    return change_requests.create_change_request(session, user, purchase_order_id, payload)
