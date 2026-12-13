from datetime import datetime
from uuid import uuid4


def temporary_document_number() -> str:
    return uuid4().hex


def format_po_number(purchase_order_id: int, created_at: datetime) -> str:
    return f"PO-{created_at.year}-{purchase_order_id:05d}"


def format_receipt_number(goods_receipt_id: int, created_at: datetime) -> str:
    return f"GR-{created_at.year}-{goods_receipt_id:05d}"


def format_shipment_number(shipment_id: int, created_at: datetime) -> str:
    return f"SH-{created_at.year}-{shipment_id:05d}"


def format_ncr_number(nonconformance_id: int, created_at: datetime) -> str:
    return f"NCR-{created_at.year}-{nonconformance_id:05d}"
