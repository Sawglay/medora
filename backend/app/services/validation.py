"""Input validation shared by the REST API, the forms and the AI tools.

The AI never gets a separate, weaker path: every value it proposes passes through here.
"""
import re
from datetime import date, datetime

from email_validator import EmailNotValidError, validate_email as _validate_email

from app.core.errors import ValidationFailed

GENDERS = {"male", "female", "other", "prefer_not_to_say"}
LANGUAGES = {"en", "th"}


def field_error(field: str, en: str, th: str) -> ValidationFailed:
    return ValidationFailed(en, message_th=th, details={"field": field})


def normalize_phone(raw: str) -> str:
    cleaned = re.sub(r"[\s\-().]", "", raw or "")
    if re.fullmatch(r"0\d{8,9}", cleaned):
        return cleaned
    if re.fullmatch(r"\+66\d{8,9}", cleaned):
        return "0" + cleaned[3:]
    if re.fullmatch(r"\+[1-9]\d{7,14}", cleaned):
        return cleaned
    raise field_error("phone", "Please enter a valid phone number, for example 081-234-5678.",
                      "กรุณากรอกเบอร์โทรศัพท์ที่ถูกต้อง เช่น 081-234-5678")


def normalize_email(raw: str) -> str:
    try:
        return _validate_email((raw or "").strip(), check_deliverability=False).normalized.lower()
    except EmailNotValidError as exc:
        raise field_error("email", "Please enter a valid email address, for example name@example.com.",
                          "กรุณากรอกอีเมลที่ถูกต้อง เช่น name@example.com") from exc


def parse_date_of_birth(raw: str | date) -> date:
    bad = field_error("date_of_birth", "Please enter a valid date of birth, for example 1990-05-14.",
                      "กรุณากรอกวันเกิดที่ถูกต้อง เช่น 14/05/2533")
    if isinstance(raw, date):
        value = raw
    else:
        text = (raw or "").strip()
        value = None
        for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y"):
            try:
                value = datetime.strptime(text, fmt).date()
                break
            except ValueError:
                continue
        if value is None:
            raise bad
        if value.year >= 2400:  # Thai Buddhist Era year
            try:
                value = value.replace(year=value.year - 543)
            except ValueError as exc:
                raise bad from exc
    today = date.today()
    if value >= today:
        raise field_error("date_of_birth", "Date of birth must be in the past.", "วันเกิดต้องเป็นวันในอดีต")
    if today.year - value.year > 130:
        raise bad
    return value


def validate_full_name(raw: str) -> str:
    name = re.sub(r"\s+", " ", (raw or "").strip())
    if len(name) < 2 or len(name) > 160 or re.search(r"\d", name):
        raise field_error("full_name", "Please enter your full name.", "กรุณากรอกชื่อ-นามสกุล")
    return name


def validate_gender(raw: str | None) -> str | None:
    if raw in (None, ""):
        return None
    value = raw.strip().lower().replace(" ", "_")
    value = {"m": "male", "f": "female", "ชาย": "male", "หญิง": "female", "อื่นๆ": "other",
             "ไม่ระบุ": "prefer_not_to_say"}.get(value, value)
    if value not in GENDERS:
        raise field_error("gender", "Gender must be male, female, other or prefer not to say.",
                          "เพศต้องเป็น ชาย หญิง อื่นๆ หรือไม่ระบุ")
    return value


def validate_language(raw: str | None) -> str:
    value = (raw or "en").strip().lower()
    value = {"english": "en", "thai": "th", "ไทย": "th", "ภาษาไทย": "th", "อังกฤษ": "en",
             "ภาษาอังกฤษ": "en"}.get(value, value)
    if value not in LANGUAGES:
        raise field_error("preferred_language", "Preferred language must be English or Thai.",
                          "ภาษาที่ต้องการต้องเป็นภาษาไทยหรือภาษาอังกฤษ")
    return value


def validate_password(raw: str) -> str:
    if len(raw or "") < 8 or not re.search(r"[A-Za-z]", raw) or not re.search(r"\d", raw):
        raise field_error("password", "Password must be at least 8 characters and include a letter and a number.",
                          "รหัสผ่านต้องมีอย่างน้อย 8 ตัวอักษร และมีทั้งตัวอักษรและตัวเลข")
    return raw
