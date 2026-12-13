from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.responses import ERROR_401, ERROR_403, ERROR_404, ERROR_409, ERROR_422
from app.auth import require_core
from app.db import get_session
from app.models import tables
from app.schemas import (
    GoodsReceipt,
    GoodsReceiptCorrectionCreate,
    ReceivingSettings,
    ReceivingSettingsUpdate,
    ResolvedReceivingMode,
    SupplierReceivingMode,
    SupplierReceivingModeUpdate,
)
from app.services import goods_receipts, receiving_modes

router = APIRouter(tags=["receiving"])


@router.get(
    "/receiving-settings",
    operation_id="get_receiving_settings",
    response_model=ReceivingSettings,
    responses={**ERROR_401, **ERROR_403},
)
def get_receiving_settings(
    user: Annotated[tables.User, Depends(require_core)],
    session: Session = Depends(get_session),
) -> ReceivingSettings:
    return receiving_modes.get_settings(session, user)


@router.put(
    "/receiving-settings",
    operation_id="update_receiving_settings",
    response_model=ReceivingSettings,
    responses={**ERROR_401, **ERROR_403, **ERROR_422},
)
def update_receiving_settings(
    payload: ReceivingSettingsUpdate,
    user: Annotated[tables.User, Depends(require_core)],
    session: Session = Depends(get_session),
) -> ReceivingSettings:
    return receiving_modes.update_settings(session, user, payload)


@router.get(
    "/receiving-settings/suppliers",
    operation_id="list_supplier_receiving_modes",
    response_model=list[SupplierReceivingMode],
    responses={**ERROR_401, **ERROR_403},
)
def list_supplier_receiving_modes(
    user: Annotated[tables.User, Depends(require_core)],
    session: Session = Depends(get_session),
) -> list[SupplierReceivingMode]:
    return receiving_modes.list_supplier_modes(session, user)


@router.put(
    "/suppliers/{supplier_id}/receiving-mode",
    operation_id="set_supplier_receiving_mode",
    response_model=SupplierReceivingMode,
    responses={**ERROR_401, **ERROR_403, **ERROR_404, **ERROR_422},
)
def set_supplier_receiving_mode(
    supplier_id: int,
    payload: SupplierReceivingModeUpdate,
    user: Annotated[tables.User, Depends(require_core)],
    session: Session = Depends(get_session),
) -> SupplierReceivingMode:
    return receiving_modes.set_supplier_mode(session, user, supplier_id, payload.mode)


@router.get(
    "/purchase-orders/{purchase_order_id}/receiving-mode",
    operation_id="get_purchase_order_receiving_mode",
    response_model=ResolvedReceivingMode,
    responses={**ERROR_401, **ERROR_403, **ERROR_404},
)
def get_purchase_order_receiving_mode(
    purchase_order_id: int,
    user: Annotated[tables.User, Depends(require_core)],
    session: Session = Depends(get_session),
) -> ResolvedReceivingMode:
    return receiving_modes.resolved_for_purchase_order(session, user, purchase_order_id)


@router.post(
    "/goods-receipts/{goods_receipt_id}/corrections",
    operation_id="create_goods_receipt_correction",
    response_model=GoodsReceipt,
    status_code=201,
    responses={**ERROR_401, **ERROR_403, **ERROR_404, **ERROR_409, **ERROR_422},
)
def create_goods_receipt_correction(
    goods_receipt_id: int,
    payload: GoodsReceiptCorrectionCreate,
    user: Annotated[tables.User, Depends(require_core)],
    session: Session = Depends(get_session),
) -> GoodsReceipt:
    return goods_receipts.create_goods_receipt_correction(session, user, goods_receipt_id, payload)
