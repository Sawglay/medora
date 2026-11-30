from collections.abc import Callable

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.errors import Forbidden, NotFound, Unauthorized
from app.core.security import decode_token
from app.database.session import get_db
from app.models import Patient, User

bearer = HTTPBearer(auto_error=False)


def current_user(creds: HTTPAuthorizationCredentials | None = Depends(bearer), db: Session = Depends(get_db)) -> User:
    if creds is None:
        raise Unauthorized()
    claims = decode_token(creds.credentials)
    user = db.get(User, int(claims["sub"]))
    if user is None or not user.is_active:
        raise Unauthorized("This account is not active.", message_th="บัญชีนี้ไม่ได้ใช้งาน")
    return user


def require(*roles: str) -> Callable[[User], User]:
    """Role check. The role is always read from the database, not from the token."""
    def checker(user: User = Depends(current_user)) -> User:
        if user.role_name not in roles:
            raise Forbidden()
        return user
    return checker


staff_only = require("staff", "admin")
admin_only = require("admin")
patient_only = require("patient")


def current_patient(user: User = Depends(patient_only)) -> Patient:
    if not user.patient:
        raise NotFound("Please complete your patient registration first.", message_th="กรุณาลงทะเบียนผู้ป่วยก่อน",
                       code="registration_required")
    return user.patient


def client_ip(request: Request) -> str | None:
    return request.client.host if request.client else None
