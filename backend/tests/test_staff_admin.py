"""Scenario G and the staff and administrator features."""
from datetime import UTC, date, datetime, timedelta

from sqlalchemy import select

from app.database.session import SessionLocal
from app.models import Appointment
from tests.conftest import PASSWORD, REGISTRATION, free_slots, login


def test_scenario_g_staff_view_and_manage(client, staff, patient):
    patients = staff.get("/patients", params={"q": patient.user["patient"]["patient_code"]}).json()
    assert patients["total"] == 1
    pid = patients["items"][0]["id"]
    assert staff.get(f"/patients/{pid}").json()["date_of_birth"] == "1990-05-14"
    assert staff.put(f"/patients/{pid}", {"phone": "0815550177"}).json()["phone"] == "0815550177"
    slot = free_slots(client)[0]
    appointment = patient.post("/appointments", {"slot_id": slot["id"]}).json()
    listed = staff.get("/appointments", params={"q": appointment["appointment_code"]}).json()
    assert listed["total"] == 1
    r = staff.patch(f"/appointments/{appointment['id']}/status", {"status": "pending"})
    assert r.status_code == 200 and r.json()["status"] == "pending"


def test_patient_booking_appears_immediately_in_staff_view(client, staff, patient):
    before = staff.get("/stats/overview").json()
    slot = free_slots(client)[0]
    appointment = patient.post("/appointments", {"slot_id": slot["id"]}).json()
    after = staff.get("/stats/overview").json()
    assert after["total_appointments"] == before["total_appointments"] + 1
    assert after["upcoming"] == before["upcoming"] + 1
    rows = staff.get("/appointments", params={"date_from": slot["date"], "date_to": slot["date"], "page_size": 500}).json()["items"]
    assert appointment["id"] in [a["id"] for a in rows]


def test_invalid_status_transitions(client, staff, patient):
    slot = free_slots(client)[0]
    appointment = patient.post("/appointments", {"slot_id": slot["id"]}).json()
    r = staff.patch(f"/appointments/{appointment['id']}/status", {"status": "completed"})
    assert r.status_code == 409 and r.json()["error"]["code"] == "invalid_transition"
    assert staff.patch(f"/appointments/{appointment['id']}/status", {"status": "made-up"}).status_code == 422
    staff.patch(f"/appointments/{appointment['id']}/status", {"status": "cancelled"})
    assert staff.patch(f"/appointments/{appointment['id']}/status", {"status": "confirmed"}).status_code == 409


def test_staff_manual_registration_and_booking(client, staff):
    created = staff.post("/patients", {**REGISTRATION, "full_name": "Walk In Patient"})
    assert created.status_code == 201 and created.json()["registration_channel"] == "staff"
    slot = free_slots(client)[0]
    r = staff.post("/appointments", {"slot_id": slot["id"], "patient_id": created.json()["id"]})
    assert r.status_code == 201 and r.json()["channel"] == "staff"
    assert staff.post("/appointments", {"slot_id": free_slots(client)[0]["id"]}).status_code == 422


def test_appointment_filters(staff):
    first = staff.get("/appointments", params={"page_size": 1}).json()["items"][0]
    for params in ({"doctor_id": first["doctor_id"]}, {"department_id": first["department_id"]}, {"status": first["status"]}):
        items = staff.get("/appointments", params={**params, "page_size": 100}).json()["items"]
        key, value = next(iter(params.items()))
        assert items and all(i[key] == value for i in items)


def test_overview_numbers_match_the_database(staff):
    stats = staff.get("/stats/overview").json()
    with SessionLocal() as db:
        rows = db.scalars(select(Appointment)).all()
        assert stats["total_appointments"] == len(rows)
        assert stats["cancelled"] == sum(1 for a in rows if a.status == "cancelled")
        assert stats["completed"] == sum(1 for a in rows if a.status == "completed")
    assert stats["total_patients"] >= 100 and len(stats["trend"]) == 21


