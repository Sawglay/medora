"""The booking engine: the single path through which appointments change.

REST endpoints, staff tools and the AI all call this module, so every rule holds for every caller:

* the slot row is locked for the length of the transaction (SELECT ... FOR UPDATE),
* availability is re-checked after the lock is held,
* the partial unique index uq_appointment_active_slot is the final guarantee,
* an idempotency key makes repeated requests return the original booking.
"""
from datetime import UTC, datetime, timedelta

from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import Forbidden, NotEligible, NotFound, SlotUnavailable, ValidationFailed
from app.models import Appointment, AppointmentSlot, AppointmentStatus as S, Patient, User
from app.repositories import slots as slot_repo
from app.schemas import presenters
from app.services import audit, settings_service

ACTIVE = (S.pending.value, S.confirmed.value)
TRANSITIONS: dict[str, set[str]] = {
    S.pending.value: {S.confirmed.value, S.cancelled.value},
    S.confirmed.value: {S.pending.value, S.completed.value, S.cancelled.value, S.no_show.value},
    S.completed.value: set(), S.cancelled.value: set(), S.no_show.value: set(),
}


def _unavailable(db: Session, slot: AppointmentSlot | None) -> SlotUnavailable:
    alternatives = [presenters.slot(s) for s in slot_repo.alternatives_for(db, slot)] if slot else []
    return SlotUnavailable(details={"alternatives": alternatives})


def _lock_slot(db: Session, slot_id: int) -> AppointmentSlot:
    slot = db.scalar(select(AppointmentSlot).where(AppointmentSlot.id == slot_id)
                     .with_for_update(of=AppointmentSlot).execution_options(populate_existing=True))
    if not slot:
        raise NotFound("That appointment slot does not exist.", message_th="ไม่พบช่วงเวลานัดหมายนี้",
                       code="slot_not_found")
    return slot


def _assert_bookable(db: Session, slot: AppointmentSlot, *, ignore_appointment_id: int | None = None) -> None:
    now = datetime.now(UTC)
    taken = db.scalar(select(Appointment.id).where(Appointment.slot_id == slot.id, Appointment.status != S.cancelled.value,
                                                   Appointment.id != (ignore_appointment_id or 0)))
    if taken or not slot.is_active or slot.start_at <= now or not slot.doctor.is_active \
            or not slot.doctor.department.is_active:
        raise _unavailable(db, slot)
    horizon = settings_service.get_value(db, "booking_horizon_days")
    if slot.start_at > now + timedelta(days=horizon):
        raise SlotUnavailable(f"Appointments can be booked up to {horizon} days ahead.",
                              message_th=f"จองล่วงหน้าได้ไม่เกิน {horizon} วัน", details={"alternatives": []})


def _assert_patient_free(db: Session, patient: Patient, slot: AppointmentSlot, ignore_id: int | None = None) -> None:
    clash = db.scalar(
        select(Appointment).join(AppointmentSlot, Appointment.slot_id == AppointmentSlot.id)
        .where(Appointment.patient_id == patient.id, Appointment.status.in_(ACTIVE),
               Appointment.id != (ignore_id or 0), AppointmentSlot.start_at < slot.end_at,
               AppointmentSlot.end_at > slot.start_at).limit(1))
    if clash:
        raise SlotUnavailable(
            f"You already have appointment {clash.appointment_code} at this time.",
            message_th=f"คุณมีนัดหมาย {clash.appointment_code} ในเวลานี้แล้ว", code="patient_time_clash",
            details={"alternatives": [presenters.slot(s) for s in slot_repo.alternatives_for(db, slot)],
                     "existing_appointment": presenters.appointment(clash)})


def next_code(db: Session) -> str:
    seq = db.execute(text("SELECT nextval('appointment_code_seq')")).scalar_one()
    return f"APT-{datetime.now(UTC).year}-{seq:06d}"


def _by_key(db: Session, key: str | None) -> Appointment | None:
    return db.scalar(select(Appointment).where(Appointment.idempotency_key == key)) if key else None


