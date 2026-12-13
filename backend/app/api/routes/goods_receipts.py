from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.params import Ids, Limit, Offset
from app.api.responses import ERROR_401, ERROR_404
from app.auth import current_user
from app.db import get_session
from app.schemas import GoodsReceipt, GoodsReceiptSummary, Page
from app.services import goods_receipts

router = APIRouter(prefix="/goods-receipts", tags=["goods-receipts"])


@router.get(
    "",
    operation_id="list_goods_receipts",
    response_model=Page[GoodsReceiptSummary],
    responses=ERROR_401,
)
def list_goods_receipts(
    user: Annotated[object, Depends(current_user)],
    purchase_order_id: Ids = None,
    warehouse_id: Ids = None,
    limit: Limit = 20,
    offset: Offset = 0,
    session: Session = Depends(get_session),
) -> Page[GoodsReceiptSummary]:
    return goods_receipts.list_goods_receipts(
        session,
        user,
        purchase_order_id,
        warehouse_id,
        limit,
        offset,
    )


@router.get(
    "/{goods_receipt_id}",
    operation_id="get_goods_receipt",
    response_model=GoodsReceipt,
    responses={**ERROR_401, **ERROR_404},
)
def get_goods_receipt(
    goods_receipt_id: int,
    user: Annotated[object, Depends(current_user)],
    session: Session = Depends(get_session),
) -> GoodsReceipt:
    return goods_receipts.get_goods_receipt(session, user, goods_receipt_id)
