from fastapi import APIRouter, Request, Response

from app import auth
from app.config import settings
from app.schemas import LoginIn, UserOut

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=UserOut)
async def login(body: LoginIn, request: Request, response: Response):
    client = request.client.host if request.client else ""
    user, token = await auth.login(client, body.email, body.password)
    response.set_cookie(
        auth.COOKIE,
        token,
        max_age=settings.session_days * 24 * 3600,
        httponly=True,
        samesite="lax",
        secure=settings.cookie_secure,
    )
    return user


@router.post("/logout")
async def logout(request: Request, response: Response):
    if token := request.cookies.get(auth.COOKIE):
        await auth.logout(token)
    response.delete_cookie(auth.COOKIE)
    return {"ok": True}


@router.get("/me", response_model=UserOut)
async def me(user: auth.CurrentUser):
    return user
