from datetime import date, timedelta

from sqlalchemy import func, select

from app.database.session import SessionLocal
from app.models import Doctor, Patient


def test_dashboard_ward_mutations_and_permissions(staff, admin, patient):
    path = "/stats/dashboard"
    before = staff.get(path).json()
    ward = {"name": "Test ICU ward", "is_icu": True, "total": 12, "occupied": 4}
    assert patient.get(path).status_code == 403
    assert patient.get("/bed-wards").status_code == 403
    assert staff.post("/bed-wards", ward).status_code == 403
    assert admin.post("/bed-wards", {**ward, "occupied": 13}).status_code == 422
    created = admin.post("/bed-wards", ward)
    assert created.status_code == 201, created.text
    record = created.json()
    url = f"/bed-wards/{record['id']}"
    assert admin.post("/bed-wards", ward).status_code == 409
    assert staff.put(url, {**ward, "revision": record["revision"]}).status_code == 403
    assert admin.put(url, {**ward, "occupied": 7, "revision": record["revision"]}).status_code == 200
    assert admin.put(url, {**ward, "revision": record["revision"]}).status_code == 409
    after = staff.get(path).json()
    for category in ("capacity", "icu"):
        assert after[category] == {"wards": before[category]["wards"] + 1,
                                   "total": before[category]["total"] + 12,
                                   "occupied": before[category]["occupied"] + 7}
    assert any(item["id"] == record["id"] and item["occupied"] == 7 for item in staff.get("/bed-wards").json())


def test_dashboard_counts_and_date_filters_match_records(staff):
    overview = staff.get("/stats/dashboard")
    assert overview.status_code == 200, overview.text
    data = overview.json()
    with SessionLocal() as db:
        patient_count = db.scalar(select(func.count(Patient.id)))
        doctor_count = db.scalar(select(func.count(Doctor.id)))
    assert sum(row["male"] + row["female"] + row["other"] for row in data["demographics"]) == patient_count
    assert sum(row["count"] for row in data["departments"]) + data["unassigned"] == patient_count
    assert sum(row["total"] for row in data["doctors"]) == doctor_count
    assert all(0 <= row["available"] <= row["total"] for row in data["doctors"])

    dept = max(data["departments"], key=lambda row: row["count"])
    first = date.today() - timedelta(days=20)
    last = first + timedelta(days=28)
    params = {"department_id": dept["id"], "date_from": str(first), "date_to": str(last)}
    found = staff.get("/patients", params={"department_id": dept["id"]}).json()
    assert found["total"] == dept["count"]
    rows = staff.get("/appointments", params=params).json()
    for period in ("day", "week", "month"):
        grouped = staff.get("/stats/dashboard", params={**params, "period": period}).json()
        assert sum(row["total"] for row in grouped["trend"]) == rows["total"]
        assert sum(row["male"] + row["female"] + row["other"] for row in grouped["demographics"]) == dept["count"]
    assert staff.get("/stats/dashboard", params={"date_from": str(last), "date_to": str(first)}).status_code == 422
