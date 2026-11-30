from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.api.deps import admin_only, client_ip
from app.core.errors import Conflict, NotFound, ValidationFailed
from app.core.security import hash_password
from app.database.session import get_db
from app.models import AuditLog, Role, Staff, User
from app.schemas import presenters
from app.schemas.inputs import SettingsIn, StaffIn, StaffUpdate
from app.services import audit, settings_service
from app.services.validation import normalize_email, validate_password

router = APIRouter(prefix="/admin", tags=["admin"])


def staff_role(db: Session, name: str) -> Role:
    if name not in ("staff", "admin"):
        raise ValidationFailed("Role must be staff or admin.", message_th="บทบาทต้องเป็นเจ้าหน้าที่หรือผู้ดูแลระบบ")
    return db.scalar(select(Role).where(Role.name == name))


@router.get("/staff")
def list_staff(_: User = Depends(admin_only), db: Session = Depends(get_db)):
    return [presenters.staff(s) for s in db.scalars(select(Staff).order_by(Staff.full_name))]


@router.post("/staff", status_code=201)
def create_staff(body: StaffIn, request: Request, admin: User = Depends(admin_only), db: Session = Depends(get_db)):
    email = normalize_email(body.email)
    validate_password(body.password)
    if db.scalar(select(User).where(User.email == email)):
        raise Conflict("An account with this email already exists.", message_th="มีบัญชีที่ใช้อีเมลนี้แล้ว", code="email_taken")
    user = User(email=email, password_hash=hash_password(body.password), role_id=staff_role(db, body.role).id)
    db.add(user)
    db.flush()
    member = Staff(user_id=user.id, full_name=body.full_name, position=body.position, phone=body.phone, department_id=body.department_id)
    db.add(member)
    audit.record(db, admin, "staff.created", "user", user.id, {"role": body.role}, client_ip(request))
    db.commit()
    return presenters.staff(member)


@router.put("/staff/{staff_id}")
def update_staff(staff_id: int, body: StaffUpdate, request: Request, admin: User = Depends(admin_only), db: Session = Depends(get_db)):
    member = db.get(Staff, staff_id)
    if not member:
        raise NotFound("Staff member not found.", message_th="ไม่พบเจ้าหน้าที่")
    changes = body.model_dump(exclude_unset=True)
    if member.user_id == admin.id and (changes.get("is_active") is False or changes.get("role") == "staff"):
        raise ValidationFailed("You cannot remove your own administrator access.", message_th="คุณไม่สามารถยกเลิกสิทธิ์ผู้ดูแลระบบของตนเองได้")
    for key in ("full_name", "position", "phone", "department_id"):
        if key in changes:
            setattr(member, key, changes[key])
    if "role" in changes:
        member.user.role_id = staff_role(db, changes["role"]).id
    if "is_active" in changes:
        member.user.is_active = changes["is_active"]
    if changes.get("password"):
        member.user.password_hash = hash_password(validate_password(changes["password"]))
    audit.record(db, admin, "staff.updated", "user", member.user_id, {"fields": sorted(k for k in changes if k != "password")}, client_ip(request))
    db.commit()
    db.refresh(member.user)
    return presenters.staff(member)


@router.get("/audit-logs")
def audit_logs(q: str | None = None, page: int = Query(1, ge=1), page_size: int = Query(30, ge=1, le=100),
               _: User = Depends(admin_only), db: Session = Depends(get_db)):
    query = select(AuditLog)
    if q and q.strip():
        like = f"%{q.strip()}%"
        query = query.where(or_(AuditLog.action.ilike(like), AuditLog.entity_id.ilike(like)))
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    rows = db.scalars(query.order_by(AuditLog.id.desc()).offset((page - 1) * page_size).limit(page_size)).all()
    return {"items": [presenters.audit(a) for a in rows], "total": total, "page": page, "page_size": page_size}


@router.get("/settings")
def get_settings_values(_: User = Depends(admin_only), db: Session = Depends(get_db)):
    return settings_service.get_all(db)


@router.put("/settings")
def put_settings(body: SettingsIn, request: Request, admin: User = Depends(admin_only), db: Session = Depends(get_db)):
    values = settings_service.update(db, body.values)
    audit.record(db, admin, "settings.updated", "settings", None, {"keys": sorted(body.values)}, client_ip(request))
    db.commit()
    return values
