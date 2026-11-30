"""Two-phase execution of anything that changes a record.

Phase one (propose_*): validate, store a pending action with a single-use token, show a summary.
Phase two (execute): runs only from the patient's own "yes" or Confirm press, handled in backend code.
The model has no tool that reaches phase two, so it cannot book by itself.
"""
from datetime import date, datetime, UTC
from secrets import token_urlsafe
from typing import TYPE_CHECKING

from sqlalchemy.orm import Session

from app.core.errors import AppError, NotFound
from app.models import Appointment, AppointmentSlot, Conversation, Department, User
from app.repositories import slots as slot_repo
from app.schemas import presenters
from app.services import booking, patients as patient_service
from app.services.patients import RegistrationData

if TYPE_CHECKING:
    from app.ai.tools import ToolContext

PENDING_MINUTES = 15


def _store(ctx: "ToolContext", kind: str, payload: dict, summary: dict) -> dict:
    token = token_urlsafe(16)
    ctx.conversation.pending_action = {"token": token, "kind": kind, "payload": payload, "summary": summary,
                                       "created_at": datetime.now(UTC).isoformat()}
    ctx.cards.append({"type": "confirmation", "kind": kind, "token": token, "summary": summary})
    return {"status": "awaiting_confirmation", "saved": False,
            "note": "Nothing is saved yet. Ask the patient to review the summary card and confirm."}


def _require_patient(user: User):
    if not user.patient:
        raise NotFound("Please complete your patient registration first.", message_th="กรุณาลงทะเบียนผู้ป่วยก่อน",
                       code="registration_required")
    return user.patient


def _check_slot(db: Session, slot_id: int, user: User, ignore_appointment_id: int | None = None) -> AppointmentSlot:
    """A read-only check at proposal time. booking.py repeats it under a row lock at commit time."""
    slot = db.get(AppointmentSlot, slot_id)
    if not slot:
        raise NotFound("That appointment slot does not exist.", message_th="ไม่พบช่วงเวลานัดหมายนี้", code="slot_not_found")
    booking._assert_bookable(db, slot, ignore_appointment_id=ignore_appointment_id)
    booking._assert_patient_free(db, _require_patient(user), slot, ignore_id=ignore_appointment_id)
    return slot


def propose_registration(ctx: "ToolContext", clean: RegistrationData, dept: Department) -> dict:
    summary = {"full_name": clean.full_name, "date_of_birth": clean.date_of_birth.isoformat(), "gender": clean.gender,
               "phone": clean.phone, "email": clean.email, "preferred_language": clean.preferred_language,
               "reason_for_visit": clean.reason_for_visit, "department_en": dept.name_en, "department_th": dept.name_th}
    payload = {**summary, "department_id": dept.id}
    return _store(ctx, "register", payload, summary)


def _slot_summary(slot: AppointmentSlot, patient) -> dict:
    data = presenters.slot(slot)
    return {"patient_name": patient.full_name, "patient_code": patient.patient_code, "doctor_name": data["doctor_name"],
            "doctor_name_th": data["doctor_name_th"], "department_en": data["department_en"], "department_th": data["department_th"],
            "date": data["date"], "time": data["time"]}


def propose_booking(ctx: "ToolContext", slot_id: int, reason: str | None) -> dict:
    patient = _require_patient(ctx.user)
    slot = _check_slot(ctx.db, slot_id, ctx.user)
    return _store(ctx, "book", {"slot_id": slot.id, "reason": reason}, _slot_summary(slot, patient))


def propose_cancellation(ctx: "ToolContext", appointment: Appointment, reason: str | None) -> dict:
    booking._assert_changeable(ctx.db, appointment, ctx.user)
    return _store(ctx, "cancel", {"appointment_id": appointment.id, "reason": reason}, presenters.appointment(appointment))


def propose_reschedule(ctx: "ToolContext", appointment: Appointment, new_slot_id: int) -> dict:
    booking._assert_changeable(ctx.db, appointment, ctx.user)
    slot = _check_slot(ctx.db, new_slot_id, ctx.user, ignore_appointment_id=appointment.id)
    summary = {"appointment_code": appointment.appointment_code, "old_date": presenters.appointment(appointment)["date"],
               "old_time": presenters.appointment(appointment)["time"], **_slot_summary(slot, appointment.patient)}
    return _store(ctx, "reschedule", {"appointment_id": appointment.id, "new_slot_id": slot.id}, summary)


def is_expired(pending: dict) -> bool:
    return (datetime.now(UTC) - datetime.fromisoformat(pending["created_at"])).total_seconds() > PENDING_MINUTES * 60


def execute(db: Session, conversation: Conversation, user: User, pending: dict, ip: str | None) -> dict:
    """Carry out a confirmed action and return the result. Errors surface as AppError."""
    kind, payload, token = pending["kind"], pending["payload"], pending["token"]
    if kind == "register":
        data = RegistrationData(
            full_name=payload["full_name"], date_of_birth=date.fromisoformat(payload["date_of_birth"]), gender=payload["gender"],
            phone=payload["phone"], email=payload["email"], preferred_language=payload["preferred_language"],
            reason_for_visit=payload["reason_for_visit"], department_id=payload["department_id"])
        patient = patient_service.register(db, data, channel="chatbot", actor=user, link_user=user, ip=ip)
        db.commit()
        return {"kind": kind, "code": patient.patient_code, "patient": presenters.patient(patient, detail=True)}
    if kind == "book":
        appointment = booking.create(db, patient=_require_patient(user), slot_id=payload["slot_id"], actor=user,
                                     reason=payload.get("reason"), channel="chatbot",
                                     idempotency_key=f"chat:{token}", ip=ip)
    elif kind == "cancel":
        appointment = booking.cancel(db, appointment_id=payload["appointment_id"], actor=user, reason=payload.get("reason"), ip=ip)
    elif kind == "reschedule":
        appointment = booking.reschedule(db, appointment_id=payload["appointment_id"], new_slot_id=payload["new_slot_id"], actor=user, ip=ip)
    else:
        raise AppError("Unknown action.")
    return {"kind": kind, "code": appointment.appointment_code, "appointment": presenters.appointment(appointment)}