def create(db: Session, *, patient: Patient, slot_id: int, actor: User | None, reason: str | None = None,
           channel: str = "web", idempotency_key: str | None = None, status: str = S.confirmed.value,
           ip: str | None = None) -> Appointment:
    """Book a slot in one atomic transaction. Commits only on success."""
    if existing := _by_key(db, idempotency_key):
        if existing.patient_id != patient.id:
            raise ValidationFailed("This request key has already been used.", message_th="คีย์คำขอนี้ถูกใช้แล้ว")
        return existing
    try:
        db.execute(select(Patient.id).where(Patient.id == patient.id).with_for_update())  # one booking at a time per patient
        # Look again now the lock is held: a retry may have been waiting behind the request that succeeded.
        if existing := _by_key(db, idempotency_key):
            db.rollback()
            return existing
        slot = _lock_slot(db, slot_id)
        _assert_bookable(db, slot)
        _assert_patient_free(db, patient, slot)
        limit = settings_service.get_value(db, "max_active_appointments")
        active = db.query(Appointment).join(AppointmentSlot, Appointment.slot_id == AppointmentSlot.id).filter(
            Appointment.patient_id == patient.id, Appointment.status.in_(ACTIVE),
            AppointmentSlot.start_at > datetime.now(UTC)).count()
        if active >= limit:
            raise NotEligible(f"You can hold up to {limit} upcoming appointments.",
                              message_th=f"มีนัดหมายล่วงหน้าได้สูงสุด {limit} รายการ", code="too_many_appointments")
        appointment = Appointment(
            appointment_code=next_code(db), patient_id=patient.id, doctor_id=slot.doctor_id,
            department_id=slot.doctor.department_id, slot_id=slot.id, status=status, reason=(reason or None) and reason[:500],
            channel=channel, idempotency_key=idempotency_key, created_by_user_id=actor.id if actor else None)
        db.add(appointment)
        db.flush()
        audit.record(db, actor, "appointment.created", "appointment", appointment.appointment_code,
                     {"slot_id": slot.id, "channel": channel}, ip)
        db.commit()
        return appointment
    except IntegrityError as exc:
        db.rollback()
        if existing := _by_key(db, idempotency_key):
            return existing
        slot = db.get(AppointmentSlot, slot_id)
        raise _unavailable(db, slot) from exc
    except Exception:
        db.rollback()
        raise


def _get_locked(db: Session, appointment_id: int) -> Appointment:
    appointment = db.scalar(select(Appointment).where(Appointment.id == appointment_id)
                            .with_for_update(of=Appointment).execution_options(populate_existing=True))
    if not appointment:
        raise NotFound("Appointment not found.", message_th="ไม่พบการนัดหมาย", code="appointment_not_found")
    return appointment


def _assert_owner(appointment: Appointment, actor: User) -> None:
    if actor.role_name == "patient" and (not actor.patient or appointment.patient_id != actor.patient.id):
        # Do not reveal whether another patient's appointment exists.
        raise NotFound("Appointment not found.", message_th="ไม่พบการนัดหมาย", code="appointment_not_found")


def _assert_changeable(db: Session, appointment: Appointment, actor: User) -> None:
    if appointment.status not in ACTIVE:
        raise NotEligible(f"This appointment is {appointment.status.replace('_', ' ')} and cannot be changed.",
                          message_th="การนัดหมายนี้ไม่สามารถเปลี่ยนแปลงได้แล้ว")
    if appointment.slot.start_at <= datetime.now(UTC):
        raise NotEligible("This appointment time has already passed.", message_th="เวลานัดหมายนี้ผ่านไปแล้ว")
    if actor.role_name == "patient":
        cutoff = settings_service.get_value(db, "cancellation_cutoff_hours")
        if appointment.slot.start_at - datetime.now(UTC) < timedelta(hours=cutoff):
            raise NotEligible(f"Changes are not possible within {cutoff} hours of the appointment. Please call the hospital.",
                              message_th=f"ไม่สามารถเปลี่ยนแปลงได้ภายใน {cutoff} ชั่วโมงก่อนเวลานัด กรุณาโทรติดต่อโรงพยาบาล",
                              code="inside_cutoff")


