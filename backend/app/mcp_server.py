import json
import logging
import os
import secrets
import threading
import time
from collections import deque
from collections.abc import Callable
from contextvars import ContextVar
from datetime import UTC, date, datetime
from typing import Annotated

from mcp.server import MCPServer
from mcp.server.mcpserver.context import Context
from mcp.server.mcpserver.exceptions import ToolError
from mcp.server.transport_security import TransportSecuritySettings
from mcp.types import CallToolResult, TextContent
from pydantic import BaseModel, Strict, TypeAdapter, ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.types import Receive, Scope, Send

from app import auth, login_limit, schemas
from app.api.params import Limit, Months, Offset
from app.db import SessionLocal
from app.errors import DomainError
from app.models import tables
from app.services import (
    approved_suppliers,
    certificates,
    change_requests,
    comparison,
    goods_receipts,
    inventory,
    lead_times,
    nonconformances,
    private_notes,
    products,
    purchase_orders,
    receiving_modes,
    reports,
    scorecards,
    scoring_weights,
    shipments,
    shipping_methods,
    suppliers,
    warehouses,
)
from app.services.transactions import write_transaction

server = MCPServer("hansere")
DEPLOYMENT_TENANT = "hansere"
HTTP_PATH = "/mcp"

READ_LIMIT = 60
WRITE_LIMIT = 10
SOURCE_READ_LIMIT = 120
SOURCE_WRITE_LIMIT = 20
WINDOW_SECONDS = 60
_MAX_BODY = 1048576

READ_TOOLS = (
    "list_suppliers",
    "get_supplier",
    "list_products",
    "get_product",
    "list_product_purchase_order_lines",
    "compare_product_suppliers",
    "list_warehouses",
    "get_warehouse",
    "list_shipping_methods",
    "get_shipping_method",
    "list_approved_suppliers",
    "list_lead_times",
    "list_purchase_orders",
    "get_purchase_order",
    "list_goods_receipts",
    "get_goods_receipt",
    "list_shipments",
    "get_shipment",
    "list_change_requests",
    "list_nonconformances",
    "list_supplier_certificates",
    "list_inventory",
    "list_inventory_movements",
    "list_scorecards",
    "get_scorecard",
    "get_scoring_weights",
    "list_scoring_weight_audit",
    "report_supplier_ranking",
    "report_on_time_trend",
    "report_lead_time_distribution",
    "report_open_po_aging",
    "report_spend",
    "list_supplier_private_notes",
    "list_purchase_order_private_notes",
    "get_receiving_settings",
    "list_supplier_receiving_modes",
    "get_purchase_order_receiving_mode",
)

WRITE_TOOLS = (
    "create_supplier",
    "update_supplier",
    "create_product",
    "update_product",
    "create_shipping_method",
    "update_shipping_method",
    "create_approved_supplier",
    "update_approved_supplier",
    "upsert_lead_time",
    "delete_lead_time",
    "create_purchase_order",
    "update_purchase_order",
    "submit_purchase_order",
    "cancel_purchase_order",
    "create_goods_receipt",
    "create_goods_receipt_correction",
    "confirm_purchase_order_promise",
    "create_shipment",
    "cancel_shipment",
    "create_change_request",
    "accept_change_request",
    "reject_change_request",
    "withdraw_change_request",
    "create_nonconformance",
    "respond_nonconformance",
    "close_nonconformance",
    "create_supplier_certificate",
    "update_supplier_certificate",
    "update_scoring_weights",
    "reset_scoring_weights",
    "update_receiving_settings",
    "set_supplier_receiving_mode",
    "create_supplier_private_note",
    "create_purchase_order_private_note",
)

_REGISTERED = frozenset(READ_TOOLS) | frozenset(WRITE_TOOLS)

_CORE = frozenset(
    {
        "list_products",
        "get_product",
        "list_product_purchase_order_lines",
        "compare_product_suppliers",
        "list_inventory",
        "list_inventory_movements",
        "list_scorecards",
        "get_scoring_weights",
        "list_scoring_weight_audit",
        "report_supplier_ranking",
        "report_on_time_trend",
        "report_lead_time_distribution",
        "report_open_po_aging",
        "report_spend",
        "get_receiving_settings",
        "list_supplier_receiving_modes",
        "get_purchase_order_receiving_mode",
        "create_supplier",
        "update_supplier",
        "create_product",
        "update_product",
        "create_shipping_method",
        "update_shipping_method",
        "create_approved_supplier",
        "update_approved_supplier",
        "upsert_lead_time",
        "delete_lead_time",
        "create_purchase_order",
        "update_purchase_order",
        "submit_purchase_order",
        "cancel_purchase_order",
        "create_goods_receipt",
        "create_goods_receipt_correction",
        "create_nonconformance",
        "close_nonconformance",
        "update_scoring_weights",
        "reset_scoring_weights",
        "update_receiving_settings",
        "set_supplier_receiving_mode",
    }
)
_SATELLITE = frozenset(
    {
        "confirm_purchase_order_promise",
        "create_shipment",
        "cancel_shipment",
        "respond_nonconformance",
    }
)
_DIRECT = frozenset({"ok", "forbidden", "not_found", "rate_limited", "not_authenticated"})
_TOKEN_ENV = "HANSERE_MCP_TOKEN"
_GUEST_PREFIX = "demo."
_LIMIT_RANGE = TypeAdapter(Limit)
_OFFSET_RANGE = TypeAdapter(Offset)
_MONTHS_RANGE = TypeAdapter(Months)

_request_secret: ContextVar[str | None] = ContextVar("mcp_request_secret", default=None)
_request_host: ContextVar[str | None] = ContextVar("mcp_request_host", default=None)
_active_request_id: ContextVar[str | None] = ContextVar("mcp_active_request_id", default=None)
_wrong_arguments: ContextVar[bool] = ContextVar("mcp_wrong_arguments", default=False)
_shared_host: dict[str, str | None] = {"value": None}
_hits: dict[tuple[str, str], deque[float]] = {}
_limit_lock = threading.Lock()
_logger = logging.getLogger("app.mcp_server")
_STATUS_FOR_CODE = {
    "not_authenticated": 401,
    "forbidden": 403,
    "not_found": 404,
    "rate_limited": 429,
}


