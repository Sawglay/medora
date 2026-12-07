"""Scenario H and authentication behaviour."""
from sqlalchemy import select

from app.core.security import create_access_token, hash_password
from app.database.session import SessionLocal
from app.models import User
from tests.conftest import Api, PASSWORD, login, new_account


def test_passwords_are_hashed(client):
    api = new_account(client)
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == api.user["email"]))
    assert user.password_hash != PASSWORD and user.password_hash.startswith("$2")


def test_signup_requires_consent(client):
    r = client.post("/api/v1/auth/register", json={"email": "x@example.com", "password": PASSWORD, "consent": False})
    assert r.status_code == 422 and r.json()["error"]["details"]["field"] == "consent"


def test_signup_rejects_weak_password_and_duplicate_email(client):
    assert client.post("/api/v1/auth/register", json={"email": "w@example.com", "password": "short", "consent": True}).status_code == 422
    api = new_account(client)
    r = client.post("/api/v1/auth/register", json={"email": api.user["email"], "password": PASSWORD, "consent": True})
    assert r.status_code == 409 and r.json()["error"]["code"] == "email_taken"


def test_login_wrong_password(client):
    r = client.post("/api/v1/auth/login", json={"email": "patient001@example.com", "password": "nope"})
    assert r.status_code == 401 and r.json()["error"]["code"] == "invalid_credentials"


def test_account_locks_after_repeated_failures(client):
    api = new_account(client)
    body = {"email": api.user["email"], "password": "wrong-pass1"}
    for _ in range(5):
        assert client.post("/api/v1/auth/login", json=body).status_code == 401
    r = client.post("/api/v1/auth/login", json={"email": api.user["email"], "password": PASSWORD})
    assert r.status_code == 401 and r.json()["error"]["code"] == "account_locked"


def test_portals_are_separate(client):
    r = client.post("/api/v1/auth/login", json={"email": "patient001@example.com", "password": PASSWORD, "portal": "staff"})
    assert r.status_code == 403 and r.json()["error"]["code"] == "wrong_portal"
    r = client.post("/api/v1/auth/login", json={"email": "staff@medora.example.com", "password": PASSWORD, "portal": "patient"})
    assert r.status_code == 403


def test_no_token_is_rejected(client):
    assert client.get("/api/v1/auth/me").status_code == 401
    assert client.get("/api/v1/patients").status_code == 401


def test_garbage_token_is_rejected(client):
    r = client.get("/api/v1/auth/me", headers={"Authorization": "Bearer not.a.token"})
    assert r.status_code == 401


def test_expired_session_has_its_own_code(client):
    token = create_access_token(1, "admin", minutes=-1)
    r = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 401 and r.json()["error"]["code"] == "session_expired"


def test_forged_role_claim_does_not_grant_access(client):
    api = new_account(client)
    token = create_access_token(api.user["id"], "admin")  # correctly signed, but the database says patient
    r = client.get("/api/v1/admin/staff", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 403


def test_patient_denied_admin_and_staff_endpoints(client, patient):
    denied = [("get", "/admin/staff"), ("get", "/admin/audit-logs"), ("get", "/admin/settings"), ("get", "/patients"),
              ("get", "/appointments"), ("get", "/stats/overview")]
    for method, url in denied:
        assert getattr(patient, method)(url).status_code == 403, url
    assert patient.post("/doctors", {"full_name": "X Y", "full_name_th": "ก ข", "department_id": 1}).status_code == 403
    assert patient.post("/departments", {"code": "XX", "name_en": "X dep", "name_th": "ก ข"}).status_code == 403
    assert patient.patch("/appointments/1/status", {"status": "completed"}).status_code == 403


def test_staff_denied_admin_only_endpoints(staff):
    assert staff.get("/admin/staff").status_code == 403
    assert staff.get("/admin/audit-logs").status_code == 403
    assert staff.post("/doctors", {"full_name": "X Y", "full_name_th": "ก ข", "department_id": 1}).status_code == 403


def test_deactivated_user_loses_access_immediately(client, admin):
    r = admin.post("/admin/staff", {"email": "temp.staff@example.com", "password": PASSWORD, "full_name": "Temp Staff", "position": "Clerk"})
    assert r.status_code == 201
    temp = login(client, "temp.staff@example.com", portal="staff")
    assert temp.get("/patients").status_code == 200
    assert admin.put(f"/admin/staff/{r.json()['id']}", {"is_active": False}).status_code == 200
    assert temp.get("/patients").status_code == 401


def test_security_events_are_audited(client, admin):
    new_account(client)
    items = admin.get("/admin/audit-logs", params={"q": "auth.signup"}).json()["items"]
    assert items and items[0]["action"] == "auth.signup"
