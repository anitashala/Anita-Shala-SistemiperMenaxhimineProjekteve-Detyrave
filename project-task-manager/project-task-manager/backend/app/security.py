import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional

import bcrypt
import jwt

from app import config
from app.db.database import execute, fetch_one


def _prepare(password: str) -> bytes:
    # bcrypt përdor vetëm 72 bytes të para
    return password.encode("utf-8")[:72]


def hash_password(password: str) -> str:
    return bcrypt.hashpw(_prepare(password), bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(_prepare(password), password_hash.encode("utf-8"))
    except ValueError:
        return False


def create_access_token(user_id: int) -> str:
    expire = datetime.now(timezone.utc) + timedelta(minutes=config.JWT_EXPIRE_MINUTES)
    # "jti" është ID unike e token-it; me të mund ta revokojmë token-in pas çkyçjes
    payload = {"sub": str(user_id), "exp": expire, "jti": uuid.uuid4().hex}
    return jwt.encode(payload, config.JWT_SECRET, algorithm="HS256")


def decode_token(token: str) -> Optional[dict]:
    """Kthen {"user_id", "jti", "exp"} nga token-i, ose None nëse është i pavlefshëm/skaduar."""
    try:
        payload = jwt.decode(token, config.JWT_SECRET, algorithms=["HS256"])
        return {
            "user_id": int(payload["sub"]),
            "jti": payload["jti"],
            "exp": datetime.fromtimestamp(payload["exp"], tz=timezone.utc).replace(tzinfo=None),
        }
    except (jwt.PyJWTError, KeyError, ValueError):
        return None


def decode_access_token(token: str) -> Optional[int]:
    """Kthen ID-në e përdoruesit nga token-i, ose None nëse token-i është i pavlefshëm/skaduar."""
    info = decode_token(token)
    return info["user_id"] if info else None


# ---------- Revokimi i token-ave (çkyçja) ----------
def _utc_now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def revoke_token(db, jti: str, expires_at: datetime) -> None:
    """Shton token-in në listën e revokuar dhe pastron rreshtat e token-ave që kanë skaduar vetë."""
    execute(db, "DELETE FROM revoked_tokens WHERE expires_at < %s", (_utc_now(),))
    execute(db, "INSERT IGNORE INTO revoked_tokens (jti, expires_at) VALUES (%s, %s)", (jti, expires_at))


def is_token_revoked(db, jti: str) -> bool:
    return fetch_one(db, "SELECT jti FROM revoked_tokens WHERE jti = %s", (jti,)) is not None
