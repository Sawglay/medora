"""The controlled functions Medora's AI may request.

The model can only ask. For each request the backend validates input, derives the acting patient from the
login (never from model output), applies business rules, and returns structured data. Functions that change
records stop at a pending action, which only the patient's own confirmation can release.
"""
import json
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Any

from pydantic import BaseModel, ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai import actions, rag
from app.api.routes.appointments import patient_appointments
from app.core.errors import AppError, NotFound
from app.knowledge_graph import service as graph
from app.models import Appointment, AppointmentSlot, Conversation, Department, Doctor, User
from app.repositories import slots as slot_repo
from app.schemas import presenters
from app.services import patients as patient_service, settings_service


@dataclass
class ToolContext:
    db: Session
    user: User
    conversation: Conversation
    language: str
    ip: str | None = None
    cards: list[dict] = field(default_factory=list)
    graph_source: str | None = None


def text(desc: str) -> dict:
    return {"type": ["string", "null"], "description": desc}


def integer(desc: str) -> dict:
    return {"type": ["integer", "null"], "description": desc}


def fn(name: str, description: str, properties: dict) -> dict:
    # strict mode gives structured output: the model must return arguments matching this schema exactly.
    return {"type": "function", "function": {
        "name": name, "description": description, "strict": True,
        "parameters": {"type": "object", "properties": properties, "required": list(properties), "additionalProperties": False}}}


TOOL_SCHEMAS = [
    fn("get_hospital_information", "Search the hospital knowledge base (hours, location, policies, procedures, FAQs).",
       {"query": {"type": "string", "description": "The patient's question"}}),
    fn("get_departments", "List the hospital's departments and their services.", {}),
    fn("search_doctors", "Find real doctors by department, specialization, service, name or available date. Use null for unknown filters.",
       {"topic": text("Department, specialization or service, e.g. 'heart specialist' or 'ผิวหนัง'"),
        "doctor_name": text("Part of a doctor's name"),
        "available_date": text("Only doctors free on this date, YYYY-MM-DD")}),
    fn("get_doctor_details", "Get one doctor's profile and upcoming available dates.", {"doctor_id": {"type": "integer"}}),
    fn("check_available_slots", "Get live bookable times. Provide a doctor_id or a department.",
       {"doctor_id": integer("Doctor id from search_doctors"), "department": text("Department name"),
        "date_from": text("Start date, YYYY-MM-DD"), "date_to": text("End date, YYYY-MM-DD"),
        "reschedule_appointment_id": integer("Set when finding a new time for an existing appointment")}),
    fn("register_patient", "Prepare the patient's registration for confirmation. Pass null for anything not yet provided; missing fields are returned.",
       {"full_name": text("Full name"), "date_of_birth": text("YYYY-MM-DD"), "gender": text("male, female, other, prefer_not_to_say, or null"),
        "phone": text("Phone number"), "email": text("Email address"), "preferred_language": text("en or th"),
        "reason_for_visit": text("Administrative reason for visiting"), "preferred_department": text("Department name")}),
    fn("get_patient_profile", "Get the logged-in patient's own profile.", {}),
    fn("create_appointment", "Prepare a booking summary for a slot. This does not book; the patient must confirm.",
       {"slot_id": {"type": "integer"}, "reason": text("Reason for the visit")}),
    fn("cancel_appointment", "Prepare a cancellation for confirmation. This does not cancel yet.",
       {"appointment_id": {"type": "integer"}, "reason": text("Optional reason")}),
    fn("reschedule_appointment", "Prepare moving an appointment to a new slot. This does not move it yet.",
       {"appointment_id": {"type": "integer"}, "new_slot_id": {"type": "integer"}}),
    fn("get_patient_appointments", "List the logged-in patient's appointments.",
       {"scope": {"type": "string", "enum": ["upcoming", "history", "all"]}}),
]


class Empty(BaseModel):
    pass


class HospitalQuery(BaseModel):
    query: str


class DoctorSearch(BaseModel):
    topic: str | None = None
    doctor_name: str | None = None
    available_date: str | None = None


class DoctorId(BaseModel):
    doctor_id: int


class SlotQuery(BaseModel):
    doctor_id: int | None = None
    department: str | None = None
    date_from: str | None = None
    date_to: str | None = None
    reschedule_appointment_id: int | None = None


class RegisterArgs(BaseModel):
    full_name: str | None = None
    date_of_birth: str | None = None
    gender: str | None = None
    phone: str | None = None
    email: str | None = None
    preferred_language: str | None = None
    reason_for_visit: str | None = None
    preferred_department: str | None = None


class CreateArgs(BaseModel):
    slot_id: int
    reason: str | None = None


class CancelArgs(BaseModel):
    appointment_id: int
    reason: str | None = None


class RescheduleArgs(BaseModel):
    appointment_id: int
    new_slot_id: int


class ScopeArgs(BaseModel):
    scope: str = "upcoming"