class _Actor:
    def __init__(
        self,
        *,
        authenticated: bool,
        is_guest: bool,
        can_read: bool,
        can_write: bool,
        api_token_id: int | None,
        guest_session_id: int | None,
        user_id: int | None,
        role: str | None,
        supplier_id: int | None,
        user: tables.User | None,
    ) -> None:
        self.authenticated = authenticated
        self.is_guest = is_guest
        self.can_read = can_read
        self.can_write = can_write
        self.api_token_id = api_token_id
        self.guest_session_id = guest_session_id
        self.user_id = user_id
        self.role = role
        self.supplier_id = supplier_id
        self.user = user


def guest_may_call(is_guest: bool, access: str) -> bool:
    return not is_guest or access == "read"


def scope_allows(can_read: bool, can_write: bool, access: str) -> bool:
    if access == "read":
        return can_read
    return can_write


def role_allows(role: str, required: str) -> bool:
    if required == "core":
        return role == "core"
    if required == "satellite":
        return role == "satellite"
    return True


def bearer_token(authorization: str | None) -> str | None:
    if authorization is None or not authorization.startswith("Bearer "):
        return None
    return authorization.removeprefix("Bearer ").strip()


def _identity_cap(access: str) -> int:
    if access == "write":
        return WRITE_LIMIT
    return READ_LIMIT


def _source_cap(access: str) -> int:
    if access == "write":
        return SOURCE_WRITE_LIMIT
    return SOURCE_READ_LIMIT


def _window() -> float:
    return float(WINDOW_SECONDS)


def _required_for(name: str) -> str:
    if name in _CORE:
        return "core"
    if name in _SATELLITE:
        return "satellite"
    return "any"


def _blank() -> _Actor:
    return _Actor(
        authenticated=False,
        is_guest=False,
        can_read=False,
        can_write=False,
        api_token_id=None,
        guest_session_id=None,
        user_id=None,
        role=None,
        supplier_id=None,
        user=None,
    )


def _role_text(user: tables.User) -> str:
    role = user.role
    value = getattr(role, "value", None)
    if isinstance(value, str):
        return value
    return str(role)


def _expired(moment: datetime) -> bool:
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=UTC)
    return moment <= datetime.now(UTC)


def _actor_from_user(
    user: tables.User,
    *,
    authenticated: bool,
    is_guest: bool,
    can_read: bool,
    can_write: bool,
    api_token_id: int | None,
    guest_session_id: int | None,
) -> _Actor:
    supplier_id = None if user.supplier_id is None else int(user.supplier_id)
    return _Actor(
        authenticated=authenticated,
        is_guest=is_guest,
        can_read=can_read,
        can_write=can_write,
        api_token_id=api_token_id,
        guest_session_id=guest_session_id,
        user_id=int(user.id),
        role=_role_text(user),
        supplier_id=supplier_id,
        user=user,
    )


def _resolve(session: Session, secret: str | None) -> _Actor:
    if secret is None or secret == "":
        return _blank()
    digest = auth._token_hash(secret)
    token = session.scalar(
        select(tables.ApiToken)
        .where(tables.ApiToken.token_hash == digest)
        .options(joinedload(tables.ApiToken.user))
    )
    if token is not None:
        user = token.user
        live = token.revoked_at is None and not _expired(token.expires_at) and user.is_active
        return _actor_from_user(
            user,
            authenticated=live,
            is_guest=False,
            can_read=bool(token.can_read),
            can_write=bool(token.can_write),
            api_token_id=int(token.id),
            guest_session_id=None,
        )
    if not secret.startswith(_GUEST_PREFIX):
        return _blank()
    row = session.scalar(
        select(tables.UserSession)
        .where(tables.UserSession.token_hash == digest)
        .options(joinedload(tables.UserSession.user).joinedload(tables.User.supplier))
    )
    if row is None:
        return _blank()
    if _expired(row.expires_at):
        with write_transaction(session):
            session.delete(row)
        return _blank()
    user = row.user
    return _actor_from_user(
        user,
        authenticated=user.is_active,
        is_guest=True,
        can_read=True,
        can_write=True,
        api_token_id=None,
        guest_session_id=int(row.id),
    )


def _open_actor(secret: str | None) -> _Actor:
    session = SessionLocal()
    try:
        return _resolve(session, secret)
    finally:
        session.close()


def _log_failure(exc: BaseException, request_id: str) -> None:
    _logger.warning("%s %s", type(exc).__name__, request_id)


def _mint_request_id() -> str:
    return secrets.token_hex(16)


def _plain(value: str, limit: int) -> str:
    return value.replace("\x00", "")[:limit]


def _call_request_id(ctx: Context) -> str:
    del ctx
    held = _active_request_id.get()
    if held:
        return held
    return _mint_request_id()


def _audit_tool(name: str) -> str:
    if name in _REGISTERED:
        return name
    return "unknown"


def _access_for(name: str) -> str:
    if name in WRITE_TOOLS:
        return "write"
    return "read"


def _refused(actor: _Actor, access: str, required: str) -> str | None:
    if not actor.authenticated or actor.user is None:
        return "not_authenticated"
    if not scope_allows(actor.can_read, actor.can_write, access):
        return "forbidden"
    if not guest_may_call(actor.is_guest, access):
        return "forbidden"
    if not role_allows(actor.role or "", required):
        return "forbidden"
    return None


def _tool_failure(message: str, convert_result: bool) -> object:
    if convert_result:
        return CallToolResult(content=[TextContent(type="text", text=message)], is_error=True)
    raise ToolError(message) from None


