from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.params import Flag, Limit, Offset
from app.api.responses import ERROR_401, ERROR_403, ERROR_404, ERROR_409
from app.auth import current_user, require_core
from app.db import get_session
from app.schemas import (
    Page,
    ShippingMethod,
    ShippingMethodCreate,
    ShippingMethodUpdate,
    ShippingMode,
)
from app.services import shipping_methods

router = APIRouter(prefix="/shipping-methods", tags=["shipping-methods"])


@router.get(
    "",
    operation_id="list_shipping_methods",
    response_model=Page[ShippingMethod],
    responses=ERROR_401,
)
def list_shipping_methods(
    user: Annotated[object, Depends(current_user)],
    include_inactive: bool = False,
    mode: Annotated[list[ShippingMode] | None, Query()] = None,
    is_default: Flag = None,
    is_active: Flag = None,
    limit: Limit = 20,
    offset: Offset = 0,
    session: Session = Depends(get_session),
) -> Page[ShippingMethod]:
    return shipping_methods.list_shipping_methods(
        session,
        user,
        include_inactive,
        mode,
        is_default,
        is_active,
        limit,
        offset,
    )


@router.post(
    "",
    operation_id="create_shipping_method",
    response_model=ShippingMethod,
    status_code=201,
    responses={**ERROR_401, **ERROR_403, **ERROR_409},
)
def create_shipping_method(
    payload: ShippingMethodCreate,
    _user: Annotated[object, Depends(require_core)],
    session: Session = Depends(get_session),
) -> ShippingMethod:
    return shipping_methods.create_shipping_method(session, payload)


@router.get(
    "/{shipping_method_id}",
    operation_id="get_shipping_method",
    response_model=ShippingMethod,
    responses={**ERROR_401, **ERROR_404},
)
def get_shipping_method(
    shipping_method_id: int,
    user: Annotated[object, Depends(current_user)],
    session: Session = Depends(get_session),
) -> ShippingMethod:
    return shipping_methods.get_shipping_method(session, user, shipping_method_id)


@router.patch(
    "/{shipping_method_id}",
    operation_id="update_shipping_method",
    response_model=ShippingMethod,
    responses={**ERROR_401, **ERROR_403, **ERROR_404, **ERROR_409},
)
def update_shipping_method(
    shipping_method_id: int,
    payload: ShippingMethodUpdate,
    _user: Annotated[object, Depends(require_core)],
    session: Session = Depends(get_session),
) -> ShippingMethod:
    return shipping_methods.update_shipping_method(session, shipping_method_id, payload)
