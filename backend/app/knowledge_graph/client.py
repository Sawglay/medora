"""Thin Neo4j access layer. Anything with run(cypher, params) -> list[dict] can stand in for it."""
import logging
import time
from typing import Protocol

from neo4j import GraphDatabase

from app.core.config import get_settings

log = logging.getLogger("medora.graph")
RETRY_AFTER_SECONDS = 30


class GraphExecutor(Protocol):
    supports_schema: bool

    def run(self, cypher: str, params: dict | None = None) -> list[dict]: ...


class Neo4jExecutor:
    supports_schema = True

    def __init__(self):
        s = get_settings()
        self.driver = GraphDatabase.driver(s.neo4j_uri, auth=(s.neo4j_user, s.neo4j_password),
                                           connection_timeout=2, connection_acquisition_timeout=3,
                                           max_transaction_retry_time=2)

    def run(self, cypher: str, params: dict | None = None) -> list[dict]:
        with self.driver.session() as session:
            return [record.data() for record in session.run(cypher, params or {})]


_executor: GraphExecutor | None = None
_down_until = 0.0


def set_executor(executor: GraphExecutor | None) -> None:
    """Install a different Cypher engine. Used by the tests."""
    global _executor, _down_until
    _executor, _down_until = executor, 0.0


def get_executor() -> GraphExecutor | None:
    """Return the executor, or None while Neo4j is disabled or recently failed."""
    global _executor
    if _executor is not None:
        return None if time.monotonic() < _down_until else _executor
    if not get_settings().neo4j_enabled or time.monotonic() < _down_until:
        return None
    _executor = Neo4jExecutor()
    return _executor


def mark_down(exc: Exception) -> None:
    global _down_until
    _down_until = time.monotonic() + RETRY_AFTER_SECONDS
    log.warning("knowledge graph unavailable, using PostgreSQL fallback for %ss: %s", RETRY_AFTER_SECONDS, exc)