def _saved_from(actor: _Actor, outcome: str) -> dict[str, object]:
    return {
        "api_token_id": actor.api_token_id,
        "guest_session_id": actor.guest_session_id,
        "user_id": actor.user_id,
        "role": actor.role,
        "supplier_id": actor.supplier_id,
        "outcome": outcome,
    }


def _header_secret(ctx: Context) -> str | None:
    try:
        headers = ctx.headers
    except Exception:
        return None
    if headers is None:
        return None
    raw = headers.get("authorization")
    if not isinstance(raw, str):
        return None
    return bearer_token(raw)


def _presented(ctx: Context) -> str | None:
    held = _request_secret.get()
    if held:
        return held
    header = _header_secret(ctx)
    if header:
        return header
    env = os.environ.get(_TOKEN_ENV)
    if env:
        return env
    return None


def _current_host() -> str:
    shared = _shared_host["value"]
    if shared is not None:
        return shared
    host = _request_host.get()
    if host is not None:
        return host
    return ""


def _prune(stamps: deque[float], now: float) -> None:
    cutoff = now - _window()
    while stamps and stamps[0] <= cutoff:
        stamps.popleft()


def _sweep_locked(now: float) -> None:
    expired: list[tuple[str, str]] = []
    for key, stamps in _hits.items():
        _prune(stamps, now)
        if not stamps:
            expired.append(key)
    for key in expired:
        del _hits[key]


def _evict_expired() -> None:
    with _limit_lock:
        _sweep_locked(time.monotonic())


def _allow(identity: str, source: str, access: str) -> bool:
    grouped = login_limit.source_key(source)
    keys = ((identity, access), ("src:" + grouped, access))
    with _limit_lock:
        now = time.monotonic()
        _sweep_locked(now)
        buckets: list[deque[float]] = []
        for key in keys:
            bucket = _hits.setdefault(key, deque())
            _prune(bucket, now)
            buckets.append(bucket)
        if len(buckets[0]) >= _identity_cap(access):
            return False
        if len(buckets[1]) >= _source_cap(access):
            return False
        for bucket in buckets:
            bucket.append(now)
        return True


def reset_limits() -> None:
    with _limit_lock:
        _hits.clear()
    _shared_host["value"] = None


def use_source(host: str | None) -> None:
    _shared_host["value"] = host


def _identity_key(actor: _Actor) -> str:
    if actor.api_token_id is not None:
        return f"token:{actor.api_token_id}"
    return f"guest:{actor.guest_session_id}"


def _outcome_for(code: str) -> str:
    if code in _DIRECT:
        return code
    return "error:" + code


def record_call(
    session: Session,
    *,
    api_token_id: int | None,
    guest_session_id: int | None,
    user_id: int | None,
    role: str | None,
    supplier_id: int | None,
    tool: str,
    access: str,
    outcome: str,
    request_id: str,
    preserve: bool = False,
) -> None:
    tool = _plain(tool, 80) or "unknown"
    outcome = _plain(outcome, 80) or "error:internal"
    request_id = _plain(request_id, 80) or _mint_request_id()
    if role is not None:
        role = _plain(role, 32) or None
    if access not in {"read", "write"}:
        access = "read"
    if not preserve:
        session.rollback()
    session.add(
        tables.McpCallLog(
            api_token_id=api_token_id,
            guest_session_id=guest_session_id,
            user_id=user_id,
            role=role,
            tenant=DEPLOYMENT_TENANT,
            supplier_id=supplier_id,
            tool=tool,
            access=access,
            outcome=outcome,
            request_id=request_id,
        )
    )
    session.commit()


def _store(
    session: Session,
    saved: dict[str, object],
    tool: str,
    access: str,
    request_id: str,
    preserve: bool = False,
) -> None:
    api_token_id = saved["api_token_id"]
    guest_session_id = saved["guest_session_id"]
    user_id = saved["user_id"]
    role = saved["role"]
    supplier_id = saved["supplier_id"]
    outcome = saved["outcome"]
    if (
        api_token_id is None
        and guest_session_id is None
        and user_id is None
        and role is None
        and supplier_id is None
        and outcome == "not_authenticated"
    ):
        record_call(
            session,
            api_token_id=None,
            guest_session_id=None,
            user_id=None,
            role=None,
            supplier_id=None,
            tool=tool,
            access=access,
            outcome="not_authenticated",
            request_id=request_id,
        )
        return
    if not isinstance(outcome, str):
        outcome = "error:internal"
    record_call(
        session,
        api_token_id=api_token_id if isinstance(api_token_id, int) else None,
        guest_session_id=guest_session_id if isinstance(guest_session_id, int) else None,
        user_id=user_id if isinstance(user_id, int) else None,
        role=role if isinstance(role, str) else None,
        supplier_id=supplier_id if isinstance(supplier_id, int) else None,
        tool=tool,
        access=access,
        outcome=outcome,
        request_id=request_id,
        preserve=preserve,
    )


def _audit_saved(saved: dict[str, object], tool: str, access: str, request_id: str) -> None:
    session = SessionLocal()
    try:
        _store(session, saved, tool, access, request_id)
    finally:
        session.close()


def _safe_audit(actor: _Actor, tool: str, access: str, outcome: str, request_id: str) -> None:
    try:
        _audit_saved(_saved_from(actor, outcome), tool, access, request_id)
    except Exception as exc:
        _log_failure(exc, request_id)


def _dump(value: object) -> dict[str, object]:
    if value is None:
        return {}
    if isinstance(value, BaseModel):
        dumped = value.model_dump(mode="json")
        if isinstance(dumped, dict):
            return dumped
    if isinstance(value, list):
        items: list[object] = []
        for item in value:
            if isinstance(item, BaseModel):
                items.append(item.model_dump(mode="json"))
            else:
                items.append(item)
        return {"items": items}
    if isinstance(value, dict):
        return value
    return {"result": value}


def _validation() -> DomainError:
    return DomainError(422, "validation", "validation")


