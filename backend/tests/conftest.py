"""Tests run against real PostgreSQL. The LLM is the offline stub, reached through the real OpenAI SDK."""
import os
import socket
import threading
import time
from uuid import uuid4

STUB_PORT = 9911
os.environ.update({
    "DATABASE_URL": os.environ.get("TEST_DATABASE_URL", "postgresql+psycopg://medora:medora@localhost:5432/medora_test"),
    "OPENAI_API_KEY": "", "OPENAI_BASE_URL": f"http://127.0.0.1:{STUB_PORT}/v1", "OPENAI_MODEL": "medora-offline-stub",
    "OPENAI_TIMEOUT_SECONDS": "5", "NEO4J_ENABLED": "false", "NO_PROXY": "127.0.0.1,localhost", "no_proxy": "127.0.0.1,localhost",
})

import httpx  # noqa: E402
import pytest  # noqa: E402
import uvicorn  # noqa: E402
from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app.database.session import SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from scripts import offline_llm_stub, seed  # noqa: E402

PASSWORD = seed.DEMO_PASSWORD


@pytest.fixture(scope="session", autouse=True)
def database():
    with engine.connect() as connection:
        connection.execution_options(isolation_level="AUTOCOMMIT").execute(text("DROP SCHEMA public CASCADE; CREATE SCHEMA public"))
    config = Config("alembic.ini")
    config.set_main_option("sqlalchemy.url", os.environ["DATABASE_URL"])
    command.upgrade(config, "head")
    with SessionLocal() as db:
        seed.reset(db)
        seed.seed(db)
    yield


@pytest.fixture(scope="session", autouse=True)
def llm_stub():
    server = uvicorn.Server(uvicorn.Config(offline_llm_stub.app, host="127.0.0.1", port=STUB_PORT, log_level="error"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    for _ in range(100):
        with socket.socket() as probe:
            if probe.connect_ex(("127.0.0.1", STUB_PORT)) == 0:
                break
        time.sleep(0.05)
    yield
    server.should_exit = True


@pytest.fixture(autouse=True)
def stub_mode():
    offline_llm_stub.STATE["mode"] = "normal"
    yield
    offline_llm_stub.STATE["mode"] = "normal"


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


class Api:
    """Small helper around the test client for one logged-in user."""

    def __init__(self, client: TestClient, token: str, user: dict):
        self.client, self.user = client, user
        self.headers = {"Authorization": f"Bearer {token}"}

    def get(self, url, **kw):
        return self.client.get(f"/api/v1{url}", headers=self.headers, **kw)

    def post(self, url, json=None, headers=None):
        return self.client.post(f"/api/v1{url}", json=json, headers={**self.headers, **(headers or {})})

    def put(self, url, json=None):
        return self.client.put(f"/api/v1{url}", json=json, headers=self.headers)

    def patch(self, url, json=None):
        return self.client.patch(f"/api/v1{url}", json=json, headers=self.headers)

    def delete(self, url):
        return self.client.delete(f"/api/v1{url}", headers=self.headers)


def login(client, email, password=PASSWORD, portal="patient") -> Api:
    r = client.post("/api/v1/auth/login", json={"email": email, "password": password, "portal": portal})
    assert r.status_code == 200, r.text
    return Api(client, r.json()["access_token"], r.json()["user"])


def new_account(client) -> Api:
    email = f"t{uuid4().hex[:12]}@example.com"
    r = client.post("/api/v1/auth/register", json={"email": email, "password": PASSWORD, "consent": True})
    assert r.status_code == 201, r.text
    return Api(client, r.json()["access_token"], r.json()["user"])


REGISTRATION = {"full_name": "Test Patient", "date_of_birth": "1990-05-14", "phone": "081-555-0199", "email": "test@example.com",
                "preferred_language": "en", "reason_for_visit": "Follow-up visit", "preferred_department_id": None}


def new_patient(client) -> Api:
    api = new_account(client)
    r = api.post("/patients/me/registration", REGISTRATION)
    assert r.status_code == 201, r.text
    api.user["patient"] = r.json()
    return api


@pytest.fixture
def patient(client):
    return new_patient(client)


@pytest.fixture
def staff(client):
    return login(client, "staff@medora.example.com", portal="staff")


@pytest.fixture
def admin(client):
    return login(client, "admin@medora.example.com", portal="staff")


_taken: set[int] = set()
_lock = threading.Lock()


def free_slots(client, n=1, **params) -> list[dict]:
    """Distinct future slots at distinct times, at least a day out, unused by other tests."""
    rows = client.get("/api/v1/slots", params={"limit": 500, **params}).json()
    picked, starts = [], set()
    with _lock:
        for s in rows:
            if s["id"] in _taken or s["start_at"] in starts:
                continue
            from datetime import UTC, datetime, timedelta
            if datetime.fromisoformat(s["start_at"]) < datetime.now(UTC) + timedelta(hours=26):
                continue
            picked.append(s)
            starts.add(s["start_at"])
            _taken.add(s["id"])
            if len(picked) == n:
                break
    assert len(picked) == n
    return picked


class Chat:
    def __init__(self, api: Api, language="en"):
        self.api = api
        self.sid = api.post("/chat/sessions", {"language": language}).json()["session_id"]

    def say(self, text):
        r = self.api.post(f"/chat/sessions/{self.sid}/messages", {"message": text})
        assert r.status_code == 200, r.text
        return r.json()

    def pick(self, slot_id, reschedule=None):
        r = self.api.post(f"/chat/sessions/{self.sid}/select-slot", {"slot_id": slot_id, "reschedule_appointment_id": reschedule})
        assert r.status_code == 200, r.text
        return r.json()

    def decide(self, token, decision="confirm"):
        r = self.api.post(f"/chat/sessions/{self.sid}/decision", {"token": token, "decision": decision})
        assert r.status_code == 200, r.text
        return r.json()


def card(response, kind):
    return next((c for c in response["reply"]["cards"] if c["type"] == kind), None)


def control_stub(mode):
    offline_llm_stub.STATE["mode"] = mode


__all__ = ["httpx"]
