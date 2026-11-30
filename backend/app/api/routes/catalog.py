"""Departments, doctors, specializations, services, availability patterns and slots."""
from datetime import date, datetime, time, timedelta

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import admin_only, client_ip
from app.core.config import get_settings
from app.core.errors import Conflict, NotFound, ValidationFailed
from app.database.session import get_db
from app.knowledge_graph import service as graph
from app.models import (
    Appointment, AppointmentSlot, Department, Doctor, DoctorAvailability, Service, Specialization, User, doctor_specializations,
)
from app.repositories import slots as slot_repo
from app.schemas import presenters
from app.schemas.inputs import (
    AvailabilityIn, DepartmentIn, DoctorIn, GenerateSlots, ServiceIn, SlotIn, SlotUpdate, SpecializationIn,
)
from app.services import audit
from app.services.slot_generation import generate_slots

router = APIRouter(tags=["catalog"])


def commit_or_conflict(db: Session, message: str, message_th: str) -> None:
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise Conflict(message, message_th=message_th) from exc


def hhmm(value: str) -> time:
    try:
        return time.fromisoformat(value)
    except ValueError as exc:
        raise ValidationFailed("Please enter a valid time.", message_th="กรุณากรอกเวลาที่ถูกต้อง") from exc


# ---- Departments ---------------------------------------------------------------------------------------------------
@router.get("/departments")
def list_departments(include_inactive: bool = False, db: Session = Depends(get_db)):
    query = select(Department).order_by(Department.name_en)
    if not include_inactive:
        query = query.where(Department.is_active)
    rows = db.scalars(query).unique().all()
    return [{**presenters.department(d), "doctor_count": sum(1 for x in d.doctors if x.is_active),
             "services": [presenters.service(s) for s in d.services if s.is_active]} for d in rows]


@router.post("/departments", status_code=201)
def create_department(body: DepartmentIn, request: Request, user: User = Depends(admin_only), db: Session = Depends(get_db)):
    dept = Department(**body.model_dump())
    db.add(dept)
    audit.record(db, user, "department.created", "department", body.code, None, client_ip(request))
    commit_or_conflict(db, "A department with this code or name already exists.", "มีแผนกที่ใช้รหัสหรือชื่อนี้แล้ว")
    graph.sync_quietly(db)
    return presenters.department(dept)


@router.put("/departments/{department_id}")
def update_department(department_id: int, body: DepartmentIn, request: Request, user: User = Depends(admin_only),
                      db: Session = Depends(get_db)):
    dept = db.get(Department, department_id)
    if not dept:
        raise NotFound("Department not found.", message_th="ไม่พบแผนก")
    for key, value in body.model_dump().items():
        setattr(dept, key, value)
    audit.record(db, user, "department.updated", "department", dept.code, None, client_ip(request))
    commit_or_conflict(db, "A department with this code or name already exists.", "มีแผนกที่ใช้รหัสหรือชื่อนี้แล้ว")
    graph.sync_quietly(db)
    return presenters.department(dept)


# ---- Specializations -----------------------------------------------------------------------------------------------
@router.get("/specializations")
def list_specializations(db: Session = Depends(get_db)):
    return [presenters.specialization(s) for s in db.scalars(select(Specialization).order_by(Specialization.name_en))]


@router.post("/specializations", status_code=201)
def create_specialization(body: SpecializationIn, request: Request, user: User = Depends(admin_only), db: Session = Depends(get_db)):
    spec = Specialization(**body.model_dump())
    db.add(spec)
    audit.record(db, user, "specialization.created", "specialization", body.name_en, None, client_ip(request))
    commit_or_conflict(db, "This specialization already exists.", "มีความเชี่ยวชาญนี้แล้ว")
    graph.sync_quietly(db)
    return presenters.specialization(spec)


