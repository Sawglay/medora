"""Domain errors with stable machine-readable codes.

Every error reaches the client as {"error": {"code", "message", "message_th", "details"}}
so that the UI and the AI tools can explain the problem and offer a recovery path.
"""
from typing import Any


class AppError(Exception):
    status_code = 400
    code = "bad_request"
    message = "The request could not be processed."
    message_th = "ไม่สามารถดำเนินการตามคำขอได้"

    def __init__(self, message: str | None = None, *, message_th: str | None = None,
                 code: str | None = None, details: dict[str, Any] | None = None):
        self.message = message or self.message
        self.message_th = message_th or self.message_th
        self.code = code or self.code
        self.details = details or {}
        super().__init__(self.message)


class ValidationFailed(AppError):
    status_code = 422
    code = "validation_failed"
    message = "Some information is missing or invalid."
    message_th = "ข้อมูลบางส่วนขาดหายหรือไม่ถูกต้อง"


class NotFound(AppError):
    status_code = 404
    code = "not_found"
    message = "The requested record was not found."
    message_th = "ไม่พบข้อมูลที่ต้องการ"


class Unauthorized(AppError):
    status_code = 401
    code = "unauthorized"
    message = "Please log in to continue."
    message_th = "กรุณาเข้าสู่ระบบเพื่อดำเนินการต่อ"


class SessionExpired(Unauthorized):
    code = "session_expired"
    message = "Your session has expired. Please log in again."
    message_th = "เซสชันหมดอายุแล้ว กรุณาเข้าสู่ระบบอีกครั้ง"


class Forbidden(AppError):
    status_code = 403
    code = "forbidden"
    message = "You do not have permission to do this."
    message_th = "คุณไม่มีสิทธิ์ดำเนินการนี้"


class Conflict(AppError):
    status_code = 409
    code = "conflict"
    message = "This action conflicts with an existing record."
    message_th = "การดำเนินการนี้ขัดแย้งกับข้อมูลที่มีอยู่"


class SlotUnavailable(Conflict):
    code = "slot_unavailable"
    message = "That appointment time is no longer available."
    message_th = "เวลานัดหมายนี้ไม่ว่างแล้ว"


class NotEligible(Conflict):
    code = "not_eligible"
    message = "This appointment cannot be changed."
    message_th = "ไม่สามารถเปลี่ยนแปลงการนัดหมายนี้ได้"
