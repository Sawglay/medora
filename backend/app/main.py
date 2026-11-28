import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import OperationalError, SQLAlchemyError

from app.api.routes import admin, appointments, auth, catalog, chat, dashboard, hospital, patients, stats
from app.core.config import get_settings
from app.core.errors import AppError

log = logging.getLogger("medora")
settings = get_settings()
if settings.app_env == "production" and "change-me" in settings.jwt_secret:
    raise RuntimeError("Set JWT_SECRET to a private value before running in production.")

app = FastAPI(title="Medora API", version="1.0.0",
              description="AI-assisted hospital registration and appointment system. Academic prototype with fictional data.",
              docs_url="/api/docs", openapi_url="/api/openapi.json", redoc_url=None)
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origin_list, allow_credentials=False,
                   allow_methods=["*"], allow_headers=["*"])


def error_body(code: str, message: str, message_th: str, details: dict | None = None) -> dict:
    return {"error": {"code": code, "message": message, "message_th": message_th, "details": details or {}}}


@app.exception_handler(AppError)
async def app_error(_: Request, exc: AppError):
    return JSONResponse(error_body(exc.code, exc.message, exc.message_th, exc.details), status_code=exc.status_code)


@app.exception_handler(RequestValidationError)
async def request_invalid(_: Request, exc: RequestValidationError):
    fields = [".".join(str(p) for p in e["loc"][1:]) for e in exc.errors()]
    return JSONResponse(error_body("validation_failed", "Some information is missing or invalid.",
                                   "ข้อมูลบางส่วนขาดหายหรือไม่ถูกต้อง", {"fields": fields}), status_code=422)


@app.exception_handler(OperationalError)
async def database_down(_: Request, exc: OperationalError):
    log.error("database unavailable: %s", exc)
    return JSONResponse(error_body("database_unavailable", "The hospital database is unavailable. Please try again shortly.",
                                   "ฐานข้อมูลโรงพยาบาลไม่พร้อมใช้งาน กรุณาลองอีกครั้งในภายหลัง"), status_code=503)


@app.exception_handler(SQLAlchemyError)
async def database_error(_: Request, exc: SQLAlchemyError):
    log.exception("database error", exc_info=exc)
    return JSONResponse(error_body("database_error", "We could not save this. Nothing was changed. Please try again.",
                                   "ไม่สามารถบันทึกได้ และยังไม่มีการเปลี่ยนแปลงใดๆ กรุณาลองอีกครั้ง"), status_code=500)


for module in (auth, patients, catalog, appointments, stats, dashboard, admin, chat, hospital):
    app.include_router(module.router, prefix="/api/v1")

