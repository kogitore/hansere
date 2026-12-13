from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.params import Ids, Limit, Offset
from app.api.responses import ERROR_401, ERROR_403, ERROR_404, ERROR_409
from app.auth import current_user
from app.db import get_session
from app.schemas import Page, Shipment, ShipmentStatus, ShipmentSummary
from app.services import shipments

router = APIRouter(prefix="/shipments", tags=["shipments"])


@router.get(
    "",
    operation_id="list_shipments",
    response_model=Page[ShipmentSummary],
    responses=ERROR_401,
)
def list_shipments(
    user: Annotated[object, Depends(current_user)],
    purchase_order_id: Ids = None,
    status: Annotated[list[ShipmentStatus] | None, Query()] = None,
    supplier_id: Ids = None,
    shipping_method_id: Ids = None,
    limit: Limit = 20,
    offset: Offset = 0,
    session: Session = Depends(get_session),
) -> Page[ShipmentSummary]:
    return shipments.list_shipments(
        session,
        user,
        purchase_order_id,
        supplier_id,
        shipping_method_id,
        status,
        limit,
        offset,
    )


@router.get(
    "/{shipment_id}",
    operation_id="get_shipment",
    response_model=Shipment,
    responses={**ERROR_401, **ERROR_404},
)
def get_shipment(
    shipment_id: int,
    user: Annotated[object, Depends(current_user)],
    session: Session = Depends(get_session),
) -> Shipment:
    return shipments.get_shipment(session, user, shipment_id)


@router.post(
    "/{shipment_id}/cancel",
    operation_id="cancel_shipment",
    response_model=Shipment,
    responses={**ERROR_401, **ERROR_403, **ERROR_404, **ERROR_409},
)
def cancel_shipment(
    shipment_id: int,
    user: Annotated[object, Depends(current_user)],
    session: Session = Depends(get_session),
) -> Shipment:
    return shipments.cancel_shipment(session, user, shipment_id)
