import threading
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import anyio
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app import mcp_server
from app.api.routes import (
    approved_suppliers,
    auth,
    change_requests,
    comparison,
    demo,
    goods_receipts,
    health,
    inventory,
    lead_times,
    nonconformances,
    private_notes,
    products,
    purchase_orders,
    receiving_settings,
    rejection_reasons,
    reports,
    scorecards,
    scoring_weights,
    shipments,
    shipping_methods,
    supplier_certificates,
    supplier_public_keys,
    suppliers,
    warehouses,
)
from app.config import Settings, get_settings
from app.errors import DomainError
from app.login_limit import LoginLimiter
from app.schemas import ErrorResponse


def domain_error_handler(_request: Request, exc: DomainError) -> JSONResponse:
    body = ErrorResponse(code=exc.code, message=exc.message)
    return JSONResponse(status_code=exc.status_code, content=body.model_dump())


def not_implemented_handler(_request: Request, exc: NotImplementedError) -> JSONResponse:
    message = str(exc).strip() or "not implemented"
    body = ErrorResponse(code="not_implemented", message=message)
    return JSONResponse(status_code=501, content=body.model_dump())


class _McpGate:
    def __init__(self) -> None:
        self.condition = threading.Condition()
        self.depth = 0
        self.stopping = False
        self.needs_new = False


def _mcp_enter(gate: _McpGate) -> tuple[bool, bool]:
    with gate.condition:
        while gate.stopping:
            gate.condition.wait()
        gate.depth += 1
        owner = gate.depth == 1
        return owner, owner and gate.needs_new


def _mcp_stop(gate: _McpGate) -> None:
    with gate.condition:
        gate.stopping = True
        while gate.depth > 1:
            gate.condition.wait()


def _mcp_leave(gate: _McpGate, *, owner: bool) -> None:
    with gate.condition:
        gate.depth -= 1
        if owner:
            gate.stopping = False
            gate.needs_new = True
        gate.condition.notify_all()


@asynccontextmanager
async def _lifespan(application: FastAPI) -> AsyncIterator[None]:
    gate: _McpGate = application.state.mcp_gate
    owner, rebuild = _mcp_enter(gate)
    try:
        if owner:
            if rebuild:
                application.state.mcp_http = mcp_server.build_http_app()
            inner = application.state.mcp_http
            async with inner.router.lifespan_context(inner):
                try:
                    yield
                finally:
                    await anyio.to_thread.run_sync(_mcp_stop, gate)
        else:
            yield
    finally:
        _mcp_leave(gate, owner=owner)


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    application = FastAPI(
        title="Hansere API",
        version="0.1.0",
        separate_input_output_schemas=False,
        lifespan=_lifespan,
    )
    application.state.mcp_gate = _McpGate()
    application.state.mcp_http = mcp_server.build_http_app()
    application.add_route(mcp_server.HTTP_PATH, mcp_server.http_endpoint)
    application.add_exception_handler(DomainError, domain_error_handler)
    application.add_exception_handler(NotImplementedError, not_implemented_handler)
    application.state.settings = settings
    application.state.login_limiter = LoginLimiter(
        settings.login_failure_window_seconds,
        settings.login_failures_per_source,
        settings.login_failures_per_account,
        settings.demo_logins_per_source,
    )
    for route_module in (
        health,
        auth,
        suppliers,
        products,
        warehouses,
        shipping_methods,
        approved_suppliers,
        lead_times,
        purchase_orders,
        goods_receipts,
        rejection_reasons,
        shipments,
        change_requests,
        nonconformances,
        supplier_certificates,
        supplier_public_keys,
        inventory,
        scorecards,
        scoring_weights,
        comparison,
        reports,
        private_notes,
        receiving_settings,
    ):
        application.include_router(route_module.router, prefix="/api")
    if settings.hansere_demo_login:
        application.include_router(demo.router, prefix="/api")
    return application


app = create_app()
