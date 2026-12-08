import pytest

from app.ai import rag
from app.database.session import SessionLocal


@pytest.fixture(scope="module", autouse=True)
def index(database):
    with SessionLocal() as db:
        rag.build(db)


@pytest.mark.parametrize("query,expected", [
    ("When do you open?", "08:00"), ("What documents do I need for my first visit?", "photo ID"),
    ("where can i park", "car park"), ("can I cancel my appointment", "2 hours"), ("visiting hours", "10:00"),
    ("Do you have wheelchairs?", "Wheelchairs"), ("Do you offer child vaccinations?", "Pediatrics"),
])
def test_english_retrieval(query, expected):
    with SessionLocal() as db:
        hits = rag.search(db, query, "en")
    assert hits and any(expected in h["text"] for h in hits), hits


@pytest.mark.parametrize("query,expected", [
    ("โรงพยาบาลเปิดกี่โมง", "08:00"), ("จอดรถที่ไหน", "จอด"), ("ยกเลิกนัดได้ไหม", "2 ชั่วโมง"),
    ("แผนกผิวหนังอยู่ไหน", "อาคาร B"), ("ต้องเตรียมเอกสารอะไรบ้าง", "บัตร"),
])
def test_thai_retrieval(query, expected):
    with SessionLocal() as db:
        hits = rag.search(db, query, "th")
    assert hits and any(expected in h["text"] for h in hits), hits


@pytest.mark.parametrize("query", ["What is the capital of Mongolia?", "Tell me a joke about penguins", "ราคาทองวันนี้เท่าไร"])
def test_unrelated_questions_find_nothing(query):
    with SessionLocal() as db:
        assert rag.search(db, query) == []