def _optional_int(data: dict[str, object], key: str) -> int | None:
    if key not in data or data[key] is None:
        return None
    value = data[key]
    if isinstance(value, bool) or not isinstance(value, int):
        raise _validation()
    return value


def _need(data: dict[str, object], key: str) -> int:
    value = _optional_int(data, key)
    if value is None:
        raise _validation()
    return value


def _flag(data: dict[str, object], key: str, default: bool) -> bool:
    if key not in data or data[key] is None:
        return default
    value = data[key]
    if isinstance(value, bool):
        return value
    raise _validation()


def _optional_flag(data: dict[str, object], key: str) -> bool | None:
    if key not in data or data[key] is None:
        return None
    value = data[key]
    if isinstance(value, bool):
        return value
    raise _validation()


def _text(data: dict[str, object], key: str) -> str | None:
    if key not in data or data[key] is None:
        return None
    value = data[key]
    if isinstance(value, str):
        return value
    raise _validation()


def _ints(data: dict[str, object], key: str) -> list[int] | None:
    if key not in data or data[key] is None:
        return None
    value = data[key]
    if isinstance(value, bool):
        raise _validation()
    if isinstance(value, int):
        return [value]
    if not isinstance(value, list):
        raise _validation()
    found: list[int] = []
    for item in value:
        if isinstance(item, bool) or not isinstance(item, int):
            raise _validation()
        found.append(item)
    return found


def _enums(data: dict[str, object], key: str, kind: type) -> list[object] | None:
    if key not in data or data[key] is None:
        return None
    value = data[key]
    items = [value] if isinstance(value, str) else value
    if not isinstance(items, list):
        raise _validation()
    try:
        return [kind(item) for item in items]
    except ValueError:
        raise _validation() from None


def _day(data: dict[str, object], key: str) -> date | None:
    if key not in data or data[key] is None:
        return None
    value = data[key]
    if not isinstance(value, str):
        raise _validation()
    try:
        return date.fromisoformat(value)
    except ValueError:
        raise _validation() from None


def _model(kind: type[BaseModel], data: dict[str, object]) -> BaseModel:
    nested = data.get("payload")
    source = nested if isinstance(nested, dict) else data
    return kind.model_validate(source)


def _note(data: dict[str, object]) -> str:
    try:
        parsed = schemas.PrivateNoteCreate.model_validate({"body": data.get("body")})
    except ValidationError:
        raise _validation() from None
    return parsed.body


def _mode(data: dict[str, object]) -> schemas.ReceivingMode | None:
    if "mode" not in data:
        raise _validation()
    if data["mode"] is None:
        return None
    try:
        return schemas.ReceivingMode(str(data["mode"]))
    except ValueError:
        raise _validation() from None


def _ranged(rule: TypeAdapter[int], data: dict[str, object], key: str, default: int) -> int:
    value = _optional_int(data, key)
    if value is None:
        return default
    return rule.validate_python(value)


def _limit(data: dict[str, object]) -> int:
    return _ranged(_LIMIT_RANGE, data, "limit", 50)


def _offset(data: dict[str, object]) -> int:
    return _ranged(_OFFSET_RANGE, data, "offset", 0)


def _months(data: dict[str, object]) -> int:
    return _ranged(_MONTHS_RANGE, data, "months", 6)


def _group(data: dict[str, object]) -> schemas.SpendGroupBy:
    value = data.get("group_by")
    if not isinstance(value, str):
        raise _validation()
    try:
        return schemas.SpendGroupBy(value)
    except ValueError:
        raise _validation() from None


def _list_body(
    session: Session,
    user: tables.User,
    q: str | None,
    include_inactive: bool,
    is_active: bool | None,
    limit: int,
    offset: int,
) -> object:
    listed = suppliers.list_suppliers(session, user, q, include_inactive, is_active, limit, offset)
    return listed


