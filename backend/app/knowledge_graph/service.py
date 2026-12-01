"""Doctor and department discovery through the graph, with a PostgreSQL fallback.

The graph answers "who is relevant?". It never answers "when are they free?"; only PostgreSQL does that.
"""
import logging

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import Department, Doctor, Service, Specialization
from app.services import settings_service

from . import client, queries

log = logging.getLogger("medora.graph")


def _terms(*values) -> list[str]:
    terms: set[str] = set()
    for value in values:
        for item in value if isinstance(value, (list, tuple)) else [value]:
            if item and len(item.strip()) >= 3:
                terms.add(item.strip().lower())
    return sorted(terms)


def spec_terms(s: Specialization) -> list[str]:
    return _terms(s.name_en, s.name_th, s.keywords or [])


def dept_terms(d: Department) -> list[str]:
    return _terms(d.name_en, d.name_th, d.code)


def service_terms(s: Service) -> list[str]:
    return _terms(s.name_en, s.name_th)


def _matches(terms: list[str], term: str) -> bool:
    return any(t in term or term in t for t in terms)


def sync(db: Session, executor: client.GraphExecutor | None = None) -> dict:
    """Project PostgreSQL reference data into the graph."""
    target = executor or client.get_executor()
    run = target.run
    if target.supports_schema:
        for statement in queries.CONSTRAINTS:
            run(statement)
    run(queries.CLEAR)
    name = settings_service.get_all(db)["hospital_name"]
    run(queries.UPSERT_HOSPITAL, {"name_en": name["en"], "name_th": name["th"]})
    departments = db.scalars(select(Department)).unique().all()
    specializations = db.scalars(select(Specialization)).all()
    doctors = db.scalars(select(Doctor)).unique().all()
    services = db.scalars(select(Service)).all()
    run(queries.UPSERT_DEPARTMENTS, {"rows": [
        {"id": d.id, "code": d.code, "name_en": d.name_en, "name_th": d.name_th, "active": d.is_active, "terms": dept_terms(d)}
        for d in departments]})
    run(queries.UPSERT_SPECIALIZATIONS, {"rows": [
        {"id": s.id, "name_en": s.name_en, "name_th": s.name_th, "terms": spec_terms(s)} for s in specializations]})
    run(queries.UPSERT_DOCTORS, {"rows": [
        {"id": d.id, "full_name": d.full_name, "full_name_th": d.full_name_th, "active": d.is_active,
         "department_id": d.department_id} for d in doctors]})
    links = [{"doctor_id": d.id, "specialization_id": s.id} for d in doctors for s in d.specializations]
    if links:
        run(queries.LINK_SPECIALIZATIONS, {"rows": links})
    if services:
        run(queries.UPSERT_SERVICES, {"rows": [
            {"id": s.id, "department_id": s.department_id, "name_en": s.name_en, "name_th": s.name_th,
             "active": s.is_active, "terms": service_terms(s)} for s in services]})
    return {"departments": len(departments), "doctors": len(doctors), "specializations": len(specializations),
            "services": len(services)}


def sync_quietly(db: Session) -> None:
    """Keep the graph current after an admin change. PostgreSQL stays authoritative if this fails."""
    executor = client.get_executor()
    if executor is None:
        return
    try:
        sync(db, executor)
    except Exception as exc:  # noqa: BLE001 - the driver raises many types; none may fail the request
        client.mark_down(exc)


def find_doctor_ids(db: Session, term: str) -> tuple[list[int], str]:
    """Return (doctor ids, source). source is 'neo4j' or 'postgres_fallback'."""
    needle = term.strip().lower()
    executor = client.get_executor()
    if executor is not None:
        try:
            found: set[int] = set()
            for query in (queries.DOCTORS_BY_SPECIALIZATION, queries.DOCTORS_BY_DEPARTMENT, queries.DOCTORS_BY_SERVICE):
                found |= {row["doctor_id"] for row in executor.run(query, {"term": needle})}
            return sorted(found), "neo4j"
        except Exception as exc:  # noqa: BLE001
            client.mark_down(exc)
    return _find_in_postgres(db, needle), "postgres_fallback"


def _find_in_postgres(db: Session, needle: str) -> list[int]:
    found: set[int] = set()
    for d in db.scalars(select(Doctor).where(Doctor.is_active)).unique().all():
        if not d.department.is_active:
            continue
        if _matches(dept_terms(d.department), needle) or any(_matches(spec_terms(s), needle) for s in d.specializations) \
                or any(s.is_active and _matches(service_terms(s), needle) for s in d.department.services):
            found.add(d.id)
    return sorted(found)


def doctor_context(doctor_id: int) -> dict | None:
    executor = client.get_executor()
    if executor is None:
        return None
    try:
        rows = executor.run(queries.DOCTOR_GRAPH_CONTEXT, {"doctor_id": doctor_id})
        return rows[0] if rows else None
    except Exception as exc:  # noqa: BLE001
        client.mark_down(exc)
        return None


def status() -> str:
    if not get_settings().neo4j_enabled:
        return "disabled"
    executor = client.get_executor()
    if executor is None:
        return "unavailable_using_postgres_fallback"
    try:
        executor.run(queries.COUNT_NODES)
        return "ok"
    except Exception as exc:  # noqa: BLE001
        client.mark_down(exc)
        return "unavailable_using_postgres_fallback"
