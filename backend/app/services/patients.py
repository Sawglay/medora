from dataclasses import dataclass

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.core.errors import Conflict, NotFound, ValidationFailed
from app.models import Department, Patient, Registration, User
from app.services import audit
from app.services.validation import (
    normalize_email, normalize_phone, parse_date_of_birth, validate_full_name, validate_gender, validate_language,
)


def latest_registration_departments():
    return (
        select(Registration.patient_id, Registration.preferred_department_id)
        .distinct(Registration.patient_id)
        .order_by(Registration.patient_id, Registration.created_at.desc(), Registration.id.desc())
        .subquery()
    )

REQUIRED_FIELDS = ("full_name", "date_of_birth", "phone", "email", "preferred_language", "reason_for_visit",
                   "preferred_department")


@dataclass
class RegistrationData:
    full_name: str
    date_of_birth: object
    phone: str
    email: str
    preferred_language: str
    reason_for_visit: str
    department_id: int | None = None
    gender: str | None = None


def resolve_department(db: Session, value: str | int | None) -> Department | None:
    if value in (None, ""):
        return None
    if isinstance(value, int):
        return db.get(Department, value)
    term = str(value).strip().lower()
    for dept in db.scalars(select(Department).where(Department.is_active)):
        names = (dept.name_en.lower(), dept.name_th.lower(), dept.code.lower())
        if term in names or any(term in n for n in names[:2]) or any(n in term for n in names[:2]):
            return dept
    return None


def validate_registration(db: Session, data: RegistrationData) -> RegistrationData:
    reason = (data.reason_for_visit or "").strip()
    if not reason:
        raise ValidationFailed("Please tell us your reason for visiting.", message_th="กรุณาระบุเหตุผลในการมาโรงพยาบาล",
                               details={"field": "reason_for_visit"})
    return RegistrationData(
        full_name=validate_full_name(data.full_name), date_of_birth=parse_date_of_birth(data.date_of_birth),
        phone=normalize_phone(data.phone), email=normalize_email(data.email),
        preferred_language=validate_language(data.preferred_language), reason_for_visit=reason[:500],
        department_id=data.department_id, gender=validate_gender(data.gender))


def next_patient_code(db: Session) -> str:
    return f"MDR-{db.execute(text('SELECT nextval(\'patient_code_seq\')')).scalar_one():06d}"


def register(db: Session, data: RegistrationData, *, channel: str, actor: User | None,
             link_user: User | None = None, ip: str | None = None) -> Patient:
    """Create a patient and its registration record. The caller commits."""
    clean = validate_registration(db, data)
    if link_user is not None:
        # Serialise repeat submissions for one account.
        db.execute(select(User.id).where(User.id == link_user.id).with_for_update())
        if db.scalar(select(Patient).where(Patient.user_id == link_user.id)):
            raise Conflict("This account is already registered as a patient.",
                           message_th="บัญชีนี้ลงทะเบียนผู้ป่วยแล้ว", code="already_registered")
    patient = Patient(
        patient_code=next_patient_code(db), user_id=link_user.id if link_user else None,
        full_name=clean.full_name, date_of_birth=clean.date_of_birth, gender=clean.gender, phone=clean.phone,
        email=clean.email, preferred_language=clean.preferred_language)
    db.add(patient)
    db.flush()
    db.add(Registration(patient_id=patient.id, channel=channel, reason_for_visit=clean.reason_for_visit,
                        preferred_department_id=clean.department_id,
                        created_by_user_id=actor.id if actor else None))
    audit.record(db, actor, "patient.registered", "patient", patient.patient_code, {"channel": channel}, ip)
    db.flush()
    return patient


def update(db: Session, patient: Patient, changes: dict, actor: User, ip: str | None = None) -> Patient:
    if "full_name" in changes:
        patient.full_name = validate_full_name(changes["full_name"])
    if "date_of_birth" in changes:
        patient.date_of_birth = parse_date_of_birth(changes["date_of_birth"])
    if "phone" in changes:
        patient.phone = normalize_phone(changes["phone"])
    if "email" in changes:
        patient.email = normalize_email(changes["email"])
    if "gender" in changes:
        patient.gender = validate_gender(changes["gender"])
    if "preferred_language" in changes:
        patient.preferred_language = validate_language(changes["preferred_language"])
    audit.record(db, actor, "patient.updated", "patient", patient.patient_code, {"fields": sorted(changes)}, ip)
    db.flush()
    return patient


def get_or_404(db: Session, patient_id: int) -> Patient:
    patient = db.get(Patient, patient_id)
    if not patient:
        raise NotFound("Patient not found.", message_th="ไม่พบข้อมูลผู้ป่วย")
    return patient