def _call(name: str, session: Session, user: tables.User, data: dict[str, object]) -> object:
    limit = _limit(data)
    offset = _offset(data)
    if name == "get_supplier":
        return suppliers.get_supplier(session, user, _need(data, "supplier_id"))
    if name == "list_products":
        return products.list_products(
            session,
            _text(data, "q"),
            _ints(data, "supplier_id"),
            _flag(data, "include_inactive", False),
            _optional_flag(data, "is_active"),
            limit,
            offset,
        )
    if name == "get_product":
        return products.get_product(session, _need(data, "product_id"))
    if name == "list_product_purchase_order_lines":
        return products.list_product_purchase_order_lines(
            session,
            _need(data, "product_id"),
            _enums(data, "status", schemas.PurchaseOrderStatus),
            _flag(data, "open_only", False),
            limit,
            offset,
        )
    if name == "compare_product_suppliers":
        return comparison.compare_product_suppliers(
            session,
            user,
            _need(data, "product_id"),
            _day(data, "as_of"),
        )
    if name == "list_warehouses":
        return warehouses.list_warehouses(
            session,
            _flag(data, "include_inactive", False),
            _optional_flag(data, "is_active"),
            limit,
            offset,
        )
    if name == "get_warehouse":
        return warehouses.get_warehouse(session, _need(data, "warehouse_id"))
    if name == "list_shipping_methods":
        return shipping_methods.list_shipping_methods(
            session,
            user,
            _flag(data, "include_inactive", False),
            _enums(data, "mode", schemas.ShippingMode),
            _optional_flag(data, "is_default"),
            _optional_flag(data, "is_active"),
            limit,
            offset,
        )
    if name == "get_shipping_method":
        return shipping_methods.get_shipping_method(
            session, user, _need(data, "shipping_method_id")
        )
    if name == "list_approved_suppliers":
        return approved_suppliers.list_approved_suppliers(
            session,
            user,
            _ints(data, "product_id"),
            _ints(data, "supplier_id"),
            _ints(data, "shipping_method_id"),
            _flag(data, "include_inactive", False),
            _optional_flag(data, "is_active"),
            limit,
            offset,
        )
    if name == "list_lead_times":
        return lead_times.list_lead_times(
            session,
            user,
            _optional_int(data, "supplier_id"),
            _optional_int(data, "product_id"),
        )
    if name == "list_purchase_orders":
        return purchase_orders.list_purchase_orders(
            session,
            user,
            _enums(data, "status", schemas.PurchaseOrderStatus),
            _enums(data, "promise_status", schemas.PromiseStatus),
            _ints(data, "supplier_id"),
            _ints(data, "warehouse_id"),
            _ints(data, "shipping_method_id"),
            limit,
            offset,
        )
    if name == "get_purchase_order":
        return purchase_orders.get_purchase_order(session, user, _need(data, "purchase_order_id"))
    if name == "list_goods_receipts":
        return goods_receipts.list_goods_receipts(
            session,
            user,
            _ints(data, "purchase_order_id"),
            _ints(data, "warehouse_id"),
            limit,
            offset,
        )
    if name == "get_goods_receipt":
        return goods_receipts.get_goods_receipt(session, user, _need(data, "goods_receipt_id"))
    if name == "list_shipments":
        return shipments.list_shipments(
            session,
            user,
            _ints(data, "purchase_order_id"),
            _ints(data, "supplier_id"),
            _ints(data, "shipping_method_id"),
            _enums(data, "status", schemas.ShipmentStatus),
            limit,
            offset,
        )
    if name == "get_shipment":
        return shipments.get_shipment(session, user, _need(data, "shipment_id"))
    if name == "list_change_requests":
        return change_requests.list_change_requests(
            session,
            user,
            _need(data, "purchase_order_id"),
            _enums(data, "field", schemas.ChangeField),
            _enums(data, "status", schemas.ChangeRequestStatus),
            _enums(data, "proposed_by_role", schemas.UserRole),
            _ints(data, "supplier_id"),
            limit,
            offset,
        )
    if name == "list_nonconformances":
        return nonconformances.list_nonconformances(
            session,
            user,
            _enums(data, "status", schemas.NonconformanceStatus),
            _ints(data, "supplier_id"),
            _ints(data, "product_id"),
            limit,
            offset,
        )
    if name == "list_supplier_certificates":
        return certificates.list_supplier_certificates(
            session,
            user,
            _ints(data, "supplier_id"),
            _enums(data, "status", schemas.CertificateStatus),
            limit,
            offset,
        )
    if name == "list_inventory":
        return inventory.list_inventory(
            session,
            _ints(data, "warehouse_id"),
            _ints(data, "product_id"),
            _text(data, "q"),
            _optional_flag(data, "below_reorder_only"),
            limit,
            offset,
        )
    if name == "list_inventory_movements":
        return inventory.list_inventory_movements(
            session,
            _ints(data, "product_id"),
            _ints(data, "warehouse_id"),
            _enums(data, "movement_type", schemas.MovementType),
            limit,
            offset,
        )
    if name == "list_scorecards":
        return scorecards.list_scorecards(
            session,
            user,
            _day(data, "as_of"),
            _ints(data, "supplier_id"),
            _optional_flag(data, "low_confidence"),
            limit,
            offset,
        )
    if name == "get_scorecard":
        return scorecards.get_scorecard(
            session, user, _need(data, "supplier_id"), _day(data, "as_of")
        )
    if name == "get_scoring_weights":
        return scoring_weights.get_scoring_weights(session, user)
    if name == "list_scoring_weight_audit":
        return scoring_weights.list_scoring_weight_audit(
            session,
            user,
            _enums(data, "dimension", schemas.ScoringDimension),
            limit,
            offset,
        )
    if name == "report_supplier_ranking":
        return reports.report_supplier_ranking(session, user, _day(data, "as_of"))
    if name == "report_on_time_trend":
        return reports.report_on_time_trend(session, user, _day(data, "as_of"), _months(data))
    if name == "report_lead_time_distribution":
        return reports.report_lead_time_distribution(session, user, _day(data, "as_of"))
    if name == "report_open_po_aging":
        return reports.report_open_po_aging(session, user, _day(data, "as_of"))
    if name == "report_spend":
        return reports.report_spend(session, user, _day(data, "as_of"), _group(data))
    if name == "list_supplier_private_notes":
        return private_notes.list_for_supplier(session, user, _need(data, "supplier_id"))
    if name == "list_purchase_order_private_notes":
        return private_notes.list_for_purchase_order(
            session, user, _need(data, "purchase_order_id")
        )
    if name == "get_receiving_settings":
        return receiving_modes.get_settings(session, user)
    if name == "list_supplier_receiving_modes":
        return receiving_modes.list_supplier_modes(session, user)
    if name == "get_purchase_order_receiving_mode":
        return receiving_modes.resolved_for_purchase_order(
            session, user, _need(data, "purchase_order_id")
        )
    if name == "create_supplier":
        return suppliers.create_supplier(session, _model(schemas.SupplierCreate, data))
    if name == "update_supplier":
        return suppliers.update_supplier(
            session, _need(data, "supplier_id"), _model(schemas.SupplierUpdate, data)
        )
    if name == "create_product":
        return products.create_product(session, _model(schemas.ProductCreate, data))
    if name == "update_product":
        return products.update_product(
            session, _need(data, "product_id"), _model(schemas.ProductUpdate, data)
        )
    if name == "create_shipping_method":
        return shipping_methods.create_shipping_method(
            session, _model(schemas.ShippingMethodCreate, data)
        )
    if name == "update_shipping_method":
        return shipping_methods.update_shipping_method(
            session,
            _need(data, "shipping_method_id"),
            _model(schemas.ShippingMethodUpdate, data),
        )
    if name == "create_approved_supplier":
        return approved_suppliers.create_approved_supplier(
            session, user, _model(schemas.ApprovedSupplierCreate, data)
        )
    if name == "update_approved_supplier":
        return approved_suppliers.update_approved_supplier(
            session,
            user,
            _need(data, "approved_supplier_id"),
            _model(schemas.ApprovedSupplierUpdate, data),
        )
    if name == "upsert_lead_time":
        return lead_times.upsert_lead_time(session, user, _model(schemas.LeadTimeUpsert, data))
    if name == "delete_lead_time":
        return lead_times.delete_lead_time(session, user, _need(data, "lead_time_id"))
    if name == "create_purchase_order":
        return purchase_orders.create_purchase_order(
            session, _model(schemas.PurchaseOrderCreate, data)
        )
    if name == "update_purchase_order":
        return purchase_orders.update_purchase_order(
            session,
            _need(data, "purchase_order_id"),
            _model(schemas.PurchaseOrderCreate, data),
        )
    if name == "submit_purchase_order":
        return purchase_orders.submit_purchase_order(
            session, _need(data, "purchase_order_id"), user
        )
    if name == "cancel_purchase_order":
        return purchase_orders.cancel_purchase_order(session, _need(data, "purchase_order_id"))
    if name == "create_goods_receipt":
        return goods_receipts.create_goods_receipt(
            session,
            user,
            _need(data, "purchase_order_id"),
            _model(schemas.GoodsReceiptCreate, data),
        )
    if name == "create_goods_receipt_correction":
        return goods_receipts.create_goods_receipt_correction(
            session,
            user,
            _need(data, "goods_receipt_id"),
            _model(schemas.GoodsReceiptCorrectionCreate, data),
        )
    if name == "confirm_purchase_order_promise":
        return change_requests.confirm_purchase_order_promise(
            session,
            user,
            _need(data, "purchase_order_id"),
            _model(schemas.PromiseConfirmation, data),
        )
    if name == "create_shipment":
        return shipments.create_shipment(
            session,
            user,
            _need(data, "purchase_order_id"),
            _model(schemas.ShipmentCreate, data),
        )
    if name == "cancel_shipment":
        return shipments.cancel_shipment(session, user, _need(data, "shipment_id"))
    if name == "create_change_request":
        return change_requests.create_change_request(
            session,
            user,
            _need(data, "purchase_order_id"),
            _model(schemas.ChangeRequestCreate, data),
        )
    if name == "accept_change_request":
        return change_requests.accept_change_request(
            session,
            user,
            _need(data, "change_request_id"),
            _model(schemas.ChangeDecision, data),
        )
    if name == "reject_change_request":
        return change_requests.reject_change_request(
            session,
            user,
            _need(data, "change_request_id"),
            _model(schemas.ChangeDecision, data),
        )
    if name == "withdraw_change_request":
        return change_requests.withdraw_change_request(
            session, user, _need(data, "change_request_id")
        )
    if name == "create_nonconformance":
        return nonconformances.create_nonconformance(
            session, user, _model(schemas.NonconformanceCreate, data)
        )
    if name == "respond_nonconformance":
        return nonconformances.respond_nonconformance(
            session,
            user,
            _need(data, "nonconformance_id"),
            _model(schemas.NonconformanceResponse, data),
        )
    if name == "close_nonconformance":
        return nonconformances.close_nonconformance(session, user, _need(data, "nonconformance_id"))
    if name == "create_supplier_certificate":
        return certificates.create_supplier_certificate(
            session, user, _model(schemas.SupplierCertificateCreate, data)
        )
    if name == "update_supplier_certificate":
        return certificates.update_supplier_certificate(
            session,
            user,
            _need(data, "certificate_id"),
            _model(schemas.SupplierCertificateUpdate, data),
        )
    if name == "update_scoring_weights":
        return scoring_weights.update_scoring_weights(
            session, user, _model(schemas.ScoringWeightsUpdate, data)
        )
    if name == "reset_scoring_weights":
        return scoring_weights.reset_scoring_weights(session, user)
    if name == "update_receiving_settings":
        return receiving_modes.update_settings(
            session, user, _model(schemas.ReceivingSettingsUpdate, data)
        )
    if name == "set_supplier_receiving_mode":
        return receiving_modes.set_supplier_mode(
            session, user, _need(data, "supplier_id"), _mode(data)
        )
    if name == "create_supplier_private_note":
        return private_notes.create_for_supplier(
            session, user, _need(data, "supplier_id"), _note(data)
        )
    if name == "create_purchase_order_private_note":
        return private_notes.create_for_purchase_order(
            session, user, _need(data, "purchase_order_id"), _note(data)
        )
    raise KeyError(name)


