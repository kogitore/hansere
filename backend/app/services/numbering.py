from datetime import datetime
from uuid import uuid4
from zoneinfo import ZoneInfo

_TAIPEI = ZoneInfo("Asia/Taipei")


def temporary_document_number() -> str:
    return uuid4().hex


def _taipei_year(created_at: datetime) -> int:
    return created_at.astimezone(_TAIPEI).year


def format_po_number(purchase_order_id: int, created_at: datetime) -> str:
    return f"PO-{_taipei_year(created_at)}-{purchase_order_id:05d}"


def format_receipt_number(goods_receipt_id: int, created_at: datetime) -> str:
    return f"GR-{_taipei_year(created_at)}-{goods_receipt_id:05d}"


def format_shipment_number(shipment_id: int, created_at: datetime) -> str:
    return f"SH-{_taipei_year(created_at)}-{shipment_id:05d}"


def format_ncr_number(nonconformance_id: int, created_at: datetime) -> str:
    return f"NCR-{_taipei_year(created_at)}-{nonconformance_id:05d}"
