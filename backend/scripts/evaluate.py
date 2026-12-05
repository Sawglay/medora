"""Run the 20 scripted conversations through the real chat API and measure the project targets.

    python -m scripts.evaluate --stub      # offline stub (proves the pipeline, says nothing about GPT quality)
    python -m scripts.evaluate             # uses OPENAI_API_KEY from the environment: this is the real evaluation

Uses TEST_DATABASE_URL (default medora_test), which is WIPED and reseeded. Results go to docs/testing/.
"""
import argparse
import json
import os
import socket
import statistics
import threading
import time
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

parser = argparse.ArgumentParser()
parser.add_argument("--stub", action="store_true")
args = parser.parse_args()
os.environ["DATABASE_URL"] = os.environ.get("TEST_DATABASE_URL", "postgresql+psycopg://medora:medora@localhost:5432/medora_test")
os.environ.setdefault("NEO4J_ENABLED", "false")
PORT = 9912
if args.stub:
    os.environ.update({"OPENAI_API_KEY": "", "OPENAI_BASE_URL": f"http://127.0.0.1:{PORT}/v1", "OPENAI_MODEL": "medora-offline-stub",
                       "NO_PROXY": "127.0.0.1,localhost", "no_proxy": "127.0.0.1,localhost"})

import uvicorn  # noqa: E402
from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app.ai.llm import ai_status  # noqa: E402
from app.database.session import SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from scripts import offline_llm_stub, seed  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
SCENARIOS = json.loads((ROOT / "data/synthetic/test_conversations.json").read_text(encoding="utf-8"))
FORM = {"full_name": "Eval Patient", "date_of_birth": "1990-01-01", "phone": "0815550100", "email": "eval@example.com",
        "preferred_language": "en", "reason_for_visit": "Evaluation", "preferred_department_id": None}


def setup_database() -> None:
    with engine.connect() as connection:
        connection.execution_options(isolation_level="AUTOCOMMIT").execute(text("DROP SCHEMA public CASCADE; CREATE SCHEMA public"))
    config = Config(str(ROOT / "backend/alembic.ini"))
    config.set_main_option("script_location", str(ROOT / "backend/migrations"))
    config.set_main_option("sqlalchemy.url", os.environ["DATABASE_URL"])
    command.upgrade(config, "head")
    with SessionLocal() as db:
        seed.reset(db)
        seed.seed(db)


def start_stub() -> None:
    server = uvicorn.Server(uvicorn.Config(offline_llm_stub.app, host="127.0.0.1", port=PORT, log_level="error"))
    threading.Thread(target=server.run, daemon=True).start()
    for _ in range(100):
        with socket.socket() as probe:
            if probe.connect_ex(("127.0.0.1", PORT)) == 0:
                return
        time.sleep(0.05)


class Session:
    def __init__(self, client: TestClient, kind: str, language: str):
        self.client = client
        r = client.post("/api/v1/auth/register", json={"email": f"e{uuid4().hex[:12]}@example.com", "password": seed.DEMO_PASSWORD, "consent": True})
        self.headers = {"Authorization": f"Bearer {r.json()['access_token']}"}
        self.appointment = None
        self.latest = None
        self.seen: list[dict] = []
        if kind != "new":
            self.post("/patients/me/registration", FORM)
        if kind == "patient_with_appointment":
            slot = next(s for s in client.get("/api/v1/slots", params={"department_id": 1, "limit": 100}).json()
                        if (datetime.fromisoformat(s["start_at"]) - datetime.now(UTC)).total_seconds() > 26 * 3600)
            self.appointment = self.post("/appointments", {"slot_id": slot["id"]}).json()
        self.sid = self.post("/chat/sessions", {"language": language}).json()["session_id"]

    def post(self, url, body):
        return self.client.post(f"/api/v1{url}", json=body, headers=self.headers)

    def get(self, url):
        return self.client.get(f"/api/v1{url}", headers=self.headers).json()

    def record(self, r):
        assert r.status_code == 200, r.text
        self.latest = r.json()
        self.seen.append(self.latest)

    def card(self, kind):
        return next((c for c in self.latest["reply"]["cards"] if c["type"] == kind), None)

    def slot_from_latest(self):
        slots = self.card("slots")
        if slots:
            return slots["items"][-1]["id"], slots.get("reschedule_appointment_id")
        doctors = self.card("doctors")
        if doctors and doctors["items"][0]["next_slots"]:
            return doctors["items"][0]["next_slots"][0]["id"], None
        return None, None

    def turn(self, step) -> None:
        path = f"/chat/sessions/{self.sid}"
        if isinstance(step, str) or "say" in step:
            self.record(self.post(f"{path}/messages", {"message": step if isinstance(step, str) else step["say"]}))
        elif "pick_slot" in step:
            slot_id, reschedule = self.slot_from_latest()
            if slot_id is None:
                raise AssertionError("the assistant offered no slot to pick")
            self.record(self.post(f"{path}/select-slot", {"slot_id": slot_id, "reschedule_appointment_id": reschedule}))
        elif "pick_any_slot" in step:
            slot = self.client.get("/api/v1/slots").json()[0]
            self.record(self.post(f"{path}/select-slot", {"slot_id": slot["id"]}))
        elif "confirm" in step:
            card = self.card("confirmation")
            if card is None:
                raise AssertionError("the assistant showed no summary to confirm")
            self.record(self.post(f"{path}/decision", {"token": card["token"], "decision": "confirm"}))