def _remember(saved: dict[str, object], actor: _Actor) -> None:
    saved["api_token_id"] = actor.api_token_id
    saved["guest_session_id"] = actor.guest_session_id
    saved["user_id"] = actor.user_id
    saved["role"] = actor.role
    saved["supplier_id"] = actor.supplier_id


def _execute(
    tool: str,
    access: str,
    required: str,
    ctx: Context,
    action: Callable[[Session, tables.User], object],
) -> dict[str, object]:
    request_id = _call_request_id(ctx)
    secret = _presented(ctx)
    session = SessionLocal()
    saved: dict[str, object] = {
        "api_token_id": None,
        "guest_session_id": None,
        "user_id": None,
        "role": None,
        "supplier_id": None,
        "outcome": "error:internal",
    }
    preserve = False
    original_commit = session.commit

    def _flush() -> None:
        session.flush()

    try:
        try:
            actor = _resolve(session, secret)
        except Exception as exc:
            _log_failure(exc, request_id)
            raise ToolError("internal") from None
        _remember(saved, actor)
        if not actor.authenticated or actor.user is None:
            saved["outcome"] = "not_authenticated"
            raise ToolError("not_authenticated")
        if not scope_allows(actor.can_read, actor.can_write, access):
            saved["outcome"] = "forbidden"
            raise ToolError("forbidden")
        if not guest_may_call(actor.is_guest, access):
            saved["outcome"] = "forbidden"
            raise ToolError("forbidden")
        if not role_allows(actor.role or "", required):
            saved["outcome"] = "forbidden"
            raise ToolError("forbidden")
        if _active_request_id.get() is None and not _allow(
            _identity_key(actor), _current_host(), access
        ):
            limited = DomainError(429, "rate_limited", "Too many requests. Try again later.")
            saved["outcome"] = limited.code
            raise ToolError(limited.code) from None
        session.commit = _flush
        try:
            if _wrong_arguments.get():
                raise _validation()
            produced = action(session, actor.user)
        except DomainError as exc:
            saved["outcome"] = _outcome_for(exc.code)
            raise ToolError(exc.code) from None
        except ValidationError:
            invalid = DomainError(422, "validation", "validation")
            saved["outcome"] = "error:" + invalid.code
            raise ToolError(invalid.code) from None
        except Exception as exc:
            _log_failure(exc, request_id)
            raise ToolError("internal") from None
        finally:
            session.commit = original_commit
        saved["outcome"] = "ok"
        try:
            dumped = _dump(produced)
        except Exception as exc:
            _log_failure(exc, request_id)
            saved["outcome"] = "error:internal"
            raise ToolError("internal") from None
        preserve = True
        return dumped
    finally:
        session.commit = original_commit
        try:
            _store(session, saved, tool, access, request_id, preserve=preserve)
        finally:
            session.close()


