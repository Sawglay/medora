"""Live availability queries. These always read PostgreSQL, never the knowledge graph."""
from datetime import UTC, datetime, timedelta

from sqlalchemy import and_, exists, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import Appointment, AppointmentSlot, AppointmentStatus, Doctor


def active_booking_exists(slot_id_column=AppointmentSlot.id):
    return exists().where(and_(Appointment.slot_id == slot_id_column,
                               Appointment.status != AppointmentStatus.cancelled.value))


def available_slots(db: Session, *, doctor_id: int | None = None, department_id: int | None = None,
                    start: datetime | None = None, end: datetime | None = None,
                    exclude_slot_id: int | None = None, limit: int = 200) -> list[AppointmentSlot]:
    now = datetime.now(UTC)
    query = (select(AppointmentSlot).join(Doctor, AppointmentSlot.doctor_id == Doctor.id)
             .where(AppointmentSlot.is_active, Doctor.is_active,
                    AppointmentSlot.start_at > max(start or now, now), ~active_booking_exists()))
    if end:
        query = query.where(AppointmentSlot.start_at < end)
    if doctor_id:
        query = query.where(AppointmentSlot.doctor_id == doctor_id)
    if department_id:
        query = query.where(Doctor.department_id == department_id)
    if exclude_slot_id:
        query = query.where(AppointmentSlot.id != exclude_slot_id)
    return list(db.scalars(query.order_by(AppointmentSlot.start_at, AppointmentSlot.doctor_id).limit(limit)).unique())


def alternatives_for(db: Session, slot: AppointmentSlot, limit: int = 5) -> list[AppointmentSlot]:
    """Same doctor first, then colleagues in the same department."""
    same = available_slots(db, doctor_id=slot.doctor_id, start=slot.start_at - timedelta(days=1), limit=limit,
                           exclude_slot_id=slot.id)
    if len(same) >= limit:
        return same
    others = available_slots(db, department_id=slot.doctor.department_id, limit=40, exclude_slot_id=slot.id)
    seen = {s.id for s in same}
    return (same + [s for s in others if s.id not in seen and s.doctor_id != slot.doctor_id])[:limit]


def to_utc_range(day_from, day_to) -> tuple[datetime, datetime]:
    """Convert inclusive hospital-local dates to a half-open UTC-aware range."""
    tz = get_settings().tz
    start = datetime(day_from.year, day_from.month, day_from.day, tzinfo=tz)
    end = datetime(day_to.year, day_to.month, day_to.day, tzinfo=tz) + timedelta(days=1)
    return start, end
