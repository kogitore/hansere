from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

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


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    application = FastAPI(
        title="Hansere API",
        version="0.1.0",
        separate_input_output_schemas=False,
    )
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
