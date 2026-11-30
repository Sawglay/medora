from datetime import UTC, date, datetime

from fastapi import APIRouter, Depends, Header, Query, Request
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.api.deps import client_ip, current_patient, current_user, staff_only
from app.core.config import get_settings
from app.core.errors import Forbidden, NotFound, ValidationFailed
from app.database.session import get_db
from app.models import Appointment, AppointmentSlot, AppointmentStatus, Patient, User
from app.repositories.slots import to_utc_range
from app.schemas import presenters
from app.schemas.inputs import AppointmentIn, CancelIn, RescheduleIn, StatusIn
from app.services import booking, patients as patient_service

router = APIRouter(prefix="/appointments", tags=["appointments"])


@router.get("/me")
def my_appointments(scope: str = Query("all", pattern="^(upcoming|history|all)$"), patient: Patient = Depends(current_patient),
                    db: Session = Depends(get_db)):
    return [presenters.appointment(a) for a in patient_appointments(db, patient.id, scope)]


def patient_appointments(db: Session, patient_id: int, scope: str) -> list[Appointment]:
    now = datetime.now(UTC)
    query = select(Appointment).join(AppointmentSlot, Appointment.slot_id == AppointmentSlot.id).where(Appointment.patient_id == patient_id)
    upcoming = (AppointmentSlot.start_at > now) & Appointment.status.in_(booking.ACTIVE)
    if scope == "upcoming":
        query = query.where(upcoming).order_by(AppointmentSlot.start_at)
    elif scope == "history":
        query = query.where(~upcoming).order_by(AppointmentSlot.start_at.desc())
    else:
        query = query.order_by(AppointmentSlot.start_at.desc())
    return list(db.scalars(query))


@router.post("", status_code=201)
def book(body: AppointmentIn, request: Request, idempotency_key: str | None = Header(default=None, max_length=80),
         user: User = Depends(current_user), db: Session = Depends(get_db)):
    if user.role_name == "patient":
        if not user.patient:
            raise NotFound("Please complete your patient registration first.", message_th="กรุณาลงทะเบียนผู้ป่วยก่อน",
                           code="registration_required")
        if body.patient_id not in (None, user.patient.id):
            raise Forbidden()
        patient, channel = user.patient, "web"
    else:
        if body.patient_id is None:
            raise ValidationFailed("Please choose a patient.", message_th="กรุณาเลือกผู้ป่วย")
        patient, channel = patient_service.get_or_404(db, body.patient_id), "staff"
    key = f"u{user.id}:{idempotency_key}" if idempotency_key else None
    appointment = booking.create(db, patient=patient, slot_id=body.slot_id, actor=user, reason=body.reason, channel=channel,
                                 idempotency_key=key, ip=client_ip(request))
    return presenters.appointment(appointment)


@router.get("")
def list_appointments(q: str | None = None, status: str | None = None, doctor_id: int | None = None,
                      department_id: int | None = None, date_from: date | None = None, date_to: date | None = None,
                      scope: str | None = Query(None, pattern="^(today|upcoming)$"),
                      recent: bool = False,
                      page: int = Query(1, ge=1), page_size: int = Query(25, ge=1, le=500),
                      _: User = Depends(staff_only), db: Session = Depends(get_db)):
    query = select(Appointment).join(AppointmentSlot, Appointment.slot_id == AppointmentSlot.id)\
        .join(Patient, Appointment.patient_id == Patient.id)
    if q and q.strip():
        like = f"%{q.strip()}%"
        query = query.where(or_(Appointment.appointment_code.ilike(like), Patient.full_name.ilike(like), Patient.patient_code.ilike(like)))
    if status:
        query = query.where(Appointment.status == status)
    if doctor_id:
        query = query.where(Appointment.doctor_id == doctor_id)
    if department_id:
        query = query.where(Appointment.department_id == department_id)
    if scope == "today":
        today = datetime.now(get_settings().tz).date()
        start, end = to_utc_range(today, today)
        query = query.where(AppointmentSlot.start_at >= start, AppointmentSlot.start_at < end,
                            Appointment.status != "cancelled")
    elif scope == "upcoming":
        query = query.where(AppointmentSlot.start_at > datetime.now(UTC), Appointment.status.in_(booking.ACTIVE))
    if date_from:
        start, _ = to_utc_range(date_from, date_from)
        query = query.where(AppointmentSlot.start_at >= start)
    if date_to:
        _, end = to_utc_range(date_to, date_to)
        query = query.where(AppointmentSlot.start_at < end)
    total = db.scalar(select(func.count()).select_from(query.with_only_columns(Appointment.id).subquery()))
    order = Appointment.created_at.desc() if recent else AppointmentSlot.start_at.desc()
    rows = db.scalars(query.order_by(order, Appointment.id.desc()).offset((page - 1) * page_size).limit(page_size)).all()
    return {"items": [presenters.appointment(a) for a in rows], "total": total, "page": page, "page_size": page_size}


@router.get("/{appointment_id}")
def get_appointment(appointment_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    appointment = db.get(Appointment, appointment_id)
    if not appointment or (user.role_name == "patient" and (not user.patient or appointment.patient_id != user.patient.id)):
        raise NotFound("Appointment not found.", message_th="ไม่พบการนัดหมาย", code="appointment_not_found")
    return presenters.appointment(appointment)


@router.post("/{appointment_id}/cancel")
def cancel(appointment_id: int, body: CancelIn, request: Request, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return presenters.appointment(booking.cancel(db, appointment_id=appointment_id, actor=user, reason=body.reason, ip=client_ip(request)))


@router.post("/{appointment_id}/reschedule")
def reschedule(appointment_id: int, body: RescheduleIn, request: Request, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return presenters.appointment(booking.reschedule(db, appointment_id=appointment_id, new_slot_id=body.new_slot_id, actor=user, ip=client_ip(request)))


@router.patch("/{appointment_id}/status")
def set_status(appointment_id: int, body: StatusIn, request: Request, user: User = Depends(staff_only), db: Session = Depends(get_db)):
    return presenters.appointment(booking.set_status(db, appointment_id=appointment_id, status=body.status, actor=user, ip=client_ip(request)))


STATUSES = [s.value for s in AppointmentStatus]