# ---- Services ------------------------------------------------------------------------------------------------------
@router.get("/services")
def list_services(department_id: int | None = None, include_inactive: bool = False, db: Session = Depends(get_db)):
    query = select(Service).order_by(Service.name_en)
    if department_id:
        query = query.where(Service.department_id == department_id)
    if not include_inactive:
        query = query.where(Service.is_active)
    return [presenters.service(s) for s in db.scalars(query)]


@router.post("/services", status_code=201)
def create_service(body: ServiceIn, request: Request, user: User = Depends(admin_only), db: Session = Depends(get_db)):
    if not db.get(Department, body.department_id):
        raise NotFound("Department not found.", message_th="ไม่พบแผนก")
    item = Service(**body.model_dump())
    db.add(item)
    audit.record(db, user, "service.created", "service", body.name_en, None, client_ip(request))
    commit_or_conflict(db, "This department already has a service with that name.", "แผนกนี้มีบริการชื่อนี้แล้ว")
    graph.sync_quietly(db)
    return presenters.service(item)


@router.put("/services/{service_id}")
def update_service(service_id: int, body: ServiceIn, request: Request, user: User = Depends(admin_only), db: Session = Depends(get_db)):
    item = db.get(Service, service_id)
    if not item:
        raise NotFound("Service not found.", message_th="ไม่พบบริการ")
    for key, value in body.model_dump().items():
        setattr(item, key, value)
    audit.record(db, user, "service.updated", "service", item.id, None, client_ip(request))
    commit_or_conflict(db, "This department already has a service with that name.", "แผนกนี้มีบริการชื่อนี้แล้ว")
    graph.sync_quietly(db)
    return presenters.service(item)


# ---- Doctors -------------------------------------------------------------------------------------------------------
@router.get("/doctors")
def list_doctors(q: str | None = None, department_id: int | None = None, specialization_id: int | None = None,
                 available_on: date | None = None, include_inactive: bool = False, db: Session = Depends(get_db)):
    query = select(Doctor).order_by(Doctor.full_name)
    if not include_inactive:
        query = query.where(Doctor.is_active)
    if department_id:
        query = query.where(Doctor.department_id == department_id)
    if specialization_id:
        query = query.join(doctor_specializations).where(doctor_specializations.c.specialization_id == specialization_id)
    if q and q.strip():
        like = f"%{q.strip()}%"
        query = query.where(Doctor.full_name.ilike(like) | Doctor.full_name_th.ilike(like))
    doctors = db.scalars(query).unique().all()
    result = []
    for d in doctors:
        start, end = slot_repo.to_utc_range(available_on, available_on) if available_on else (None, None)
        upcoming = slot_repo.available_slots(db, doctor_id=d.id, start=start, end=end, limit=500)
        if available_on and not upcoming:
            continue
        dates = sorted({presenters.slot(s)["date"] for s in upcoming})
        result.append({**presenters.doctor(d, with_schedule=True), "next_available_dates": dates[:5],
                       "available_slot_count": len(upcoming)})
    return result


def _apply_specializations(db: Session, doctor: Doctor, ids: list[int]) -> None:
    rows = db.scalars(select(Specialization).where(Specialization.id.in_(ids))).all() if ids else []
    if len(rows) != len(set(ids)):
        raise ValidationFailed("One of the specializations does not exist.", message_th="ไม่พบความเชี่ยวชาญที่เลือก")
    doctor.specializations = list(rows)


@router.get("/doctors/{doctor_id}")
def get_doctor(doctor_id: int, db: Session = Depends(get_db)):
    doctor = db.get(Doctor, doctor_id)
    if not doctor:
        raise NotFound("Doctor not found.", message_th="ไม่พบแพทย์", code="doctor_not_found")
    return presenters.doctor(doctor, with_schedule=True)