def cancel(db: Session, *, appointment_id: int, actor: User, reason: str | None = None, ip: str | None = None) -> Appointment:
    try:
        appointment = _get_locked(db, appointment_id)
        _assert_owner(appointment, actor)
        if appointment.status == S.cancelled.value:
            db.rollback()
            return appointment  # repeating a cancel is harmless
        _assert_changeable(db, appointment, actor)
        appointment.status = S.cancelled.value
        appointment.cancelled_at = datetime.now(UTC)
        appointment.cancellation_reason = reason[:300] if reason else None
        audit.record(db, actor, "appointment.cancelled", "appointment", appointment.appointment_code,
                     {"slot_id": appointment.slot_id}, ip)
        db.commit()
        return appointment
    except Exception:
        db.rollback()
        raise


def reschedule(db: Session, *, appointment_id: int, new_slot_id: int, actor: User, ip: str | None = None) -> Appointment:
    try:
        appointment = _get_locked(db, appointment_id)
        _assert_owner(appointment, actor)
        if appointment.slot_id == new_slot_id:
            db.rollback()
            return appointment  # already moved, for example by a repeated request
        _assert_changeable(db, appointment, actor)
        # Lock in a consistent order so that opposite swaps cannot deadlock.
        first, second = sorted((appointment.slot_id, new_slot_id))
        _lock_slot(db, first)
        _lock_slot(db, second)
        slot = db.get(AppointmentSlot, new_slot_id)
        _assert_bookable(db, slot)
        _assert_patient_free(db, appointment.patient, slot, ignore_id=appointment.id)
        old_slot = appointment.slot_id
        appointment.slot_id = slot.id
        appointment.doctor_id = slot.doctor_id
        appointment.department_id = slot.doctor.department_id
        audit.record(db, actor, "appointment.rescheduled", "appointment", appointment.appointment_code,
                     {"from_slot": old_slot, "to_slot": slot.id}, ip)
        db.commit()
        db.refresh(appointment)
        return appointment
    except IntegrityError as exc:
        db.rollback()
        raise _unavailable(db, db.get(AppointmentSlot, new_slot_id)) from exc
    except Exception:
        db.rollback()
        raise


def set_status(db: Session, *, appointment_id: int, status: str, actor: User, ip: str | None = None) -> Appointment:
    if actor.role_name not in ("staff", "admin"):
        raise Forbidden()
    if status not in {s.value for s in S}:
        raise ValidationFailed("Unknown appointment status.", message_th="ไม่รู้จักสถานะการนัดหมาย")
    try:
        appointment = _get_locked(db, appointment_id)
        if status == appointment.status:
            db.rollback()
            return appointment
        if status not in TRANSITIONS[appointment.status]:
            raise NotEligible(f"An appointment cannot move from {appointment.status} to {status}.",
                              message_th="ไม่สามารถเปลี่ยนสถานะการนัดหมายตามที่ขอได้", code="invalid_transition")
        if status in (S.completed.value, S.no_show.value) and appointment.slot.start_at > datetime.now(UTC):
            raise NotEligible("A future appointment cannot be marked completed or no-show.",
                              message_th="การนัดหมายในอนาคตไม่สามารถทำเครื่องหมายว่าเสร็จสิ้นหรือไม่มาตามนัดได้",
                              code="invalid_transition")
        previous = appointment.status
        appointment.status = status
        if status == S.cancelled.value:
            appointment.cancelled_at = datetime.now(UTC)
        audit.record(db, actor, "appointment.status_changed", "appointment", appointment.appointment_code,
                     {"from": previous, "to": status}, ip)
        db.commit()
        return appointment
    except Exception:
        db.rollback()
        raise
