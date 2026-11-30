from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends
from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.api.deps import staff_only
from app.core.config import get_settings
from app.database.session import get_db
from app.models import Appointment, AppointmentSlot, Department, Patient, User
from app.repositories.slots import to_utc_range

router = APIRouter(prefix="/stats", tags=["stats"])


@router.get("/overview")
def overview(_: User = Depends(staff_only), db: Session = Depends(get_db)):
    tz = get_settings().tz
    now = datetime.now(UTC)
    today = now.astimezone(tz).date()
    day_start, day_end = to_utc_range(today, today)
    week_first = today - timedelta(days=today.weekday())
    week_start, week_end = to_utc_range(week_first, week_first + timedelta(days=6))
    appts = select(Appointment.id).join(AppointmentSlot, Appointment.slot_id == AppointmentSlot.id)

    def count(*where) -> int:
        return db.scalar(select(func.count()).select_from(appts.where(*where).subquery()))

    active = Appointment.status != "cancelled"
    trend_first, trend_last = today - timedelta(days=13), today + timedelta(days=7)
    trend_start, trend_end = to_utc_range(trend_first, trend_last)
    local_day = func.date(func.timezone(get_settings().hospital_timezone, AppointmentSlot.start_at))
    rows = db.execute(
        select(local_day.label("day"), func.count().label("total"),
               func.sum(case((Appointment.status == "completed", 1), else_=0)).label("completed"),
               func.sum(case((Appointment.status == "cancelled", 1), else_=0)).label("cancelled"))
        .select_from(Appointment).join(AppointmentSlot, Appointment.slot_id == AppointmentSlot.id)
        .where(AppointmentSlot.start_at >= trend_start, AppointmentSlot.start_at < trend_end).group_by("day")).all()
    by_day = {r.day: r for r in rows}
    trend = []
    for i in range((trend_last - trend_first).days + 1):
        day = trend_first + timedelta(days=i)
        row = by_day.get(day)
        trend.append({"date": day.isoformat(), "total": row.total if row else 0,
                      "completed": int(row.completed) if row else 0, "cancelled": int(row.cancelled) if row else 0})
    departments = db.execute(
        select(Department.name_en, Department.name_th, func.count(Appointment.id))
        .join(Appointment, Appointment.department_id == Department.id, isouter=True)
        .group_by(Department.id).order_by(func.count(Appointment.id).desc())).all()
    return {
        "total_patients": db.scalar(select(func.count(Patient.id))),
        "total_appointments": count(),
        "today": count(AppointmentSlot.start_at >= day_start, AppointmentSlot.start_at < day_end, active),
        "this_week": count(AppointmentSlot.start_at >= week_start, AppointmentSlot.start_at < week_end, active),
        "upcoming": count(AppointmentSlot.start_at > now, Appointment.status.in_(("pending", "confirmed"))),
        "completed": count(Appointment.status == "completed"),
        "cancelled": count(Appointment.status == "cancelled"),
        "no_show": count(Appointment.status == "no_show"),
        "trend": trend,
        "by_department": [{"name_en": n, "name_th": t, "total": c} for n, t, c in departments],
    }