@router.post("/doctors", status_code=201)
def create_doctor(body: DoctorIn, request: Request, user: User = Depends(admin_only), db: Session = Depends(get_db)):
    if not db.get(Department, body.department_id):
        raise NotFound("Department not found.", message_th="ไม่พบแผนก")
    data = body.model_dump(exclude={"specialization_ids"})
    next_id = (db.scalar(select(Doctor.id).order_by(Doctor.id.desc()).limit(1)) or 0) + 1
    doctor = Doctor(doctor_code=f"DOC-{next_id:04d}", **data)
    _apply_specializations(db, doctor, body.specialization_ids)
    db.add(doctor)
    audit.record(db, user, "doctor.created", "doctor", doctor.doctor_code, None, client_ip(request))
    commit_or_conflict(db, "This doctor could not be saved. Please try again.", "ไม่สามารถบันทึกแพทย์ได้ กรุณาลองอีกครั้ง")
    graph.sync_quietly(db)
    return presenters.doctor(doctor, with_schedule=True)


@router.put("/doctors/{doctor_id}")
def update_doctor(doctor_id: int, body: DoctorIn, request: Request, user: User = Depends(admin_only), db: Session = Depends(get_db)):
    doctor = db.get(Doctor, doctor_id)
    if not doctor:
        raise NotFound("Doctor not found.", message_th="ไม่พบแพทย์", code="doctor_not_found")
    if not db.get(Department, body.department_id):
        raise NotFound("Department not found.", message_th="ไม่พบแผนก")
    for key, value in body.model_dump(exclude={"specialization_ids"}).items():
        setattr(doctor, key, value)
    _apply_specializations(db, doctor, body.specialization_ids)
    audit.record(db, user, "doctor.updated", "doctor", doctor.doctor_code, None, client_ip(request))
    db.commit()
    graph.sync_quietly(db)
    return presenters.doctor(db.get(Doctor, doctor.id), with_schedule=True)


@router.delete("/doctors/{doctor_id}")
def deactivate_doctor(doctor_id: int, request: Request, user: User = Depends(admin_only), db: Session = Depends(get_db)):
    """Doctors are deactivated, never deleted, because appointment history refers to them."""
    doctor = db.get(Doctor, doctor_id)
    if not doctor:
        raise NotFound("Doctor not found.", message_th="ไม่พบแพทย์", code="doctor_not_found")
    doctor.is_active = False
    audit.record(db, user, "doctor.deactivated", "doctor", doctor.doctor_code, None, client_ip(request))
    db.commit()
    graph.sync_quietly(db)
    return {"ok": True}


@router.post("/doctors/{doctor_id}/availability", status_code=201)
def add_availability(doctor_id: int, body: AvailabilityIn, request: Request, user: User = Depends(admin_only), db: Session = Depends(get_db)):
    doctor = db.get(Doctor, doctor_id)
    if not doctor:
        raise NotFound("Doctor not found.", message_th="ไม่พบแพทย์", code="doctor_not_found")
    start, end = hhmm(body.start_time), hhmm(body.end_time)
    if end <= start:
        raise ValidationFailed("End time must be after start time.", message_th="เวลาสิ้นสุดต้องอยู่หลังเวลาเริ่มต้น")
    block = DoctorAvailability(doctor_id=doctor_id, weekday=body.weekday, start_time=start, end_time=end, slot_minutes=body.slot_minutes)
    db.add(block)
    audit.record(db, user, "availability.created", "doctor", doctor.doctor_code, body.model_dump(), client_ip(request))
    commit_or_conflict(db, "This doctor already has a block starting at that time.", "แพทย์มีช่วงเวลาที่เริ่มเวลานี้แล้ว")
    return {"id": block.id}


@router.delete("/doctors/{doctor_id}/availability/{availability_id}")
def remove_availability(doctor_id: int, availability_id: int, request: Request, user: User = Depends(admin_only), db: Session = Depends(get_db)):
    block = db.get(DoctorAvailability, availability_id)
    if not block or block.doctor_id != doctor_id:
        raise NotFound("Availability block not found.", message_th="ไม่พบช่วงเวลาทำงาน")
    db.delete(block)
    audit.record(db, user, "availability.deleted", "doctor", doctor_id, None, client_ip(request))
    db.commit()
    return {"ok": True}


