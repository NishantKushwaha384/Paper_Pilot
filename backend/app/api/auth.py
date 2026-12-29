from secrets import compare_digest

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field

from app.config import Settings, get_settings
from app.core.auth import (
    SESSION_TTL_SECONDS,
    create_session_token,
    is_valid_session_token,
)

router = APIRouter(prefix="/api/auth", tags=["authentication"])
COOKIE_NAME = "paperpilot_session"


class LoginRequest(BaseModel):
    password: str = Field(min_length=1, max_length=256)


def authenticated(request: Request, settings: Settings) -> bool:
    if not settings.auth_enabled:
        return True
    return is_valid_session_token(
        request.cookies.get(COOKIE_NAME),
        settings.auth_secret,
    )


@router.get("/status")
def status(
    request: Request,
    settings: Settings = Depends(get_settings),
) -> dict[str, bool]:
    return {
        "enabled": settings.auth_enabled,
        "authenticated": authenticated(request, settings),
    }


@router.post("/login")
def login(
    credentials: LoginRequest,
    response: Response,
    settings: Settings = Depends(get_settings),
) -> dict[str, bool]:
    if not settings.auth_enabled:
        return {"enabled": False, "authenticated": True}

    if not compare_digest(
        credentials.password.encode("utf-8"),
        settings.auth_password.encode("utf-8"),
    ):
        raise HTTPException(status_code=401, detail="Invalid password.")

    response.set_cookie(
        COOKIE_NAME,
        create_session_token(settings.auth_secret),
        max_age=SESSION_TTL_SECONDS,
        httponly=True,
        secure=settings.auth_cookie_secure,
        samesite="lax",
        path="/",
    )
    return {"enabled": True, "authenticated": True}


@router.post("/logout")
def logout(
    response: Response,
    settings: Settings = Depends(get_settings),
) -> dict[str, bool]:
    if settings.auth_enabled:
        response.delete_cookie(
            COOKIE_NAME,
            httponly=True,
            secure=settings.auth_cookie_secure,
            samesite="lax",
            path="/",
        )
    return {"enabled": settings.auth_enabled, "authenticated": not settings.auth_enabled}
