"""Populate the database with fictional data. Safe to re-run: use --reset to wipe and reload.

Usage: python -m scripts.seed [--reset]
"""
import json
import random
import sys
from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path

from sqlalchemy import select, text

from app.core.config import get_settings
from app.core.security import hash_password
from app.database.session import SessionLocal
from app.knowledge_graph import client as graph_client, service as graph
from app.models import (
    Appointment, AppointmentSlot, Department, Doctor, DoctorAvailability, HospitalFAQ, Patient, Registration, Role, Service,
    Specialization, Staff, SystemSetting, User,
)
from app.services import booking, patients as patient_service
from app.services.settings_service import DEFAULTS
from app.services.slot_generation import generate_slots

DATA = Path(__file__).resolve().parents[2] / "data" / "synthetic"
DEMO_PASSWORD = "Medora123!"
DEMO_NOTE = f"""
Demo accounts (fictional, password {DEMO_PASSWORD}):
  admin    admin@medora.example.com
  staff    staff@medora.example.com
  patient  patient001@example.com  to patient005@example.com
"""


def load(name: str):
    return json.loads((DATA / name).read_text(encoding="utf-8"))


def reset(db) -> None:
    tables = ["audit_logs", "conversations", "appointments", "appointment_slots", "doctor_availability", "doctor_specializations",
              "registrations", "patients", "staff", "doctors", "services", "specializations", "departments", "hospital_faqs",
              "system_settings", "users", "roles"]
    db.execute(text(f"TRUNCATE {', '.join(tables)} RESTART IDENTITY CASCADE"))
    db.execute(text("ALTER SEQUENCE patient_code_seq RESTART WITH 1"))
    db.execute(text("ALTER SEQUENCE appointment_code_seq RESTART WITH 1"))
    db.commit()


def seed(db) -> dict:
    tz = get_settings().tz
    rng = random.Random(20)
    roles = {name: Role(name=name, description=desc) for name, desc in
             (("patient", "Patient portal access"), ("staff", "Hospital staff"), ("admin", "System administrator"))}
    db.add_all(roles.values())
    db.flush()
    password = hash_password(DEMO_PASSWORD)
    for key, value in DEFAULTS.items():
        db.add(SystemSetting(key=key, value=value))

    data = load("hospital.json")
    departments = {d["code"]: Department(**d) for d in data["departments"]}
    db.add_all(departments.values())
    specializations = {s["name_en"]: Specialization(**s) for s in data["specializations"]}
    db.add_all(specializations.values())
    db.flush()
    for s in data["services"]:
        db.add(Service(department_id=departments[s["department"]].id, name_en=s["name_en"], name_th=s["name_th"]))
    doctors = []
    for i, d in enumerate(data["doctors"], 1):
        doctor = Doctor(doctor_code=f"DOC-{i:04d}", full_name=d["full_name"], full_name_th=d["full_name_th"],
                        department_id=departments[d["department"]].id, bio_en=d["bio_en"], bio_th=d["bio_th"],
                        specializations=[specializations[n] for n in d["specializations"]])
        doctor.availability = [DoctorAvailability(weekday=w, start_time=time.fromisoformat(a), end_time=time.fromisoformat(b))
                               for w, a, b in d["schedule"]]
        db.add(doctor)
        doctors.append(doctor)
    db.flush()

    for faq in load("faqs.json"):
        db.add(HospitalFAQ(**faq))

    admin = User(email="admin@medora.example.com", password_hash=password, role_id=roles["admin"].id)
    staff = User(email="staff@medora.example.com", password_hash=password, role_id=roles["staff"].id)
    db.add_all([admin, staff])
    db.flush()
    db.add_all([Staff(user_id=admin.id, full_name="Araya Admin", position="System Administrator"),
                Staff(user_id=staff.id, full_name="Suda Reception", position="Registration Officer", phone="0815550900")])

    department_list = list(departments.values())
    patients: list[Patient] = []
    for i, p in enumerate(load("patients.json")):
        user = None
        if i < 5:  # the first five patients can log in
            user = User(email=p["email"], password_hash=password, role_id=roles["patient"].id,
                        consent_at=datetime.now(UTC), consent_version="1.0")
            db.add(user)
            db.flush()
        patient = Patient(patient_code=patient_service.next_patient_code(db), user_id=user.id if user else None,
                          full_name=p["full_name"], date_of_birth=date.fromisoformat(p["date_of_birth"]), gender=p["gender"],
                          phone=p["phone"], email=p["email"], preferred_language=p["preferred_language"],
                          created_at=datetime.now(UTC) - timedelta(days=rng.randint(1, 120)))
        db.add(patient)
        db.flush()
        db.add(Registration(patient_id=patient.id, channel="web_form", reason_for_visit=p["reason_for_visit"],
                            preferred_department_id=department_list[p["department_index"]].id, created_at=patient.created_at))
        patients.append(patient)

    today = datetime.now(tz).date()
    generate_slots(db, today - timedelta(days=28), today + timedelta(days=42))
    db.flush()

    now = datetime.now(UTC)
    slots = db.scalars(select(AppointmentSlot)).unique().all()
    past = [s for s in slots if s.start_at < now]
    future = [s for s in slots if s.start_at > now + timedelta(hours=4)]
    chosen = rng.sample(past, 30) + rng.sample(future, 20)
    for i, slot in enumerate(chosen):
        if slot.start_at < now:
            status = rng.choices(["completed", "no_show", "cancelled"], [8, 1, 1])[0]
        else:
            status = rng.choices(["confirmed", "pending", "cancelled"], [7, 2, 1])[0]
        # Patients from index 5 onward, so demo logins start with a clean slate apart from two past visits.
        patient = patients[i % 2] if i in (0, 1) else patients[5 + (i % 95)]
        db.add(Appointment(
            appointment_code=booking.next_code(db), patient_id=patient.id, doctor_id=slot.doctor_id,
            department_id=slot.doctor.department_id, slot_id=slot.id, status=status, reason="Sample appointment", channel="seed",
            cancelled_at=now if status == "cancelled" else None, created_at=slot.start_at - timedelta(days=rng.randint(1, 14))))
    db.commit()
    return {"patients": len(patients), "doctors": len(doctors), "departments": len(departments),
            "specializations": len(specializations), "slots": len(slots), "appointments": len(chosen)}


def main() -> None:
    with SessionLocal() as db:
        has_data = db.scalar(select(Role.id).limit(1)) is not None
        if has_data and "--reset" not in sys.argv:
            print("Database already seeded. Use --reset to wipe and reload.")
        else:
            reset(db)
            print("Seeded:", seed(db))
            print(DEMO_NOTE)
        try:
            executor = graph_client.get_executor()
            if executor is None:
                print("Knowledge graph disabled, skipping.")
            else:
                print("Knowledge graph synced:", graph.sync(db, executor))
        except Exception as exc:  # noqa: BLE001
            print(f"Knowledge graph not reachable ({exc.__class__.__name__}). The app will use its PostgreSQL fallback.")


if __name__ == "__main__":
    main()
