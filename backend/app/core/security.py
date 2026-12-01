from datetime import UTC, datetime, timedelta
from uuid import uuid4

import bcrypt
import jwt

from .config import get_settings
from .errors import SessionExpired, Unauthorized


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt(rounds=10)).decode()


def verify_password(password: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode(), hashed.encode())
    except ValueError:
        return False


def create_access_token(user_id: int, role: str, minutes: int | None = None) -> str:
    s = get_settings()
    now = datetime.now(UTC)
    payload = {
        "sub": str(user_id), "role": role, "iat": now, "jti": uuid4().hex,
        "exp": now + timedelta(minutes=s.access_token_minutes if minutes is None else minutes),
    }
    return jwt.encode(payload, s.jwt_secret, algorithm=s.jwt_algorithm)


def decode_token(token: str) -> dict:
    s = get_settings()
    try:
        return jwt.decode(token, s.jwt_secret, algorithms=[s.jwt_algorithm])
    except jwt.ExpiredSignatureError as exc:
        raise SessionExpired() from exc
    except jwt.InvalidTokenError as exc:
        raise Unauthorized("Your login is not valid. Please log in again.",
                           message_th="การเข้าสู่ระบบไม่ถูกต้อง กรุณาเข้าสู่ระบบอีกครั้ง") from exc