@server.tool(name="list_suppliers", description="list suppliers")
def list_suppliers_tool(
    ctx: Context,
    q: str | None = None,
    include_inactive: bool = False,
    is_active: bool | None = None,
    limit: Annotated[Limit, Strict()] = 50,
    offset: Annotated[Offset, Strict()] = 0,
) -> dict[str, object]:
    def action(session: Session, user: tables.User) -> object:
        return _list_body(session, user, q, include_inactive, is_active, limit, offset)

    return _execute("list_suppliers", "read", "any", ctx, action)


def _register(name: str, access: str) -> None:
    required = _required_for(name)

    def handler(ctx: Context, body: dict[str, object] | None = None) -> dict[str, object]:
        def action(session: Session, user: tables.User) -> object:
            return _call(name, session, user, body or {})

        return _execute(name, access, required, ctx, action)

    server.add_tool(handler, name=name, description=name.replace("_", " "))


for _name in READ_TOOLS:
    if _name != "list_suppliers":
        _register(_name, "read")

for _name in WRITE_TOOLS:
    _register(_name, "write")


_delegate_call = server._tool_manager.call_tool


async def _call_with_audit(
    name: str,
    arguments: dict[str, object],
    context: Context,
    convert_result: bool = False,
) -> object:
    _evict_expired()
    request_id = _mint_request_id()
    tool = _audit_tool(name)
    access = _access_for(name)
    required = _required_for(name) if name in _REGISTERED else "any"
    try:
        actor = _open_actor(_presented(context))
    except Exception as exc:
        _log_failure(exc, request_id)
        _safe_audit(_blank(), tool, access, "error:internal", request_id)
        return _tool_failure("internal", convert_result)
    refusal = _refused(actor, access, required)
    if refusal != "not_authenticated" and not _allow(_identity_key(actor), _current_host(), access):
        refusal = "rate_limited"
    if refusal is not None:
        _safe_audit(actor, tool, access, refusal, request_id)
        return _tool_failure(refusal, convert_result)
    if name not in _REGISTERED:
        _safe_audit(actor, tool, access, "error:unknown", request_id)
        return _tool_failure("unknown", convert_result)
    token = _active_request_id.set(request_id)
    try:
        try:
            return await _delegate_call(name, arguments, context, convert_result=convert_result)
        except ToolError as exc:
            if isinstance(exc.__cause__, ValidationError):
                _safe_audit(actor, tool, access, "error:validation", request_id)
                return _tool_failure("validation", convert_result)
            raise
    finally:
        _active_request_id.reset(token)


server._tool_manager.call_tool = _call_with_audit


def build_http_app():
    return server.streamable_http_app(
        streamable_http_path="/",
        json_response=True,
        stateless_http=True,
        transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False),
    )


def _json_object(body: bytes) -> dict[str, object] | None:
    try:
        payload = json.loads(body)
    except Exception:
        return None
    if isinstance(payload, dict):
        return payload
    return None


def _tool_call_parts(body: bytes) -> tuple[str, str, str] | None:
    payload = _json_object(body)
    if payload is None or payload.get("method") != "tools/call":
        return None
    params = payload.get("params")
    name = ""
    if isinstance(params, dict):
        raw_name = params.get("name")
        if isinstance(raw_name, str):
            name = raw_name
    access = _access_for(name)
    return _audit_tool(name), access, _mint_request_id()


def _without_wrong_arguments(body: bytes) -> bytes | None:
    payload = _json_object(body)
    if payload is None or payload.get("method") != "tools/call":
        return None
    params = payload.get("params")
    if not isinstance(params, dict) or isinstance(params.get("arguments"), dict | None):
        return None
    return json.dumps({**payload, "params": {**params, "arguments": {}}}).encode()


def _result_code(body: bytes) -> str | None:
    payload = _json_object(body)
    if payload is None:
        return None
    result = payload.get("result")
    if not isinstance(result, dict):
        return None
    if result.get("isError") is not True and result.get("is_error") is not True:
        return None
    content = result.get("content")
    if not isinstance(content, list):
        return None
    texts: list[str] = []
    for block in content:
        if not isinstance(block, dict):
            continue
        text = block.get("text")
        if isinstance(text, str):
            texts.append(text)
    if not texts:
        return None
    code = "\n".join(texts).rsplit(": ", 1)[-1].strip()
    if code not in _STATUS_FOR_CODE:
        return None
    return code


def _rpc_error(body: bytes, message: str) -> bytes:
    rpc_id: object = None
    payload = _json_object(body)
    if payload is not None and "id" in payload:
        candidate = payload.get("id")
        if isinstance(candidate, str) or (
            isinstance(candidate, int) and not isinstance(candidate, bool)
        ):
            rpc_id = candidate
    return json.dumps(
        {"jsonrpc": "2.0", "id": rpc_id, "error": {"code": -32603, "message": message}},
        separators=(",", ":"),
    ).encode()


