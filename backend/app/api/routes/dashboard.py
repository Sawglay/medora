from datetime import UTC, date, datetime, timedelta
from typing import Literal

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import case, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import admin_only, client_ip, staff_only
from app.core.config import get_settings
from app.core.errors import Conflict, NotFound, ValidationFailed
from app.database.session import get_db
from app.models import Appointment, AppointmentSlot, BedWard, Department, Doctor, Patient, User
from app.repositories.slots import active_booking_exists, to_utc_range
from app.services import audit, booking
from app.services.patients import latest_registration_departments

router = APIRouter(tags=["dashboard"])


def ward_record(ward: BedWard) -> dict:
    return {key: getattr(ward, key) for key in ("id", "name", "is_icu", "total", "occupied", "revision", "updated_at")}


class WardInput(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    is_icu: bool
    total: int = Field(ge=0, le=100000)
    occupied: int = Field(ge=0, le=100000)

    @model_validator(mode="after")
    def validate_capacity(self):
        self.name = self.name.strip()
        if not self.name or self.occupied > self.total:
            raise ValidationFailed("Enter a ward name and an occupied count within total capacity.",
                                   message_th="กรอกชื่อหอผู้ป่วยและจำนวนเตียงที่ใช้ไม่เกินจำนวนเตียงทั้งหมด")
        return self


class WardUpdate(WardInput):
    revision: int = Field(ge=1)


@router.get("/bed-wards")
def list_wards(_: User = Depends(staff_only), db: Session = Depends(get_db)):
    return [ward_record(ward) for ward in db.scalars(select(BedWard).order_by(BedWard.name))]


def save_ward(db: Session, ward: BedWard, user: User, request: Request, action: str):
    try:
        db.flush()
        audit.record(db, user, action, "bed_ward", ward.id, ward_record(ward) | {"updated_at": ward.updated_at.isoformat()},
                     ip=client_ip(request))
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise Conflict("A ward with that name already exists.", message_th="มีหอผู้ป่วยชื่อนี้แล้ว") from exc
    return ward_record(ward)


@router.post("/bed-wards", status_code=201)
def create_ward(body: WardInput, request: Request, user: User = Depends(admin_only), db: Session = Depends(get_db)):
    ward = BedWard(**body.model_dump())
    db.add(ward)
    return save_ward(db, ward, user, request, "bed_ward.created")


@router.put("/bed-wards/{ward_id}")
def update_ward(ward_id: int, body: WardUpdate, request: Request,
                user: User = Depends(admin_only), db: Session = Depends(get_db)):
    ward = db.get(BedWard, ward_id, with_for_update=True)
    if not ward:
        raise NotFound()
    if ward.revision != body.revision:
        raise Conflict("This ward changed. Refresh it before saving again.",
                       message_th="ข้อมูลหอผู้ป่วยเปลี่ยนแล้ว กรุณาโหลดใหม่ก่อนบันทึก")
    for key, value in body.model_dump(exclude={"revision"}).items():
        setattr(ward, key, value)
    ward.revision += 1
    return save_ward(db, ward, user, request, "bed_ward.updated")


def patient_metrics(db: Session, today: date, department_id: int | None):
    latest = latest_registration_departments()
    age = func.extract("year", func.age(today, Patient.date_of_birth))
    group = case((age < 3, "infants"), (age < 13, "children"), (age < 20, "teenagers"),
                 (age < 65, "adults"), else_="elderly")
    gender = case((Patient.gender == "male", "male"), (Patient.gender == "female", "female"), else_="other")
    demographic_query = select(group.label("age_group"), gender.label("gender_group"), func.count()).select_from(Patient)
    if department_id is not None:
        demographic_query = demographic_query.join(latest, latest.c.patient_id == Patient.id).where(
            latest.c.preferred_department_id == department_id)
    groups = {key: {"age_group": key, "male": 0, "female": 0, "other": 0}
              for key in ("infants", "children", "teenagers", "adults", "elderly")}
    for age_group, gender_key, count in db.execute(demographic_query.group_by("age_group", "gender_group")):
        groups[age_group][gender_key] = count
    distribution = db.execute(
        select(Department.id, Department.name_en, Department.name_th, func.count(latest.c.patient_id).label("count"))
        .outerjoin(latest, latest.c.preferred_department_id == Department.id)
        .group_by(Department.id).order_by(Department.name_en)
    )
    departments = [dict(row) for row in distribution.mappings()]
    unassigned = db.scalar(select(func.count(Patient.id)).outerjoin(latest, latest.c.patient_id == Patient.id)
                           .where(latest.c.preferred_department_id.is_(None)))
    return list(groups.values()), departments, unassigned


def doctor_metrics(db: Session, now: datetime, department_id: int | None):
    open_slot = select(AppointmentSlot.id).where(
        AppointmentSlot.doctor_id == Doctor.id, AppointmentSlot.start_at <= now, AppointmentSlot.end_at > now,
        AppointmentSlot.is_active, ~active_booking_exists()
    ).exists()
    query = (select(Department.id, Department.name_en, Department.name_th, func.count(Doctor.id).label("total"),
                    func.count(Doctor.id).filter(Doctor.is_active, Department.is_active, open_slot).label("available"))
             .outerjoin(Doctor, Doctor.department_id == Department.id).group_by(Department.id).order_by(Department.name_en))
    if department_id is not None:
        query = query.where(Department.id == department_id)
    return [dict(row) for row in db.execute(query).mappings()]


@router.get("/stats/dashboard")
def dashboard(date_from: date | None = None, date_to: date | None = None,
              department_id: int | None = Query(None, gt=0), period: Literal["day", "week", "month"] = "day",
              _: User = Depends(staff_only), db: Session = Depends(get_db)):
    now = datetime.now(UTC)
    today = now.astimezone(get_settings().tz).date()
    if any(value and not date(1900, 2, 1) <= value <= date(9998, 12, 31) for value in (date_from, date_to)):
        raise ValidationFailed("Choose dates between February 1900 and December 9998.",
                               message_th="เลือกวันที่ระหว่างกุมภาพันธ์ 1900 ถึงธันวาคม 9998")
    first = date_from or (date_to or today) - timedelta(days=29)
    last = date_to or (max(first, today) if date_from else today + timedelta(days=7))
    if not (date(1900, 1, 1) <= first <= last <= date(9998, 12, 31)) or (last - first).days > 365:
        raise ValidationFailed("Choose a date range of up to 366 days.", message_th="เลือกช่วงวันที่ไม่เกิน 366 วัน")
    start, end = to_utc_range(first, last)
    today_start, today_end = to_utc_range(today, today)
    local_start = func.timezone(get_settings().hospital_timezone, AppointmentSlot.start_at)
    bucket = func.date(func.date_trunc(period, local_start))
    base = select().select_from(Appointment).join(AppointmentSlot, Appointment.slot_id == AppointmentSlot.id)
    if department_id is not None:
        base = base.where(Appointment.department_id == department_id)
    in_range = (AppointmentSlot.start_at >= start) & (AppointmentSlot.start_at < end)
    completed = Appointment.status == "completed"
    cancelled = Appointment.status == "cancelled"
    count = func.count(Appointment.id)
    totals = db.execute(base.with_only_columns(
        count.filter(AppointmentSlot.start_at >= today_start, AppointmentSlot.start_at < today_end, ~cancelled).label("today"),
        count.filter(AppointmentSlot.start_at > now, Appointment.status.in_(booking.ACTIVE)).label("upcoming"),
        count.filter(completed, in_range if date_from or date_to else True).label("completed"),
        count.filter(cancelled, in_range if date_from or date_to else True).label("cancelled"),
    )).mappings().one()
    trend_rows = db.execute(base.with_only_columns(bucket.label("date"), count.label("total"),
                                                   count.filter(completed).label("completed"),
                                                   count.filter(cancelled).label("cancelled"))
                            .where(in_range).group_by("date").order_by("date")).mappings()
    trend = {row["date"]: dict(row) for row in trend_rows}
    days = first
    while days <= last:
        key = days if period == "day" else days - timedelta(days=days.weekday()) if period == "week" else days.replace(day=1)
        trend.setdefault(key, {"date": key, "total": 0, "completed": 0, "cancelled": 0})
        days += timedelta(days=1)
    groups, departments, unassigned = patient_metrics(db, today, department_id)
    wards = list(db.scalars(select(BedWard)))

    def capacity(rows):
        return {"wards": len(rows), "total": sum(row.total for row in rows), "occupied": sum(row.occupied for row in rows)}

    return {"capacity": capacity(wards), "icu": capacity([ward for ward in wards if ward.is_icu]),
            "demographics": groups, "departments": departments, "unassigned": unassigned,
            "doctors": doctor_metrics(db, now, department_id), "appointments": dict(totals),
            "trend": [trend[key] for key in sorted(trend)], "window": {"from": first, "to": last}}


