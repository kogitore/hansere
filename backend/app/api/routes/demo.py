from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.orm import Session

from app import auth
from app.api.responses import ERROR_404
from app.db import get_session
from app.schemas import CurrentUser, DemoLoginRequest, ErrorResponse

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post(
    "/demo-login",
    operation_id="demo_login",
    response_model=CurrentUser,
    responses={**ERROR_404, 429: {"model": ErrorResponse}},
    description="Mounted only when HANSERE_DEMO_LOGIN is true; otherwise the path is 404.",
)
def demo_login(
    payload: DemoLoginRequest,
    request: Request,
    response: Response,
    session: Annotated[Session, Depends(get_session)],
) -> CurrentUser:
    return auth.demo_login(
        session,
        payload.account,
        response,
        secure=request.app.state.settings.session_cookie_secure,
        token=request.cookies.get("hansere_session"),
        limiter=request.app.state.login_limiter,
        host=request.client.host if request.client else "",
    )