def test_admin_department_doctor_service_lifecycle(admin, client):
    dept = admin.post("/departments", {"code": "ENT", "name_en": "Ear Nose Throat", "name_th": "แผนกหู คอ จมูก"})
    assert dept.status_code == 201
    assert admin.post("/departments", {"code": "ENT", "name_en": "Other", "name_th": "อื่น"}).status_code == 409
    did = dept.json()["id"]
    assert admin.put(f"/departments/{did}", {"code": "ENT", "name_en": "ENT Clinic", "name_th": "คลินิกหู คอ จมูก"}).json()["name_en"] == "ENT Clinic"
    assert admin.post("/services", {"department_id": did, "name_en": "Hearing test", "name_th": "ตรวจการได้ยิน"}).status_code == 201
    spec = client.get("/api/v1/specializations").json()[0]
    doctor = admin.post("/doctors", {"full_name": "Dr. Test Example", "full_name_th": "นพ. ทดสอบ", "department_id": did, "specialization_ids": [spec["id"]]})
    assert doctor.status_code == 201
    doc_id = doctor.json()["id"]
    block = admin.post(f"/doctors/{doc_id}/availability", {"weekday": 0, "start_time": "09:00", "end_time": "11:00"})
    assert block.status_code == 201
    first = date.today() + timedelta(days=1)
    made = admin.post("/slots/generate", {"doctor_id": doc_id, "date_from": str(first), "date_to": str(first + timedelta(days=13))})
    assert made.json()["created"] == 8
    assert admin.post("/slots/generate", {"doctor_id": doc_id, "date_from": str(first), "date_to": str(first + timedelta(days=13))}).json()["created"] == 0
    assert len(client.get("/api/v1/slots", params={"doctor_id": doc_id, "limit": 100}).json()) == 8
    assert admin.delete(f"/doctors/{doc_id}/availability/{block.json()['id']}").status_code == 200
    assert admin.delete(f"/doctors/{doc_id}").status_code == 200
    assert doc_id not in [d["id"] for d in client.get("/api/v1/doctors").json()]
    assert client.get("/api/v1/slots", params={"doctor_id": doc_id}).json() == []


def test_bad_availability_block(admin):
    r = admin.post("/doctors/1/availability", {"weekday": 0, "start_time": "12:00", "end_time": "09:00"})
    assert r.status_code == 422


def test_manual_slot_and_duplicate(admin):
    day = str(date.today() + timedelta(days=50))
    body = {"doctor_id": 1, "date": day, "start_time": "18:00"}
    assert admin.post("/slots", body).status_code == 201
    assert admin.post("/slots", body).status_code == 409
    rows = admin.get("/slots/manage", params={"doctor_id": 1, "date_from": day, "date_to": day}).json()
    assert any(r["time"] == "18:00" and r["booked"] is False for r in rows)


def test_admin_staff_management_and_self_lockout_guard(client, admin):
    r = admin.post("/admin/staff", {"email": "new.officer@example.com", "password": PASSWORD, "full_name": "New Officer", "position": "Coordinator", "role": "staff"})
    assert r.status_code == 201
    assert login(client, "new.officer@example.com", portal="staff").user["role"] == "staff"
    assert admin.post("/admin/staff", {"email": "bad@example.com", "password": PASSWORD, "full_name": "Bad Role", "position": "X X", "role": "patient"}).status_code == 422
    me = next(s for s in admin.get("/admin/staff").json() if s["email"] == "admin@medora.example.com")
    assert admin.put(f"/admin/staff/{me['id']}", {"is_active": False}).status_code == 422


def test_settings_are_validated(admin):
    assert admin.put("/admin/settings", {"values": {"cancellation_cutoff_hours": {"value": -1}}}).status_code == 422
    assert admin.put("/admin/settings", {"values": {"nonsense": {"value": 1}}}).status_code == 422
    r = admin.put("/admin/settings", {"values": {"hospital_name": {"en": "Medora General Hospital", "th": "โรงพยาบาลเมดอร่า เจเนอรัล"}}})
    assert r.status_code == 200


def test_changes_are_audit_logged(client, admin, staff, patient):
    slot = free_slots(client)[0]
    appointment = patient.post("/appointments", {"slot_id": slot["id"]}).json()
    staff.patch(f"/appointments/{appointment['id']}/status", {"status": "pending"})
    items = admin.get("/admin/audit-logs", params={"q": appointment["appointment_code"]}).json()["items"]
    assert {i["action"] for i in items} >= {"appointment.created", "appointment.status_changed"}
    assert all(i["actor_role"] for i in items)


def test_database_down_gives_a_clean_503(client, patient):
    from unittest import mock
    from sqlalchemy.exc import OperationalError
    from sqlalchemy.orm import Session
    from fastapi.testclient import TestClient
    from app.main import app
    with TestClient(app, raise_server_exceptions=False) as c, mock.patch.object(Session, "execute", side_effect=OperationalError("x", {}, Exception("down"))):
        r = c.get("/api/v1/health")
    assert r.status_code == 503 and r.json()["error"]["code"] == "database_unavailable"


def test_validation_errors_use_the_standard_shape(patient):
    r = patient.post("/appointments", {"slot_id": "abc"})
    assert r.status_code == 422 and r.json()["error"]["code"] == "validation_failed"


def test_time_is_stored_with_zone(client):
    slot = client.get("/api/v1/slots").json()[0]
    assert slot["start_at"].endswith("+07:00") and datetime.fromisoformat(slot["start_at"]) > datetime.now(UTC)