def _iso(value: str | None, name: str) -> date | None:
    if not value:
        return None
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise AppError(f"{name} must be a real date in YYYY-MM-DD format.", code="invalid_date",
                       message_th="วันที่ไม่ถูกต้อง") from exc


def _doctor_card(db: Session, d: Doctor, on_day: date | None = None) -> dict:
    start, end = slot_repo.to_utc_range(on_day, on_day) if on_day else (None, None)
    upcoming = slot_repo.available_slots(db, doctor_id=d.id, start=start, end=end, limit=60)
    shown = [presenters.slot(s) for s in upcoming]
    return {"id": d.id, "full_name": d.full_name, "full_name_th": d.full_name_th, "department_en": d.department.name_en,
            "department_th": d.department.name_th, "specializations_en": [s.name_en for s in d.specializations],
            "specializations_th": [s.name_th for s in d.specializations],
            "profile_en": d.bio_en, "profile_th": d.bio_th,
            "available_dates": sorted({s["date"] for s in shown})[:5], "next_slots": shown[:4]}


def get_hospital_information(ctx: ToolContext, a: HospitalQuery) -> dict:
    passages = rag.search(ctx.db, a.query, ctx.language)
    if not passages:
        return {"found": False, "note": "No matching hospital information. Say you do not have it; do not guess."}
    ctx.cards.append({"type": "sources", "items": sorted({p["title"] for p in passages})})
    return {"found": True, "passages": [{"title": p["title"], "text": p["text"]} for p in passages]}


def get_departments(ctx: ToolContext, _: Empty) -> dict:
    rows = ctx.db.scalars(select(Department).where(Department.is_active).order_by(Department.name_en)).unique().all()
    departments = [{"id": d.id, "name_en": d.name_en, "name_th": d.name_th, "description_en": d.description_en,
                    "description_th": d.description_th, "location_en": d.location_en, "location_th": d.location_th,
                    "services": [s.name_en for s in d.services if s.is_active]} for d in rows]
    # This stays in the chat: a department tap sends a normal conversation message.
    ctx.cards.append({"type": "departments", "items": departments})
    return {"departments": departments}


def search_doctors(ctx: ToolContext, a: DoctorSearch) -> dict:
    db = ctx.db
    day = _iso(a.available_date, "available_date")
    query = select(Doctor).where(Doctor.is_active).order_by(Doctor.full_name)
    if a.topic and a.topic.strip():
        ids, ctx.graph_source = graph.find_doctor_ids(db, a.topic)
        query = query.where(Doctor.id.in_(ids or [0]))
    if a.doctor_name and a.doctor_name.strip():
        name = a.doctor_name.strip()
        for prefix in ("dr.", "dr ", "doctor ", "หมอ", "นพ.", "พญ."):
            if name.lower().startswith(prefix):
                name = name[len(prefix):].strip()
        like = f"%{name}%"
        query = query.where(Doctor.full_name.ilike(like) | Doctor.full_name_th.ilike(like))
    doctors = db.scalars(query).unique().all()
    cards = [_doctor_card(db, d, day) for d in doctors]
    if day:
        cards = [c for c in cards if c["next_slots"]]
    if not cards:
        return {"count": 0, "doctors": [], "note": "No doctors matched. Do not invent one. Offer the department list or another date."}
    ctx.cards.append({"type": "doctors", "items": cards})
    return {"count": len(cards), "knowledge_source": ctx.graph_source,
            "doctors": [{k: c[k] for k in ("id", "full_name", "department_en", "specializations_en", "available_dates")} for c in cards]}


def get_doctor_details(ctx: ToolContext, a: DoctorId) -> dict:
    doctor = ctx.db.get(Doctor, a.doctor_id)
    if not doctor or not doctor.is_active:
        raise NotFound("That doctor was not found.", message_th="ไม่พบแพทย์", code="doctor_not_found")
    card = _doctor_card(ctx.db, doctor)
    ctx.cards.append({"type": "doctors", "items": [card]})
    return {"doctor": {**presenters.doctor(doctor), "available_dates": card["available_dates"]},
            "graph_context": graph.doctor_context(doctor.id)}


def check_available_slots(ctx: ToolContext, a: SlotQuery) -> dict:
    db = ctx.db
    department_id = None
    if a.department:
        dept = patient_service.resolve_department(db, a.department)
        if dept is None:
            return {"count": 0, "slots": [], "note": "That department does not exist. Offer get_departments."}
        department_id = dept.id
    if a.doctor_id is not None and not db.get(Doctor, a.doctor_id):
        raise NotFound("That doctor was not found.", message_th="ไม่พบแพทย์", code="doctor_not_found")
    if a.doctor_id is None and department_id is None:
        return {"count": 0, "slots": [], "note": "Ask which doctor or department the patient wants."}
    if a.reschedule_appointment_id is not None:
        _own_appointment(ctx, a.reschedule_appointment_id)
    first = _iso(a.date_from, "date_from") or date.today()
    last = _iso(a.date_to, "date_to") or first + timedelta(days=14)
    start, end = slot_repo.to_utc_range(first, last)
    rows = slot_repo.available_slots(db, doctor_id=a.doctor_id, department_id=department_id, start=start, end=end, limit=16)
    slots = [presenters.slot(s) for s in rows]
    if not slots:
        return {"count": 0, "slots": [], "note": "No available times in that range. Offer a wider date range; do not invent times."}
    ctx.cards.append({"type": "slots", "items": slots, "reschedule_appointment_id": a.reschedule_appointment_id})
    return {"count": len(slots), "slots": [{k: s[k] for k in ("id", "doctor_name", "department_en", "date", "time")} for s in slots]}


