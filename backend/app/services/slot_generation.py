from datetime import date, datetime, timedelta

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import AppointmentSlot, DoctorAvailability


def generate_slots(db: Session, first: date, last: date, doctor_id: int | None = None) -> int:
    """Create slots from weekly patterns. Existing slots are left untouched, so re-running is safe."""
    tz = get_settings().tz
    query = select(DoctorAvailability).where(DoctorAvailability.is_active)
    if doctor_id:
        query = query.where(DoctorAvailability.doctor_id == doctor_id)
    blocks = db.scalars(query).all()
    rows = []
    day = first
    while day <= last:
        for block in (b for b in blocks if b.weekday == day.weekday()):
            cursor = datetime.combine(day, block.start_time, tzinfo=tz)
            stop = datetime.combine(day, block.end_time, tzinfo=tz)
            step = timedelta(minutes=block.slot_minutes)
            while cursor + step <= stop:
                rows.append({"doctor_id": block.doctor_id, "start_at": cursor, "end_at": cursor + step})
                cursor += step
        day += timedelta(days=1)
    if not rows:
        return 0
    statement = insert(AppointmentSlot).values(rows).on_conflict_do_nothing(constraint="uq_slot_doctor_start")
    return len(db.execute(statement.returning(AppointmentSlot.id)).all())
