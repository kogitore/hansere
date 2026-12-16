from collections.abc import AsyncIterator, Callable, Coroutine
from contextlib import AsyncExitStack, asynccontextmanager
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query, Request, Response, Security
from fastapi.concurrency import run_in_threadpool
from fastapi.dependencies.utils import get_dependant, solve_dependencies
from fastapi.exceptions import RequestValidationError
from fastapi.routing import APIRoute
from sqlalchemy.orm import Session

from app import auth
from app.api.params import Limit
from app.api.responses import ERROR_401, ERROR_403, ERROR_404, TOKEN_422
from app.auth import _COOKIE, _is_guest_token, current_user, session_cookie
from app.config import Settings
from app.db import get_session
from app.errors import ForbiddenError
from app.models import tables
from app.schemas import (
    ApiToken,
    ApiTokenCreate,
    ApiTokenCreated,
    AuthOptions,
    CurrentUser,
    ErrorResponse,
    LoginRequest,
    Page,
)
from app.services import api_tokens

_TOKEN_PATHS = {"/auth/tokens", "/auth/tokens/{id}"}
_MISSING = object()
_TOKEN_OFFSET = Annotated[int, Query(ge=0, le=9223372036854775807)]

_GUEST_API_TOKEN_DENIAL = {
    "POST": "Demo accounts cannot create API tokens",
    "GET": "Demo accounts cannot list API tokens",
    "DELETE": "Demo accounts cannot revoke API tokens",
}


def _request_session(session: Annotated[Session, Depends(get_session)]) -> Session:
    return session


def _restore_exit_stack(request: Request, key: str, previous: object) -> None:
    if previous is _MISSING:
        request.scope.pop(key, None)
        return
    request.scope[key] = previous


@asynccontextmanager
async def _open_request_session(request: Request) -> AsyncIterator[Session]:
    previous_inner = request.scope.get("fastapi_inner_astack", _MISSING)
    previous_function = request.scope.get("fastapi_function_astack", _MISSING)
    try:
        route = request.scope.get("route")
        path = getattr(route, "path", None) or request.url.path
        dependant = get_dependant(path=path, call=_request_session)
        async with AsyncExitStack() as request_stack, AsyncExitStack() as function_stack:
            request.scope["fastapi_inner_astack"] = request_stack
            request.scope["fastapi_function_astack"] = function_stack
            solved = await solve_dependencies(
                request=request,
                dependant=dependant,
                dependency_overrides_provider=request.app,
                async_exit_stack=request_stack,
                embed_body_fields=False,
            )
            if solved.errors:
                raise RequestValidationError(solved.errors)
            yield solved.values["session"]
    finally:
        _restore_exit_stack(request, "fastapi_inner_astack", previous_inner)
        _restore_exit_stack(request, "fastapi_function_astack", previous_function)


async def _authorize_api_token_request(request: Request) -> None:
    token = request.cookies.get(_COOKIE)
    async with _open_request_session(request) as session:
        await run_in_threadpool(current_user, token, session)
    if _is_guest_token(token):
        message = _GUEST_API_TOKEN_DENIAL.get(request.method)
        if message is not None:
            raise ForbiddenError(message)


class _GuestApiTokenRoute(APIRoute):
    def get_route_handler(self) -> Callable[[Request], Coroutine[Any, Any, Response]]:
        original = super().get_route_handler()
        if self.path not in _TOKEN_PATHS:
            return original

        async def handler(request: Request) -> Response:
            await _authorize_api_token_request(request)
            return await original(request)

        return handler


router = APIRouter(prefix="/auth", tags=["auth"], route_class=_GuestApiTokenRoute)


def reject_guest_api_token(
    request: Request,
    token: Annotated[str | None, Security(session_cookie)],
    session: Annotated[Session, Depends(get_session)],
) -> None:
    current_user(token, session)
    if _is_guest_token(token):
        raise ForbiddenError(_GUEST_API_TOKEN_DENIAL[request.method])


def app_settings(request: Request) -> Settings:
    return request.app.state.settings


@router.post(
    "/login",
    operation_id="login",
    response_model=CurrentUser,
    responses={429: {"model": ErrorResponse}},
)
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    session: Annotated[Session, Depends(get_session)],
) -> CurrentUser:
    return auth.login(
        session,
        payload,
        response,
        secure=app_settings(request).session_cookie_secure,
        limiter=request.app.state.login_limiter,
        host=request.client.host if request.client else "",
    )


@router.get(
    "/options",
    operation_id="get_auth_options",
    response_model=AuthOptions,
)
def get_auth_options(
    request: Request,
    session: Annotated[Session, Depends(get_session)],
) -> AuthOptions:
    return auth.auth_options(session, demo_login=app_settings(request).hansere_demo_login)


@router.post(
    "/logout",
    operation_id="logout",
    status_code=204,
    response_model=None,
)
def logout(
    request: Request,
    session: Annotated[Session, Depends(get_session)],
) -> Response:
    response = Response(status_code=204)
    auth.logout(
        session,
        request.cookies.get("hansere_session"),
        response,
        secure=app_settings(request).session_cookie_secure,
    )
    return response


@router.get(
    "/me",
    operation_id="get_current_user",
    response_model=CurrentUser,
    responses=ERROR_401,
)
def get_current_user(
    request: Request,
    user: Annotated[object, Depends(auth.current_user)],
) -> CurrentUser:
    return auth.get_current_user(user, request.cookies.get("hansere_session"))


@router.post(
    "/tokens",
    operation_id="create_api_token",
    response_model=ApiTokenCreated,
    status_code=201,
    dependencies=[Depends(reject_guest_api_token)],
    responses={**ERROR_401, **ERROR_403, **TOKEN_422},
)
def create_api_token(
    payload: ApiTokenCreate,
    user: Annotated[tables.User, Depends(current_user)],
    token: Annotated[str | None, Security(session_cookie)],
    session: Annotated[Session, Depends(get_session)],
) -> ApiTokenCreated:
    if _is_guest_token(token):
        raise ForbiddenError("Demo accounts cannot create API tokens")
    return api_tokens.create_api_token(session, user, payload)


@router.get(
    "/tokens",
    operation_id="list_api_tokens",
    response_model=Page[ApiToken],
    dependencies=[Depends(reject_guest_api_token)],
    responses={**ERROR_401, **ERROR_403, **TOKEN_422},
)
def list_api_tokens(
    user: Annotated[tables.User, Depends(current_user)],
    token: Annotated[str | None, Security(session_cookie)],
    limit: Limit = 20,
    offset: _TOKEN_OFFSET = 0,
    session: Session = Depends(get_session),
) -> Page[ApiToken]:
    if _is_guest_token(token):
        raise ForbiddenError("Demo accounts cannot list API tokens")
    return api_tokens.list_api_tokens(session, user, limit, offset)


@router.delete(
    "/tokens/{id}",
    operation_id="revoke_api_token",
    status_code=204,
    response_model=None,
    dependencies=[Depends(reject_guest_api_token)],
    responses={**ERROR_401, **ERROR_403, **ERROR_404, **TOKEN_422},
)
def revoke_api_token(
    id: int,
    user: Annotated[tables.User, Depends(current_user)],
    token: Annotated[str | None, Security(session_cookie)],
    session: Annotated[Session, Depends(get_session)],
) -> Response:
    if _is_guest_token(token):
        raise ForbiddenError("Demo accounts cannot revoke API tokens")
    api_tokens.revoke_api_token(session, user, id)
    return Response(status_code=204)
