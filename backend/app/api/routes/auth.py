from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, Request
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.api.deps import client_ip, current_user
from app.core.config import get_settings
from app.core.errors import Conflict, Forbidden, Unauthorized, ValidationFailed
from app.core.security import create_access_token, hash_password, verify_password
from app.database.session import get_db
from app.models import Role, User
from app.schemas import presenters
from app.schemas.inputs import Login, SignUp
from app.services import audit
from app.services.validation import normalize_email, validate_password

router = APIRouter(prefix="/auth", tags=["auth"])
# A hash of nothing useful, so a login for an unknown email costs the same time as a real one.
DUMMY_HASH = hash_password("timing-equaliser-1")


def token_response(user: User) -> dict:
    return {"access_token": create_access_token(user.id, user.role_name), "token_type": "bearer",
            "expires_in": get_settings().access_token_minutes * 60, "user": presenters.user(user)}


@router.post("/register", status_code=201)
def sign_up(body: SignUp, request: Request, db: Session = Depends(get_db)):
    if not body.consent:
        raise ValidationFailed("Please accept the privacy notice to create an account.",
                               message_th="กรุณายอมรับประกาศความเป็นส่วนตัวเพื่อสร้างบัญชี", details={"field": "consent"})
    email = normalize_email(body.email)
    validate_password(body.password)
    if db.scalar(select(User).where(User.email == email)):
        raise Conflict("An account with this email already exists.", message_th="มีบัญชีที่ใช้อีเมลนี้แล้ว",
                       code="email_taken", details={"field": "email"})
    role = db.scalar(select(Role).where(Role.name == "patient"))
    user = User(email=email, password_hash=hash_password(body.password), role_id=role.id,
                consent_at=datetime.now(UTC), consent_version=body.consent_version)
    db.add(user)
    db.flush()
    audit.record(db, user, "auth.signup", "user", user.id, {"consent_version": body.consent_version}, client_ip(request))
    db.commit()
    return token_response(user)


@router.post("/login")
def login(body: Login, request: Request, db: Session = Depends(get_db)):
    s = get_settings()
    bad = Unauthorized("Incorrect email or password.", message_th="อีเมลหรือรหัสผ่านไม่ถูกต้อง", code="invalid_credentials")
    user = db.scalar(select(User).options(joinedload(User.patient), joinedload(User.staff))
                     .where(User.email == body.email.strip().lower()).with_for_update(of=User))
    if user is None:
        verify_password(body.password, DUMMY_HASH)
        raise bad
    now = datetime.now(UTC)
    if user.locked_until and user.locked_until > now:
        raise Unauthorized("Too many failed attempts. Please try again in a few minutes.",
                           message_th="พยายามเข้าสู่ระบบผิดหลายครั้ง กรุณาลองใหม่ในอีกสักครู่", code="account_locked")
    if not verify_password(body.password, user.password_hash):
        user.failed_logins += 1
        if user.failed_logins >= s.login_max_failures:
            user.locked_until = now + timedelta(minutes=s.login_lock_minutes)
            user.failed_logins = 0
        audit.record(db, user, "auth.login_failed", "user", user.id, None, client_ip(request))
        db.commit()
        raise bad
    if not user.is_active:
        raise bad
    if body.portal == "staff" and user.role_name == "patient":
        raise Forbidden("This login is for hospital staff. Please use the patient login.",
                        message_th="หน้านี้สำหรับเจ้าหน้าที่โรงพยาบาล กรุณาใช้หน้าเข้าสู่ระบบผู้ป่วย", code="wrong_portal")
    if body.portal == "patient" and user.role_name != "patient":
        raise Forbidden("This login is for patients. Please use the staff portal.",
                        message_th="หน้านี้สำหรับผู้ป่วย กรุณาใช้หน้าเข้าสู่ระบบเจ้าหน้าที่", code="wrong_portal")
    user.failed_logins = 0
    user.locked_until = None
    user.last_login_at = now
    audit.record(db, user, "auth.login", "user", user.id, {"portal": body.portal}, client_ip(request))
    db.commit()
    return token_response(user)


@router.get("/me")
def me(user: User = Depends(current_user)):
    return presenters.user(user)


@router.post("/logout")
def logout(request: Request, user: User = Depends(current_user), db: Session = Depends(get_db)):
    audit.record(db, user, "auth.logout", "user", user.id, None, client_ip(request))
    db.commit()
    return {"ok": True}