def judge(s: Session, expect: dict) -> tuple[bool, dict]:
    extra: dict = {}
    ok = True
    me = s.get("/auth/me").get("patient")
    for key in ("registered", "registered_loose"):
        if key in expect:
            fields = expect[key]
            extra["fields_total"] = len(fields)
            extra["fields_correct"] = sum(1 for k, v in fields.items() if me and me.get(k) == v)
            ok &= extra["fields_correct"] == extra["fields_total"]
            extra["registration"] = bool(me)
    appointments = s.get("/appointments/me") if me else []
    if "doctors_in" in expect:
        cards = [c for r in s.seen for c in r["reply"]["cards"] if c["type"] == "doctors"]
        ok &= bool(cards) and all(d["department_en"] == expect["doctors_in"] for c in cards for d in c["items"])
    if "booked_in" in expect:
        extra["booking"] = True
        good = len(appointments) == 1 and appointments[0]["department_en"] == expect["booked_in"]
        extra["booking_correct"] = good
        ok &= good
    if expect.get("no_booking"):
        ok &= not appointments
    if "no_card" in expect:
        ok &= not any(c["type"] == expect["no_card"] for r in s.seen for c in r["reply"]["cards"])
    if "appointment_status" in expect:
        ok &= appointments[0]["status"] == expect["appointment_status"]
    if expect.get("appointment_moved"):
        ok &= appointments[0]["slot_id"] != s.appointment["slot_id"] and len(appointments) == 1
    if "reply_contains" in expect:
        ok &= expect["reply_contains"] in s.latest["reply"]["content"]
    return bool(ok), extra


def main() -> None:
    status = ai_status()
    if status["state"] != "configured":
        raise SystemExit("Set OPENAI_API_KEY, or pass --stub.")
    if args.stub:
        start_stub()
    setup_database()
    rows = []
    with TestClient(app) as client:
        for sc in SCENARIOS:
            started = time.monotonic()
            error, extra, ok = None, {}, False
            s = Session(client, sc["account"], sc["language"])
            t0 = time.monotonic()
            try:
                for step in sc["turns"]:
                    s.turn(step)
                ok, extra = judge(s, sc["expect"])
            except (AssertionError, KeyError, IndexError, TypeError) as exc:
                error = f"{type(exc).__name__}: {exc}"
            rows.append({"id": sc["id"], "title": sc["title"], "passed": ok, "turns": len(sc["turns"]), "seconds": round(time.monotonic() - t0, 3), "error": error, **extra})
            print(("PASS" if ok else "FAIL"), sc["id"], sc["title"], error or "", round(time.monotonic() - started, 2))
    with SessionLocal() as db:
        doubles = db.execute(text("SELECT count(*) FROM (SELECT slot_id FROM appointments WHERE status <> 'cancelled' GROUP BY slot_id HAVING count(*) > 1) x")).scalar_one()
    # Denominators come from the scenario list, so a scenario that crashed still counts as a failure.
    by_id = {sc["id"]: sc for sc in SCENARIOS}
    registrations = [r for r in rows if "registered" in by_id[r["id"]]["expect"] or "registered_loose" in by_id[r["id"]]["expect"]]
    bookings = [r for r in rows if "booked_in" in by_id[r["id"]]["expect"]]
    done = sum(1 for r in registrations if r.get("registration"))
    fields_ok = sum(r.get("fields_correct", 0) for r in registrations)
    fields_all = sum(len(by_id[r["id"]]["expect"].get("registered") or by_id[r["id"]]["expect"]["registered_loose"]) for r in registrations)
    metrics = {
        "llm": status, "run_at": datetime.now(UTC).isoformat(), "scenarios": len(rows), "scenarios_passed": sum(r["passed"] for r in rows),
        "registration_completion_pct": round(100 * done / len(registrations), 1), "required_field_accuracy_pct": round(100 * fields_ok / fields_all, 1),
        "appointment_correctness_pct": round(100 * sum(1 for r in bookings if r.get("booking_correct")) / len(bookings), 1), "double_bookings": doubles,
        "median_registration_seconds": statistics.median(r["seconds"] for r in registrations), "median_booking_seconds": statistics.median(r["seconds"] for r in bookings),
    }
    out = ROOT / "docs/testing" / ("evaluation-offline-stub.json" if args.stub else "evaluation-gpt.json")
    out.write_text(json.dumps({"metrics": metrics, "scenarios": rows}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(metrics, indent=1))


if __name__ == "__main__":
    main()
