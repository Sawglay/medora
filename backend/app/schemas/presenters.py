"""Shared JSON shapes for the REST API and the AI tools.

Chat cards are built from these, so what a patient sees comes from the database rather than model text.
"""
from app.core.config import get_settings
from app.models import (
    Appointment, AppointmentSlot, AuditLog, Department, Doctor, Patient, Service, Specialization, Staff, User,
)


def local(dt):
    return dt.astimezone(get_settings().tz)


def department(d: Department) -> dict:
    return {"id": d.id, "code": d.code, "name_en": d.name_en, "name_th": d.name_th,
            "description_en": d.description_en, "description_th": d.description_th,
            "location_en": d.location_en, "location_th": d.location_th,
            "phone": d.phone, "is_active": d.is_active}


def specialization(s: Specialization) -> dict:
    return {"id": s.id, "name_en": s.name_en, "name_th": s.name_th}


def service(s: Service) -> dict:
    return {"id": s.id, "department_id": s.department_id, "name_en": s.name_en, "name_th": s.name_th,
            "description_en": s.description_en, "description_th": s.description_th, "is_active": s.is_active}


def doctor(d: Doctor, *, with_schedule: bool = False) -> dict:
    data = {"id": d.id, "doctor_code": d.doctor_code, "full_name": d.full_name, "full_name_th": d.full_name_th,
            "department": {"id": d.department.id, "name_en": d.department.name_en, "name_th": d.department.name_th},
            "specializations": [specialization(s) for s in d.specializations],
            "bio_en": d.bio_en, "bio_th": d.bio_th, "is_active": d.is_active}
    if with_schedule:
        data["availability"] = [{"id": a.id, "weekday": a.weekday, "start_time": a.start_time.strftime("%H:%M"),
                                 "end_time": a.end_time.strftime("%H:%M"), "slot_minutes": a.slot_minutes,
                                 "is_active": a.is_active} for a in sorted(d.availability, key=lambda x: (x.weekday, x.start_time))]
    return data


def slot(s: AppointmentSlot, *, booked: bool | None = None) -> dict:
    start = local(s.start_at)
    data = {"id": s.id, "doctor_id": s.doctor_id, "doctor_name": s.doctor.full_name, "doctor_name_th": s.doctor.full_name_th,
            "department_id": s.doctor.department_id, "department_en": s.doctor.department.name_en,
            "department_th": s.doctor.department.name_th, "start_at": start.isoformat(),
            "end_at": local(s.end_at).isoformat(), "date": start.strftime("%Y-%m-%d"), "time": start.strftime("%H:%M"),
            "is_active": s.is_active}
    if booked is not None:
        data["booked"] = booked
    return data


def patient(p: Patient, *, detail: bool = False) -> dict:
    data = {"id": p.id, "patient_code": p.patient_code, "full_name": p.full_name, "phone": p.phone, "email": p.email,
            "created_at": p.created_at.isoformat()}
    if detail:
        latest = max(p.registrations, key=lambda r: r.created_at) if p.registrations else None
        data |= {"date_of_birth": p.date_of_birth.isoformat(), "gender": p.gender,
                 "preferred_language": p.preferred_language, "has_account": p.user_id is not None,
                 "reason_for_visit": latest.reason_for_visit if latest else None,
                 "registration_channel": latest.channel if latest else None,
                 "preferred_department": department(latest.preferred_department) if latest and latest.preferred_department else None}
    return data


def appointment(a: Appointment) -> dict:
    start = local(a.slot.start_at)
    return {"id": a.id, "appointment_code": a.appointment_code, "status": a.status,
            "patient_id": a.patient_id, "patient_code": a.patient.patient_code, "patient_name": a.patient.full_name,
            "doctor_id": a.doctor_id, "doctor_name": a.doctor.full_name, "doctor_name_th": a.doctor.full_name_th,
            "department_id": a.department_id, "department_en": a.department.name_en, "department_th": a.department.name_th,
            "slot_id": a.slot_id, "start_at": start.isoformat(), "end_at": local(a.slot.end_at).isoformat(),
            "date": start.strftime("%Y-%m-%d"), "time": start.strftime("%H:%M"), "reason": a.reason,
            "channel": a.channel, "cancelled_at": a.cancelled_at.isoformat() if a.cancelled_at else None,
            "cancellation_reason": a.cancellation_reason, "created_at": a.created_at.isoformat()}


def user(u: User) -> dict:
    p = u.patient
    return {"id": u.id, "email": u.email, "role": u.role_name, "is_active": u.is_active,
            "patient": patient(p, detail=True) if p else None,
            "staff": staff(u.staff) if u.staff else None}


def staff(s: Staff) -> dict:
    return {"id": s.id, "user_id": s.user_id, "full_name": s.full_name, "position": s.position, "phone": s.phone,
            "department_id": s.department_id, "email": s.user.email, "role": s.user.role_name,
            "is_active": s.user.is_active}


def audit(a: AuditLog) -> dict:
    return {"id": a.id, "actor_user_id": a.actor_user_id, "actor_email": a.actor.email if a.actor else None,
            "actor_role": a.actor_role, "action": a.action, "entity_type": a.entity_type, "entity_id": a.entity_id,
            "details": a.details, "ip_address": a.ip_address, "created_at": a.created_at.isoformat()}