def _own_appointment(ctx: ToolContext, appointment_id: int) -> Appointment:
    appointment = ctx.db.get(Appointment, appointment_id)
    if not appointment or not ctx.user.patient or appointment.patient_id != ctx.user.patient.id:
        raise NotFound("That appointment was not found.", message_th="ไม่พบการนัดหมาย", code="appointment_not_found")
    return appointment


def register_patient(ctx: ToolContext, a: RegisterArgs) -> dict:
    if ctx.user.patient:
        return {"status": "already_registered", "patient_id": ctx.user.patient.patient_code}
    values = a.model_dump()
    missing = [f for f in patient_service.REQUIRED_FIELDS if not (values.get(f) or "").strip()]
    if missing:
        return {"status": "missing_fields", "missing": missing, "note": "Ask only for these."}
    dept = patient_service.resolve_department(ctx.db, a.preferred_department)
    if dept is None:
        return {"status": "invalid_field", "field": "preferred_department", "note": "Department not found. Offer get_departments."}
    data = patient_service.RegistrationData(
        full_name=a.full_name, date_of_birth=a.date_of_birth, gender=a.gender, phone=a.phone, email=a.email,
        preferred_language=a.preferred_language, reason_for_visit=a.reason_for_visit, department_id=dept.id)
    clean = patient_service.validate_registration(ctx.db, data)
    return actions.propose_registration(ctx, clean, dept)


def get_patient_profile(ctx: ToolContext, _: Empty) -> dict:
    if not ctx.user.patient:
        return {"registered": False}
    return {"registered": True, "profile": presenters.patient(ctx.user.patient, detail=True)}


def create_appointment(ctx: ToolContext, a: CreateArgs) -> dict:
    return actions.propose_booking(ctx, a.slot_id, a.reason)


def cancel_appointment(ctx: ToolContext, a: CancelArgs) -> dict:
    return actions.propose_cancellation(ctx, _own_appointment(ctx, a.appointment_id), a.reason)


def reschedule_appointment(ctx: ToolContext, a: RescheduleArgs) -> dict:
    return actions.propose_reschedule(ctx, _own_appointment(ctx, a.appointment_id), a.new_slot_id)


def get_patient_appointments(ctx: ToolContext, a: ScopeArgs) -> dict:
    if not ctx.user.patient:
        return {"registered": False, "appointments": []}
    rows = patient_appointments(ctx.db, ctx.user.patient.id, a.scope)[:10]
    items = [presenters.appointment(x) for x in rows]
    if items:
        ctx.cards.append({"type": "appointments", "items": items})
    return {"registered": True, "appointments": [
        {k: x[k] for k in ("id", "appointment_code", "status", "doctor_name", "department_en", "date", "time")} for x in items]}


REGISTRY: dict[str, tuple[Any, type[BaseModel]]] = {
    "get_hospital_information": (get_hospital_information, HospitalQuery), "get_departments": (get_departments, Empty),
    "search_doctors": (search_doctors, DoctorSearch), "get_doctor_details": (get_doctor_details, DoctorId),
    "check_available_slots": (check_available_slots, SlotQuery), "register_patient": (register_patient, RegisterArgs),
    "get_patient_profile": (get_patient_profile, Empty), "create_appointment": (create_appointment, CreateArgs),
    "cancel_appointment": (cancel_appointment, CancelArgs), "reschedule_appointment": (reschedule_appointment, RescheduleArgs),
    "get_patient_appointments": (get_patient_appointments, ScopeArgs),
}


def execute(ctx: ToolContext, name: str, raw_arguments: str) -> dict:
    """Run one tool request. Errors go back to the model as data so it can explain them."""
    entry = REGISTRY.get(name)
    if entry is None:
        return {"ok": False, "error": "unknown_tool"}
    handler, schema = entry
    try:
        args = schema.model_validate(json.loads(raw_arguments or "{}"))
    except (ValidationError, json.JSONDecodeError):
        return {"ok": False, "error": "invalid_arguments"}
    try:
        return {"ok": True, **handler(ctx, args)}
    except AppError as exc:
        return {"ok": False, "error": exc.code, "message": exc.message_th if ctx.language == "th" else exc.message,
                "field": exc.details.get("field"),
                "alternatives": [{k: s[k] for k in ("id", "doctor_name", "date", "time")} for s in exc.details.get("alternatives", [])]}
