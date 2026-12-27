from typing import Optional

from fastapi import APIRouter, Depends, Request, Response
from fastapi.security import HTTPAuthorizationCredentials

from app import config
from app.db.database import get_db
from app.dependencies import bearer_scheme, get_current_user, get_token
from app.schemas.schemas import LoginIn, RegisterIn
from app.security import decode_token, revoke_token
from app.services import auth_service

router = APIRouter(prefix="/api/auth", tags=["Auth"])


def _cookie_options() -> dict:
    return {
        "httponly": True,  # JavaScript nuk e lexon dot cookie-n (mbrojtje nga XSS)
        "secure": config.COOKIE_SECURE,
        "samesite": config.COOKIE_SAMESITE,
        "path": "/",
    }


@router.post("/register", status_code=201)
def register(data: RegisterIn, db=Depends(get_db)):
    return auth_service.register(db, data)


@router.post("/login")
def login(data: LoginIn, response: Response, db=Depends(get_db)):
    result = auth_service.login(db, data)
    response.set_cookie(
        config.COOKIE_NAME,
        result["access_token"],
        max_age=config.JWT_EXPIRE_MINUTES * 60,
        **_cookie_options(),
    )
    return result


@router.get("/me")
def me(user=Depends(get_current_user)):
    """Kthen përdoruesin e kyçur; frontend-i e përdor për të ditur nëse sesioni është i vlefshëm."""
    return user


@router.post("/logout", status_code=204)
def logout(
    request: Request,
    response: Response,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db=Depends(get_db),
):
    """Revokon token-in aktual (nuk pranohet më edhe nëse dikush e ka kopjuar) dhe fshin cookie-n."""
    token = get_token(request, credentials)
    info = decode_token(token) if token else None
    if info:
        revoke_token(db, info["jti"], info["exp"])
    response.delete_cookie(config.COOKIE_NAME, **_cookie_options())
