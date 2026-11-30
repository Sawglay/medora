from uuid import uuid4

from fastapi import APIRouter, Depends, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai import orchestrator
from app.api.deps import client_ip, patient_only
from app.core.errors import NotFound
from app.database.session import get_db
from app.models import Conversation, User
from app.schemas.inputs import ActionDecisionIn, ChatMessageIn, ChatSessionIn, SelectSlotIn
from app.services.validation import validate_language

router = APIRouter(prefix="/chat", tags=["chat"])


def owned(db: Session, session_id: str, user: User, *, lock: bool = False) -> Conversation:
    query = select(Conversation).where(Conversation.session_id == session_id, Conversation.user_id == user.id)
    conversation = db.scalar(query.with_for_update() if lock else query)
    if not conversation:
        raise NotFound("This conversation has ended. Please start a new one.", message_th="การสนทนานี้สิ้นสุดแล้ว กรุณาเริ่มใหม่",
                       code="conversation_not_found")
    return conversation


@router.post("/sessions", status_code=201)
def start(body: ChatSessionIn, user: User = Depends(patient_only), db: Session = Depends(get_db)):
    conversation = Conversation(session_id=str(uuid4()), user_id=user.id, language=validate_language(body.language), transcript=[])
    db.add(conversation)
    db.commit()
    return orchestrator.public_view(conversation)


@router.get("/sessions/latest")
def latest(user: User = Depends(patient_only), db: Session = Depends(get_db)):
    orchestrator.purge_expired(db)
    conversation = db.scalar(select(Conversation).where(Conversation.user_id == user.id).order_by(Conversation.updated_at.desc()).limit(1))
    return orchestrator.public_view(conversation) if conversation else None


@router.get("/sessions/{session_id}")
def get_session(session_id: str, user: User = Depends(patient_only), db: Session = Depends(get_db)):
    return orchestrator.public_view(owned(db, session_id, user))


@router.post("/sessions/{session_id}/messages")
def send(session_id: str, body: ChatMessageIn, request: Request, user: User = Depends(patient_only), db: Session = Depends(get_db)):
    # The row lock keeps two tabs from racing through one conversation's confirmation state.
    conversation = owned(db, session_id, user, lock=True)
    return orchestrator.handle_message(db, conversation, user, body.message, body.language, client_ip(request))


@router.post("/sessions/{session_id}/select-slot")
def select_slot(session_id: str, body: SelectSlotIn, request: Request, user: User = Depends(patient_only), db: Session = Depends(get_db)):
    conversation = owned(db, session_id, user, lock=True)
    return orchestrator.handle_slot_selection(db, conversation, user, body.slot_id, body.reschedule_appointment_id, client_ip(request))


@router.post("/sessions/{session_id}/decision")
def decide(session_id: str, body: ActionDecisionIn, request: Request, user: User = Depends(patient_only), db: Session = Depends(get_db)):
    conversation = owned(db, session_id, user, lock=True)
    return orchestrator.handle_decision(db, conversation, user, body.token, body.decision, client_ip(request))


@router.get("/status")
def status(db: Session = Depends(get_db)):
    from app.ai.llm import ai_status
    from app.services import settings_service
    return {**ai_status(), "chatbot_enabled": settings_service.get_value(db, "chatbot_enabled")}
