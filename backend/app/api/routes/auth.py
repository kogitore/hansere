from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.orm import Session

from app import auth
from app.api.responses import ERROR_401
from app.config import Settings
from app.db import get_session
from app.schemas import AuthOptions, CurrentUser, ErrorResponse, LoginRequest

router = APIRouter(prefix="/auth", tags=["auth"])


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
