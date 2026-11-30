from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.api.deps import client_ip, current_patient, patient_only, staff_only
from app.database.session import get_db
from app.models import Patient, User
from app.schemas import presenters
from app.schemas.inputs import PatientUpdate, RegistrationIn
from app.services import patients as svc

router = APIRouter(prefix="/patients", tags=["patients"])


def to_data(body: RegistrationIn) -> svc.RegistrationData:
    return svc.RegistrationData(
        full_name=body.full_name, date_of_birth=body.date_of_birth, gender=body.gender, phone=body.phone, email=body.email,
        preferred_language=body.preferred_language, reason_for_visit=body.reason_for_visit,
        department_id=body.preferred_department_id)


@router.post("/me/registration", status_code=201)
def complete_registration(body: RegistrationIn, request: Request, user: User = Depends(patient_only),
                          db: Session = Depends(get_db)):
    patient = svc.register(db, to_data(body), channel="web_form", actor=user, link_user=user, ip=client_ip(request))
    db.commit()
    return presenters.patient(patient, detail=True)


@router.get("/me")
def my_profile(patient: Patient = Depends(current_patient)):
    return presenters.patient(patient, detail=True)


@router.put("/me")
def update_my_profile(body: PatientUpdate, request: Request, patient: Patient = Depends(current_patient),
                      user: User = Depends(patient_only), db: Session = Depends(get_db)):
    svc.update(db, patient, body.model_dump(exclude_unset=True), user, client_ip(request))
    db.commit()
    return presenters.patient(patient, detail=True)


@router.get("")
def list_patients(q: str | None = None, department_id: int | None = Query(None, gt=0),
                  page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100),
                  _: User = Depends(staff_only), db: Session = Depends(get_db)):
    query = select(Patient)
    if department_id is not None:
        latest = svc.latest_registration_departments()
        query = query.join(latest, latest.c.patient_id == Patient.id).where(latest.c.preferred_department_id == department_id)
    if q and q.strip():
        like = f"%{q.strip()}%"
        query = query.where(or_(Patient.full_name.ilike(like), Patient.patient_code.ilike(like),
                                Patient.phone.ilike(like), Patient.email.ilike(like)))
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    rows = db.scalars(query.order_by(Patient.created_at.desc(), Patient.id.desc()).offset((page - 1) * page_size).limit(page_size)).all()
    return {"items": [presenters.patient(p) for p in rows], "total": total, "page": page, "page_size": page_size}


@router.post("", status_code=201)
def staff_register(body: RegistrationIn, request: Request, user: User = Depends(staff_only), db: Session = Depends(get_db)):
    patient = svc.register(db, to_data(body), channel="staff", actor=user, ip=client_ip(request))
    db.commit()
    return presenters.patient(patient, detail=True)


@router.get("/{patient_id}")
def get_patient(patient_id: int, _: User = Depends(staff_only), db: Session = Depends(get_db)):
    return presenters.patient(svc.get_or_404(db, patient_id), detail=True)


@router.put("/{patient_id}")
def update_patient(patient_id: int, body: PatientUpdate, request: Request, user: User = Depends(staff_only),
                   db: Session = Depends(get_db)):
    patient = svc.update(db, svc.get_or_404(db, patient_id), body.model_dump(exclude_unset=True), user, client_ip(request))
    db.commit()
    return presenters.patient(patient, detail=True)
