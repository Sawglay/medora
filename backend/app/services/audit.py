from typing import Any

from sqlalchemy.orm import Session

from app.models import AuditLog, User


def record(db: Session, actor: User | None, action: str, entity_type: str | None = None,
           entity_id: Any = None, details: dict | None = None, ip: str | None = None) -> None:
    """Add an audit row to the current transaction, so it commits or rolls back with the change."""
    db.add(AuditLog(
        actor_user_id=actor.id if actor else None,
        actor_role=actor.role_name if actor else None,
        action=action, entity_type=entity_type,
        entity_id=None if entity_id is None else str(entity_id),
        details=details, ip_address=ip,
    ))
