"""Runs Medora's real Cypher against FalkorDB, an embedded openCypher engine.

Neo4j itself could not be installed in the build environment, so this proves the query logic but not
the Neo4j connection. Run tests against a live Neo4j with: NEO4J_TEST_URI=bolt://localhost:7687 pytest -k graph
"""
import os
from unittest import mock

import pytest

from app.database.session import SessionLocal
from app.knowledge_graph import client as graph_client, queries, service
from app.models import Doctor
from tests.conftest import Chat, card


class FalkorExecutor:
    supports_schema = False

    def __init__(self, path):
        from redislite.falkordb_client import FalkorDB
        self.graph = FalkorDB(str(path)).select_graph("medora")

    def run(self, cypher, params=None):
        result = self.graph.query(cypher, params or {})
        headers = [h[1] if isinstance(h, (list, tuple)) else h for h in (result.header or [])]
        return [dict(zip(headers, row)) for row in (result.result_set or [])]


@pytest.fixture(scope="module")
def executor(tmp_path_factory, database):
    if os.environ.get("NEO4J_TEST_URI"):
        with mock.patch.dict(os.environ, {"NEO4J_URI": os.environ["NEO4J_TEST_URI"]}):
            from app.core.config import Settings, get_settings
            get_settings.cache_clear()
            ex = graph_client.Neo4jExecutor()
    else:
        pytest.importorskip("redislite.falkordb_client")
        ex = FalkorExecutor(tmp_path_factory.mktemp("graph") / "g.db")
    with SessionLocal() as db:
        service.sync(db, ex)
    graph_client.set_executor(ex)
    yield ex
    graph_client.set_executor(None)


def names(ids):
    with SessionLocal() as db:
        return {db.get(Doctor, i).full_name for i in ids}


@pytest.mark.parametrize("term,expected", [
    ("heart specialist", {"Dr. Anchalee Srisuk", "Dr. Thanakorn Wattana"}),
    ("cardiology", {"Dr. Anchalee Srisuk", "Dr. Thanakorn Wattana"}),
    ("หัวใจ", {"Dr. Anchalee Srisuk", "Dr. Thanakorn Wattana"}),
    ("Sports Medicine", {"Dr. Nattaya Intarasuk"}),
    ("เบาหวาน", {"Dr. Jiraporn Kaewmanee", "Dr. Preecha Sombat"}),  # the service belongs to the whole department
    ("Echocardiogram", {"Dr. Anchalee Srisuk", "Dr. Thanakorn Wattana"}),
])
def test_graph_finds_the_right_doctors(executor, term, expected):
    with SessionLocal() as db:
        ids, source = service.find_doctor_ids(db, term)
    assert source == "neo4j" and names(ids) == expected


def test_graph_returns_nothing_for_an_unrelated_term(executor):
    with SessionLocal() as db:
        assert service.find_doctor_ids(db, "astrology")[0] == []


def test_graph_matches_the_postgres_fallback(executor):
    with SessionLocal() as db:
        for term in ("heart", "skin", "knee", "เด็ก", "กระเพาะ", "vaccination", "nothing-here"):
            assert sorted(service.find_doctor_ids(db, term)[0]) == service._find_in_postgres(db, term), term


def test_graph_shape(executor):
    counts = {label: executor.run(f"MATCH (n:{label}) RETURN count(n) AS c")[0]["c"]
              for label in ("Hospital", "Department", "Doctor", "Specialization", "Service")}
    assert counts["Hospital"] == 1 and counts["Department"] >= 5 and counts["Doctor"] >= 10 and counts["Specialization"] >= 10
    rels = {name: executor.run(f"MATCH ()-[r:{name}]->() RETURN count(r) AS c")[0]["c"]
            for name in ("HAS_DEPARTMENT", "HAS_DOCTOR", "HAS_SPECIALIZATION", "OFFERS_SERVICE")}
    assert all(rels.values()), rels


def test_doctor_context_query(executor):
    context = service.doctor_context(1)
    assert context["doctor"] == "Dr. Anchalee Srisuk" and context["department"] == "Cardiology"
    assert context["specializations"] == ["Cardiologist"] and len(context["services"]) == 2


def test_inactive_doctor_leaves_the_graph_results(executor):
    with SessionLocal() as db:
        doctor = db.get(Doctor, 1)
        doctor.is_active = False
        db.commit()
        service.sync(db, executor)
        ids, _ = service.find_doctor_ids(db, "heart")
        doctor.is_active = True
        db.commit()
        service.sync(db, executor)
    assert 1 not in ids


def test_chat_uses_the_graph(executor, patient):
    r = Chat(patient).say("I need to see a heart specialist.")
    assert len(card(r, "doctors")["items"]) == 2
    from sqlalchemy import select
    from app.models import Conversation
    with SessionLocal() as db:
        convo = db.scalars(select(Conversation).order_by(Conversation.id.desc()).limit(1)).first()
    assert any('"knowledge_source": "neo4j"' in (m.get("content") or "") for m in convo.transcript)


def test_failure_falls_back_to_postgres_with_a_label():
    class Broken:
        supports_schema = False

        def run(self, cypher, params=None):
            raise ConnectionError("graph down")

    graph_client.set_executor(Broken())
    try:
        with SessionLocal() as db:
            ids, source = service.find_doctor_ids(db, "heart")
        assert source == "postgres_fallback" and names(ids) == {"Dr. Anchalee Srisuk", "Dr. Thanakorn Wattana"}
    finally:
        graph_client.set_executor(None)


def test_cypher_never_touches_availability():
    text = " ".join(v for k, v in vars(queries).items() if k.isupper() and isinstance(v, str))
    assert "slot" not in text.lower() and "appointment" not in text.lower()


def test_real_neo4j_driver_failure_is_fast_and_falls_back():
    """The actual driver pointed at a closed port: no server, so the app must degrade rather than hang."""
    import time
    from app.core.config import get_settings
    settings = get_settings()
    with mock.patch.object(settings, "neo4j_enabled", True), mock.patch.object(settings, "neo4j_uri", "bolt://127.0.0.1:1"):
        graph_client.set_executor(None)
        started = time.monotonic()
        with SessionLocal() as db:
            ids, source = service.find_doctor_ids(db, "heart")
        elapsed = time.monotonic() - started
        assert source == "postgres_fallback" and len(ids) == 2 and elapsed < 5
        assert service.status() == "unavailable_using_postgres_fallback"
    graph_client.set_executor(None)
