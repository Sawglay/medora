"""Scenarios D, E, F, I, and the transaction guarantees. All against real PostgreSQL."""
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError

from app.database.session import SessionLocal
from app.main import app
from app.models import Appointment, AppointmentSlot, Patient
from fastapi.testclient import TestClient
from tests.conftest import free_slots, new_patient


def test_scenario_d_successful_booking(client, patient):
    slot = free_slots(client)[0]
    r = patient.post("/appointments", {"slot_id": slot["id"], "reason": "Follow-up"})
    assert r.status_code == 201
    body = r.json()
    assert body["appointment_code"].startswith("APT-") and body["status"] == "confirmed"
    with SessionLocal() as db:
        saved = db.scalar(select(Appointment).where(Appointment.appointment_code == body["appointment_code"]))
        assert saved.slot_id == slot["id"]


def test_booked_slot_leaves_availability(client, patient):
    slot = free_slots(client)[0]
    patient.post("/appointments", {"slot_id": slot["id"]})
    ids = [s["id"] for s in client.get("/api/v1/slots", params={"doctor_id": slot["doctor_id"], "limit": 500}).json()]
    assert slot["id"] not in ids


def test_scenario_e_unavailable_slot_offers_alternatives(client, patient):
    slot = free_slots(client)[0]
    other = new_patient(client)
    assert other.post("/appointments", {"slot_id": slot["id"]}).status_code == 201
    r = patient.post("/appointments", {"slot_id": slot["id"]})
    error = r.json()["error"]
    assert r.status_code == 409 and error["code"] == "slot_unavailable"
    alternatives = error["details"]["alternatives"]
    assert alternatives and slot["id"] not in [a["id"] for a in alternatives]


def test_unknown_slot(patient):
    r = patient.post("/appointments", {"slot_id": 99999999})
    assert r.status_code == 404 and r.json()["error"]["code"] == "slot_not_found"


def test_past_slot_cannot_be_booked(patient):
    with SessionLocal() as db:
        slot = db.scalars(select(AppointmentSlot).where(AppointmentSlot.start_at < datetime.now(UTC)).limit(1)).first()
    assert patient.post("/appointments", {"slot_id": slot.id}).status_code == 409


def test_blocked_slot_cannot_be_booked(client, admin, patient):
    slot = free_slots(client)[0]
    assert admin.put(f"/slots/{slot['id']}", {"is_active": False}).status_code == 200
    assert patient.post("/appointments", {"slot_id": slot["id"]}).status_code == 409


def test_unregistered_account_cannot_book(client):
    from tests.conftest import new_account
    slot = free_slots(client)[0]
    r = new_account(client).post("/appointments", {"slot_id": slot["id"]})
    assert r.status_code == 404 and r.json()["error"]["code"] == "registration_required"


def test_patient_cannot_book_for_someone_else(client, patient):
    other = new_patient(client)
    slot = free_slots(client)[0]
    r = patient.post("/appointments", {"slot_id": slot["id"], "patient_id": other.user["patient"]["id"]})
    assert r.status_code == 403


def test_patient_cannot_hold_two_appointments_at_the_same_time(client, patient):
    rows = client.get("/api/v1/slots", params={"limit": 500}).json()
    by_time = {}
    for s in rows:
        by_time.setdefault(s["start_at"], []).append(s)
    pair = next(v for k, v in by_time.items() if len(v) >= 2 and datetime.fromisoformat(k) > datetime.now(UTC) + timedelta(days=3))
    assert patient.post("/appointments", {"slot_id": pair[0]["id"]}).status_code == 201
    r = patient.post("/appointments", {"slot_id": pair[1]["id"]})
    assert r.status_code == 409 and r.json()["error"]["code"] == "patient_time_clash"


def test_active_appointment_limit(client, admin, patient):
    admin.put("/admin/settings", {"values": {"max_active_appointments": {"value": 1}}})
    try:
        a, b = free_slots(client, 2)
        assert patient.post("/appointments", {"slot_id": a["id"]}).status_code == 201
        r = patient.post("/appointments", {"slot_id": b["id"]})
        assert r.status_code == 409 and r.json()["error"]["code"] == "too_many_appointments"
    finally:
        admin.put("/admin/settings", {"values": {"max_active_appointments": {"value": 5}}})


def test_scenario_f_concurrent_booking_gives_exactly_one_winner(client):
    """Twenty patients press Book on one slot at the same moment."""
    slot = free_slots(client)[0]
    patients = [new_patient(client) for _ in range(20)]

    def attempt(api):
        with TestClient(app) as c:
            return c.post("/api/v1/appointments", json={"slot_id": slot["id"]}, headers=api.headers).status_code

    with ThreadPoolExecutor(20) as pool:
        codes = list(pool.map(attempt, patients))
    assert sorted(codes) == [201] + [409] * 19
    with SessionLocal() as db:
        count = db.scalar(select(text("count(*)")).select_from(Appointment).where(Appointment.slot_id == slot["id"], Appointment.status != "cancelled"))
    assert count == 1


def test_database_constraint_stops_double_booking_even_without_app_logic(client):
    """Bypass the service layer entirely and insert directly: PostgreSQL must refuse."""
    a, b = new_patient(client), new_patient(client)
    slot = free_slots(client)[0]
    assert a.post("/appointments", {"slot_id": slot["id"]}).status_code == 201
    with SessionLocal() as db:
        first = db.scalar(select(Appointment).where(Appointment.slot_id == slot["id"]))
        db.add(Appointment(appointment_code="APT-DIRECT-1", patient_id=b.user["patient"]["id"], doctor_id=first.doctor_id,
                           department_id=first.department_id, slot_id=slot["id"], status="confirmed"))
        with pytest.raises(IntegrityError):
            db.commit()


