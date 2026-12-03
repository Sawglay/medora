from datetime import date

from pydantic import BaseModel, Field


class SignUp(BaseModel):
    email: str
    password: str
    consent: bool
    consent_version: str = "1.0"


class Login(BaseModel):
    email: str
    password: str
    portal: str = "patient"


class RegistrationIn(BaseModel):
    full_name: str
    date_of_birth: str
    gender: str | None = None
    phone: str
    email: str
    preferred_language: str = "en"
    reason_for_visit: str
    preferred_department_id: int | None = None


class PatientUpdate(BaseModel):
    full_name: str | None = None
    date_of_birth: str | None = None
    gender: str | None = None
    phone: str | None = None
    email: str | None = None
    preferred_language: str | None = None


class DepartmentIn(BaseModel):
    code: str = Field(min_length=2, max_length=10)
    name_en: str = Field(min_length=2, max_length=120)
    name_th: str = Field(min_length=2, max_length=120)
    description_en: str | None = None
    description_th: str | None = None
    location_en: str | None = None
    location_th: str | None = None
    phone: str | None = None
    is_active: bool = True


class DoctorIn(BaseModel):
    full_name: str = Field(min_length=2, max_length=160)
    full_name_th: str = Field(min_length=2, max_length=160)
    department_id: int
    specialization_ids: list[int] = []
    bio_en: str | None = None
    bio_th: str | None = None
    is_active: bool = True


class SpecializationIn(BaseModel):
    name_en: str = Field(min_length=2, max_length=120)
    name_th: str = Field(min_length=2, max_length=120)
    keywords: list[str] = []


class ServiceIn(BaseModel):
    department_id: int
    name_en: str = Field(min_length=2, max_length=160)
    name_th: str = Field(min_length=2, max_length=160)
    description_en: str | None = None
    description_th: str | None = None
    is_active: bool = True


class AvailabilityIn(BaseModel):
    weekday: int = Field(ge=0, le=6)
    start_time: str = Field(pattern=r"^\d{2}:\d{2}$")
    end_time: str = Field(pattern=r"^\d{2}:\d{2}$")
    slot_minutes: int = Field(default=30, ge=5, le=240)


class SlotIn(BaseModel):
    doctor_id: int
    date: date
    start_time: str = Field(pattern=r"^\d{2}:\d{2}$")
    duration_minutes: int = Field(default=30, ge=5, le=240)


class SlotUpdate(BaseModel):
    is_active: bool


class GenerateSlots(BaseModel):
    doctor_id: int | None = None
    date_from: date
    date_to: date


class AppointmentIn(BaseModel):
    slot_id: int
    reason: str | None = Field(default=None, max_length=500)
    patient_id: int | None = None  # staff booking on a patient's behalf


class CancelIn(BaseModel):
    reason: str | None = Field(default=None, max_length=300)


class RescheduleIn(BaseModel):
    new_slot_id: int


class StatusIn(BaseModel):
    status: str


class StaffIn(BaseModel):
    email: str
    password: str
    full_name: str = Field(min_length=2, max_length=160)
    position: str = Field(min_length=2, max_length=120)
    phone: str | None = None
    department_id: int | None = None
    role: str = "staff"


class StaffUpdate(BaseModel):
    full_name: str | None = None
    position: str | None = None
    phone: str | None = None
    department_id: int | None = None
    role: str | None = None
    is_active: bool | None = None
    password: str | None = None


class SettingsIn(BaseModel):
    values: dict[str, dict]


class ChatMessageIn(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    language: str | None = None


class ChatSessionIn(BaseModel):
    language: str = "en"


class SelectSlotIn(BaseModel):
    slot_id: int
    reschedule_appointment_id: int | None = None


class ActionDecisionIn(BaseModel):
    token: str
    decision: str  # "confirm" or "reject"
