from fastapi import APIRouter, Depends
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.ai.llm import ai_status
from app.database.session import get_db
from app.knowledge_graph import service as graph
from app.models import HospitalFAQ
from app.services import settings_service

router = APIRouter(tags=["hospital"])


@router.get("/hospital/info")
def info(db: Session = Depends(get_db)):
    return {"name": settings_service.get_all(db)["hospital_name"]}


@router.get("/hospital/faqs")
def faqs(db: Session = Depends(get_db)):
    rows = db.scalars(select(HospitalFAQ).where(HospitalFAQ.is_active).order_by(HospitalFAQ.category, HospitalFAQ.id))
    return [{"id": f.id, "category": f.category, "question_en": f.question_en, "question_th": f.question_th,
             "answer_en": f.answer_en, "answer_th": f.answer_th} for f in rows]


@router.get("/health")
def health(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))
    return {"status": "ok", "database": "ok", "knowledge_graph": graph.status(), "ai": ai_status()}