def _with_length(headers: object, size: int) -> list[tuple[bytes, bytes]]:
    kept: list[tuple[bytes, bytes]] = []
    if isinstance(headers, list):
        for item in headers:
            if not isinstance(item, tuple | list) or len(item) < 2:
                continue
            name = item[0]
            value = item[1]
            if not isinstance(name, bytes) or not isinstance(value, bytes):
                continue
            if name.lower() == b"content-length":
                continue
            kept.append((name, value))
    kept.append((b"content-length", str(size).encode("ascii")))
    return kept


def _declared_too_large(scope: Scope) -> bool:
    headers = scope.get("headers")
    if not isinstance(headers, list):
        return False
    for item in headers:
        if not isinstance(item, tuple | list) or len(item) < 2:
            continue
        name = item[0]
        value = item[1]
        if not isinstance(name, bytes) or not isinstance(value, bytes):
            continue
        if name.lower() != b"content-length":
            continue
        try:
            return int(value) > _MAX_BODY
        except ValueError:
            return False
    return False


async def _drain(receive: Receive, message: dict[str, object]) -> None:
    while message.get("more_body", False):
        message = await receive()
        if message["type"] != "http.request":
            return


async def _read_body(receive: Receive) -> bytes | None:
    chunks: list[bytes] = []
    total = 0
    while True:
        message = await receive()
        if message["type"] != "http.request":
            break
        chunk = message.get("body", b"")
        if isinstance(chunk, bytes) and chunk:
            if total + len(chunk) > _MAX_BODY:
                await _drain(receive, message)
                return None
            total += len(chunk)
            chunks.append(chunk)
        if not message.get("more_body", False):
            break
    return b"".join(chunks)


def _replay(body: bytes, upstream: Receive) -> Receive:
    sent = False

    async def receive() -> dict[str, object]:
        nonlocal sent
        if sent:
            return await upstream()
        sent = True
        return {"type": "http.request", "body": body, "more_body": False}

    return receive


def _mapped_send(send: Send) -> Send:
    start: dict[str, object] | None = None
    chunks: list[bytes] = []

    async def wrapped(message: dict[str, object]) -> None:
        nonlocal start
        kind = message["type"]
        if kind == "http.response.start":
            start = message
            return
        if kind == "http.response.body":
            chunk = message.get("body", b"")
            if isinstance(chunk, bytes) and chunk:
                chunks.append(chunk)
            if message.get("more_body"):
                return
            payload = b"".join(chunks)
            current = dict(start or {"type": "http.response.start", "status": 200, "headers": []})
            code = _result_code(payload)
            if code is not None:
                current["status"] = _STATUS_FOR_CODE[code]
                payload = _rpc_error(payload, code)
                current["headers"] = _with_length(current.get("headers"), len(payload))
            await send(current)
            await send({"type": "http.response.body", "body": payload, "more_body": False})
            return
        await send(message)

    return wrapped


async def _json_status(
    scope: Scope,
    receive: Receive,
    send: Send,
    status: int,
    code: str,
    message: str,
) -> None:
    response = JSONResponse(status_code=status, content={"code": code, "message": message})
    await response(scope, receive, send)


async def _unauthorized(scope: Scope, receive: Receive, send: Send) -> None:
    await _json_status(scope, receive, send, 401, "not_authenticated", "Authentication required")


def _forward(scope: Scope) -> dict[str, object]:
    forwarded = dict(scope)
    forwarded["path"] = "/"
    forwarded["raw_path"] = b"/"
    return forwarded


class _HttpEndpoint:
    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await scope["app"].state.mcp_http(scope, receive, send)
            return
        _evict_expired()
        request = Request(scope)
        authorization = request.headers.get("authorization")
        if bearer_token(authorization) is None:
            if _declared_too_large(scope):
                await _unauthorized(scope, receive, send)
                return
            body = await _read_body(receive)
            if body is not None:
                parts = _tool_call_parts(body)
                if parts is not None:
                    tool, access, request_id = parts
                    _safe_audit(_blank(), tool, access, "not_authenticated", request_id)
            await _unauthorized(scope, receive, send)
            return
        if _declared_too_large(scope):
            await _json_status(scope, receive, send, 413, "validation", "validation")
            return
        body = await _read_body(receive)
        if body is None:
            await _json_status(scope, receive, send, 413, "validation", "validation")
            return
        emptied = _without_wrong_arguments(body)
        replay = _replay(body if emptied is None else emptied, receive)
        secret = bearer_token(authorization)
        if secret is None:
            await scope["app"].state.mcp_http(_forward(scope), replay, send)
            return
        try:
            actor = _open_actor(secret)
        except Exception as exc:
            parts = _tool_call_parts(body)
            request_id = parts[2] if parts is not None else _mint_request_id()
            _log_failure(exc, request_id)
            if parts is not None:
                _safe_audit(_blank(), parts[0], parts[1], "error:internal", request_id)
            await _json_status(scope, replay, send, 500, "internal", "internal")
            return
        if not actor.authenticated:
            parts = _tool_call_parts(body)
            if parts is not None:
                _safe_audit(actor, parts[0], parts[1], "not_authenticated", parts[2])
            await _unauthorized(scope, replay, send)
            return
        peer = ""
        if request.client is not None:
            peer = request.client.host
        secret_token = _request_secret.set(secret)
        host_token = _request_host.set(peer)
        wrong_token = _wrong_arguments.set(emptied is not None)
        try:
            await scope["app"].state.mcp_http(_forward(scope), replay, _mapped_send(send))
        finally:
            _request_secret.reset(secret_token)
            _request_host.reset(host_token)
            _wrong_arguments.reset(wrong_token)


http_endpoint = _HttpEndpoint()


if __name__ == "__main__":
    server.run()
