"""Scenarios A and B, plus the validation error cases."""
import pytest

from tests.conftest import Chat, REGISTRATION, card, new_account


@pytest.mark.parametrize("field,value,code_field", [
    ("phone", "12345", "phone"), ("email", "not-an-email", "email"), ("date_of_birth", "2099-01-01", "date_of_birth"),
    ("date_of_birth", "31/02/1990", "date_of_birth"), ("full_name", "1", "full_name"), ("gender", "robot", "gender"),
    ("preferred_language", "fr", "preferred_language"), ("reason_for_visit", "  ", "reason_for_visit"),
])
def test_invalid_fields_are_rejected_with_a_field_name(client, field, value, code_field):
    api = new_account(client)
    r = api.post("/patients/me/registration", {**REGISTRATION, field: value})
    assert r.status_code == 422
    assert r.json()["error"]["details"]["field"] == code_field
    assert r.json()["error"]["message"] and r.json()["error"]["message_th"]


def test_missing_required_field(client):
    api = new_account(client)
    body = dict(REGISTRATION)
    del body["phone"]
    assert api.post("/patients/me/registration", body).status_code == 422


def test_form_registration_generates_unique_ids(client):
    a, b = new_account(client), new_account(client)
    x = a.post("/patients/me/registration", REGISTRATION).json()
    y = b.post("/patients/me/registration", REGISTRATION).json()
    assert x["patient_code"].startswith("MDR-") and x["patient_code"] != y["patient_code"]


def test_buddhist_era_birth_year_is_converted(client):
    api = new_account(client)
    r = api.post("/patients/me/registration", {**REGISTRATION, "date_of_birth": "14/05/2533"})
    assert r.status_code == 201 and r.json()["date_of_birth"] == "1990-05-14"


def test_second_registration_is_rejected(client, patient):
    r = patient.post("/patients/me/registration", REGISTRATION)
    assert r.status_code == 409 and r.json()["error"]["code"] == "already_registered"


def test_scenario_a_chat_registration(client):
    api = new_account(client)
    chat = Chat(api)
    r = chat.say("I want to register. My name is Mali Sukjai, born 1992-03-04, phone 081-555-0123, email mali@example.com, "
                 "language English, reason is annual health check, department Internal Medicine")
    confirm = card(r, "confirmation")
    assert confirm and confirm["kind"] == "register" and confirm["summary"]["full_name"] == "Mali Sukjai"
    assert api.get("/auth/me").json()["patient"] is None, "nothing may be saved before confirmation"
    done = chat.say("yes")
    success = card(done, "success")
    assert success["code"].startswith("MDR-")
    me = api.get("/auth/me").json()["patient"]
    assert me["patient_code"] == success["code"] and me["phone"] == "0815550123"
    assert me["registration_channel"] == "chatbot"


def test_scenario_b_incomplete_registration_asks_only_for_what_is_missing(client):
    api = new_account(client)
    chat = Chat(api)
    r = chat.say("Can you help me register? My name is Niran Thongdee, born 1985-11-20, email niran@example.com, "
                 "language English, reason is knee clinic visit, department Orthopedics")
    assert "phone number" in r["reply"]["content"]
    assert card(r, "confirmation") is None
    r = chat.say("0815550124")
    assert card(r, "confirmation")["summary"]["phone"] == "0815550124"


def test_chat_registration_invalid_phone_is_explained_then_corrected(client):
    api = new_account(client)
    chat = Chat(api)
    r = chat.say("Register me. My name is Dara Limthong, born 1990-01-01, phone 123456789, email dara@example.com, "
                 "language English, reason is check, department Dermatology")
    assert card(r, "confirmation") is None and "valid phone" in r["reply"]["content"]
    assert api.get("/auth/me").json()["patient"] is None


def test_patient_can_correct_details_before_confirming(client):
    api = new_account(client)
    chat = Chat(api)
    chat.say("I want to register. My name is Arisa Suwan, born 1995-07-07, phone 0815550125, email arisa@example.com, "
             "language English, reason is skin check, department Dermatology")
    r = chat.say("Sorry, my phone is 0815550126")
    assert card(r, "confirmation")["summary"]["phone"] == "0815550126"
    assert card(chat.say("confirm"), "success")
    assert api.get("/auth/me").json()["patient"]["phone"] == "0815550126"


def test_saying_no_discards_the_registration(client):
    api = new_account(client)
    chat = Chat(api)
    chat.say("I want to register. My name is Ploy Yindee, born 1999-09-09, phone 0815550127, email ploy@example.com, "
             "language English, reason is skin check, department Dermatology")
    chat.say("no")
    assert api.get("/auth/me").json()["patient"] is None


def test_scenario_j_thai_registration(client):
    api = new_account(client)
    chat = Chat(api, "th")
    r = chat.say("ฉันต้องการลงทะเบียน ชื่อ มาลี แสงทอง วันเกิด 14/05/2533 เบอร์ 081-555-0128 อีเมล malee@example.com ภาษาไทย เหตุผลคือ ตรวจสุขภาพประจำปี แผนกอายุรกรรม")
    assert card(r, "confirmation")["summary"]["date_of_birth"] == "1990-05-14"
    done = chat.say("ยืนยัน")
    assert "ลงทะเบียนสำเร็จ" in done["reply"]["content"] and card(done, "success")["code"].startswith("MDR-")