# ---- Slots ---------------------------------------------------------------------------------------------------------
@router.get("/slots")
def list_slots(doctor_id: int | None = None, department_id: int | None = None, date_from: date | None = None,
               date_to: date | None = None, limit: int = Query(100, ge=1, le=500), db: Session = Depends(get_db)):
    """Bookable slots only. Always computed from PostgreSQL at request time."""
    start, end = (None, None)
    if date_from or date_to:
        first = date_from or date.today()
        start, end = slot_repo.to_utc_range(first, date_to or first + timedelta(days=60))
    rows = slot_repo.available_slots(db, doctor_id=doctor_id, department_id=department_id, start=start, end=end, limit=limit)
    return [presenters.slot(s) for s in rows]


@router.get("/slots/manage")
def manage_slots(doctor_id: int, date_from: date, date_to: date, user: User = Depends(admin_only), db: Session = Depends(get_db)):
    start, end = slot_repo.to_utc_range(date_from, date_to)
    rows = db.scalars(select(AppointmentSlot).where(AppointmentSlot.doctor_id == doctor_id, AppointmentSlot.start_at >= start,
                                                    AppointmentSlot.start_at < end).order_by(AppointmentSlot.start_at)).unique().all()
    booked = set(db.scalars(select(Appointment.slot_id).where(Appointment.slot_id.in_([r.id for r in rows]),
                                                              Appointment.status != "cancelled"))) if rows else set()
    return [presenters.slot(s, booked=s.id in booked) for s in rows]


@router.post("/slots", status_code=201)
def create_slot(body: SlotIn, request: Request, user: User = Depends(admin_only), db: Session = Depends(get_db)):
    doctor = db.get(Doctor, body.doctor_id)
    if not doctor:
        raise NotFound("Doctor not found.", message_th="ไม่พบแพทย์", code="doctor_not_found")
    start = datetime.combine(body.date, hhmm(body.start_time), tzinfo=get_settings().tz)
    slot = AppointmentSlot(doctor_id=doctor.id, start_at=start, end_at=start + timedelta(minutes=body.duration_minutes))
    db.add(slot)
    audit.record(db, user, "slot.created", "doctor", doctor.doctor_code, {"start": start.isoformat()}, client_ip(request))
    commit_or_conflict(db, "This doctor already has a slot at that time.", "แพทย์มีช่วงเวลานี้แล้ว")
    return presenters.slot(db.get(AppointmentSlot, slot.id))


@router.post("/slots/generate")
def generate(body: GenerateSlots, request: Request, user: User = Depends(admin_only), db: Session = Depends(get_db)):
    if body.date_to < body.date_from or (body.date_to - body.date_from).days > 120:
        raise ValidationFailed("Choose a date range of up to 120 days.", message_th="กรุณาเลือกช่วงวันที่ไม่เกิน 120 วัน")
    created = generate_slots(db, body.date_from, body.date_to, doctor_id=body.doctor_id)
    audit.record(db, user, "slot.generated", "slot", None, {"created": created, "from": str(body.date_from), "to": str(body.date_to)}, client_ip(request))
    db.commit()
    return {"created": created}


@router.put("/slots/{slot_id}")
def update_slot(slot_id: int, body: SlotUpdate, request: Request, user: User = Depends(admin_only), db: Session = Depends(get_db)):
    slot = db.get(AppointmentSlot, slot_id)
    if not slot:
        raise NotFound("Slot not found.", message_th="ไม่พบช่วงเวลา", code="slot_not_found")
    slot.is_active = body.is_active
    audit.record(db, user, "slot.updated", "slot", slot.id, {"is_active": body.is_active}, client_ip(request))
    db.commit()
    return presenters.slot(slot)
