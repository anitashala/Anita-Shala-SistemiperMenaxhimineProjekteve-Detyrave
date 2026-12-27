from typing import Optional

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app import config
from app.db.database import fetch_one, get_db
from app.errors import AppError
from app.security import decode_token, is_token_revoked

# auto_error=False: token-i mund të vijë edhe nga cookie, jo vetëm nga header-i
bearer_scheme = HTTPBearer(auto_error=False)


def get_token(request: Request, credentials: Optional[HTTPAuthorizationCredentials]) -> Optional[str]:
    """Token-i vjen nga cookie-ja HttpOnly (shfletuesi); header-i Bearer mbetet për Swagger dhe testet."""
    return request.cookies.get(config.COOKIE_NAME) or (credentials.credentials if credentials else None)


def get_current_user(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db=Depends(get_db),
):
    """Verifikon JWT-në (cookie ose Bearer), kontrollon që nuk është revokuar dhe kthen përdoruesin."""
    token = get_token(request, credentials)
    if token is None:
        raise AppError(401, "NOT_AUTHENTICATED", "Authentication required.")

    info = decode_token(token)
    if info is None:
        raise AppError(401, "NOT_AUTHENTICATED", "Invalid or expired token.")
    if is_token_revoked(db, info["jti"]):
        raise AppError(401, "NOT_AUTHENTICATED", "Token has been revoked. Please log in again.")

    user = fetch_one(
        db, "SELECT id, full_name, email, role FROM users WHERE id = %s", (info["user_id"],)
    )
    if user is None:
        raise AppError(401, "NOT_AUTHENTICATED", "User no longer exists.")
    return user
