from sqlalchemy.orm import Session

from app.core.errors import ValidationFailed
from app.models import SystemSetting

DEFAULTS: dict[str, dict] = {
    "hospital_name": {"en": "Medora General Hospital", "th": "โรงพยาบาลเมดอร่า เจเนอรัล"},
    "cancellation_cutoff_hours": {"value": 2},
    "booking_horizon_days": {"value": 60},
    "max_active_appointments": {"value": 5},
    "chatbot_enabled": {"value": True},
}


def get_all(db: Session) -> dict[str, dict]:
    stored = {s.key: s.value for s in db.query(SystemSetting).all()}
    return {**DEFAULTS, **stored}


def get_value(db: Session, key: str):
    return get_all(db)[key].get("value")


def update(db: Session, values: dict[str, dict]) -> dict[str, dict]:
    for key, value in values.items():
        if key not in DEFAULTS:
            raise ValidationFailed(f"Unknown setting: {key}", message_th=f"ไม่รู้จักการตั้งค่า: {key}")
        if key in ("cancellation_cutoff_hours", "booking_horizon_days", "max_active_appointments"):
            number = value.get("value")
            if not isinstance(number, int) or isinstance(number, bool) or number < 0 or number > 365:
                raise ValidationFailed(f"{key} must be a whole number from 0 to 365.",
                                       message_th=f"{key} ต้องเป็นจำนวนเต็ม 0 ถึง 365")
        if key == "chatbot_enabled" and not isinstance(value.get("value"), bool):
            raise ValidationFailed("chatbot_enabled must be true or false.",
                                   message_th="chatbot_enabled ต้องเป็นจริงหรือเท็จ")
        if key == "hospital_name" and not (value.get("en") and value.get("th")):
            raise ValidationFailed("Hospital name is required in both languages.",
                                   message_th="ต้องระบุชื่อโรงพยาบาลทั้งสองภาษา")
        row = db.get(SystemSetting, key)
        if row:
            row.value = value
        else:
            db.add(SystemSetting(key=key, value=value))
    db.flush()
    return get_all(db)