def test_idempotency_key_prevents_duplicates_from_repeated_requests(client, patient):
    slot = free_slots(client)[0]
    headers = {"Idempotency-Key": "retry-123"}
    first = patient.post("/appointments", {"slot_id": slot["id"]}, headers=headers)
    second = patient.post("/appointments", {"slot_id": slot["id"]}, headers=headers)
    assert first.status_code == second.status_code == 201
    assert first.json()["id"] == second.json()["id"]


def test_concurrent_retries_with_one_key_make_one_booking(client, patient):
    slot = free_slots(client)[0]

    def attempt(_):
        with TestClient(app) as c:
            return c.post("/api/v1/appointments", json={"slot_id": slot["id"]},
                          headers={**patient.headers, "Idempotency-Key": "burst-1"}).json().get("id")

    with ThreadPoolExecutor(8) as pool:
        ids = set(pool.map(attempt, range(8)))
    assert len(ids) == 1 and None not in ids


def test_scenario_i_cancellation_frees_the_slot(client, patient):
    slot = free_slots(client)[0]
    appointment = patient.post("/appointments", {"slot_id": slot["id"]}).json()
    r = patient.post(f"/appointments/{appointment['id']}/cancel", {"reason": "Plans changed"})
    assert r.status_code == 200 and r.json()["status"] == "cancelled"
    other = new_patient(client)
    assert other.post("/appointments", {"slot_id": slot["id"]}).status_code == 201


def test_repeat_cancel_is_harmless(client, patient):
    slot = free_slots(client)[0]
    appointment = patient.post("/appointments", {"slot_id": slot["id"]}).json()
    patient.post(f"/appointments/{appointment['id']}/cancel", {})
    assert patient.post(f"/appointments/{appointment['id']}/cancel", {}).status_code == 200


def _soon_appointment(patient_id: int, minutes: int) -> int:
    """Make an appointment starting soon, directly, because the demo schedule cannot provide one on demand."""
    with SessionLocal() as db:
        template = db.scalars(select(AppointmentSlot).limit(1)).first()
        start = datetime.now(UTC) + timedelta(minutes=minutes)
        slot = AppointmentSlot(doctor_id=template.doctor_id, start_at=start.replace(microsecond=patient_id % 999999),
                               end_at=start + timedelta(minutes=30))
        db.add(slot)
        db.flush()
        appointment = Appointment(appointment_code=f"APT-SOON-{slot.id}", patient_id=patient_id, doctor_id=slot.doctor_id,
                                  department_id=template.doctor.department_id, slot_id=slot.id, status="confirmed")
        db.add(appointment)
        db.commit()
        return appointment.id


def test_cancellation_inside_cutoff_is_refused_for_patients_but_not_staff(patient, staff):
    appointment_id = _soon_appointment(patient.user["patient"]["id"], 30)
    r = patient.post(f"/appointments/{appointment_id}/cancel", {})
    assert r.status_code == 409 and r.json()["error"]["code"] == "inside_cutoff"
    assert staff.post(f"/appointments/{appointment_id}/cancel", {}).status_code == 200


def test_completed_appointment_cannot_be_cancelled(client, patient, staff):
    appointment_id = _soon_appointment(patient.user["patient"]["id"], -60)
    assert staff.patch(f"/appointments/{appointment_id}/status", {"status": "completed"}).status_code == 200
    assert patient.post(f"/appointments/{appointment_id}/cancel", {}).status_code == 409


def test_patient_cannot_touch_another_patients_appointment(client, patient):
    other = new_patient(client)
    slot = free_slots(client)[0]
    appointment = other.post("/appointments", {"slot_id": slot["id"]}).json()
    assert patient.get(f"/appointments/{appointment['id']}").status_code == 404
    assert patient.post(f"/appointments/{appointment['id']}/cancel", {}).status_code == 404
    new_slot = free_slots(client)[0]
    assert patient.post(f"/appointments/{appointment['id']}/reschedule", {"new_slot_id": new_slot["id"]}).status_code == 404


def test_reschedule_moves_the_booking_and_frees_the_old_slot(client, patient):
    a, b = free_slots(client, 2)
    appointment = patient.post("/appointments", {"slot_id": a["id"]}).json()
    r = patient.post(f"/appointments/{appointment['id']}/reschedule", {"new_slot_id": b["id"]})
    assert r.status_code == 200 and r.json()["slot_id"] == b["id"] and r.json()["appointment_code"] == appointment["appointment_code"]
    assert new_patient(client).post("/appointments", {"slot_id": a["id"]}).status_code == 201


def test_reschedule_to_taken_slot_keeps_the_original(client, patient):
    a, b = free_slots(client, 2)
    appointment = patient.post("/appointments", {"slot_id": a["id"]}).json()
    assert new_patient(client).post("/appointments", {"slot_id": b["id"]}).status_code == 201
    r = patient.post(f"/appointments/{appointment['id']}/reschedule", {"new_slot_id": b["id"]})
    assert r.status_code == 409
    assert patient.get(f"/appointments/{appointment['id']}").json()["slot_id"] == a["id"]


def test_concurrent_swaps_do_not_deadlock(client):
    a, b = free_slots(client, 2)
    x, y = new_patient(client), new_patient(client)
    ax = x.post("/appointments", {"slot_id": a["id"]}).json()
    ay = y.post("/appointments", {"slot_id": b["id"]}).json()

    def move(args):
        api, appointment, target = args
        with TestClient(app) as c:
            return c.post(f"/api/v1/appointments/{appointment['id']}/reschedule", json={"new_slot_id": target["id"]}, headers=api.headers).status_code

    with ThreadPoolExecutor(2) as pool:
        codes = list(pool.map(move, [(x, ax, b), (y, ay, a)]))
    assert codes == [409, 409]  # neither target was free
