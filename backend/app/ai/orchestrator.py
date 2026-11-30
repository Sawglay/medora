"""Conversation engine: language handling, the tool loop, confirmation gating and reply checks."""
import json
import logging
import re
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.ai import actions, llm, prompts, tools
from app.ai.text import THAI, is_affirmative, is_negative, mentions_emergency, t
from app.core.config import get_settings
from app.core.errors import AppError, SlotUnavailable
from app.models import Conversation, User
from app.schemas import presenters
from app.services import settings_service
from app.services.validation import validate_language

log = logging.getLogger("medora.ai")
CODE = re.compile(r"\b(?:APT-\d{4}-\d{4,}|MDR-\d{4,})\b")
SUCCESS_CLAIM = re.compile(
    r"\b(has|have) been (successfully )?(booked|scheduled|registered|cancell?ed|rescheduled)\b"
    r"|\b(is|are) (now |all )?(booked|registered|cancell?ed|rescheduled)\b|\bsuccessfully (booked|registered|cancell?ed|rescheduled)\b"
    r"|จอง(นัดหมาย)?(สำเร็จ|เรียบร้อย|ให้แล้ว)|ลงทะเบียน(สำเร็จ|เรียบร้อย)|ยกเลิก(นัดหมาย)?(สำเร็จ|เรียบร้อย)|เลื่อน(นัดหมาย)?(สำเร็จ|เรียบร้อย)", re.I)
READ_TOOLS_THAT_MAY_STATE_STATUS = {"get_patient_appointments"}
TOOL_DETAIL_TURNS = 6


def public_view(c: Conversation) -> dict:
    messages = [{"role": m["role"], "content": m.get("content") or "", "cards": m.get("cards", []), "at": m.get("at")}
                for m in c.transcript if m["role"] in ("user", "assistant") and (m.get("content") or m.get("cards"))]
    return {"session_id": c.session_id, "language": c.language, "messages": messages, "ai": llm.ai_status(),
            "pending_action": bool(c.pending_action)}


def purge_expired(db: Session) -> None:
    cutoff = datetime.now(UTC) - timedelta(hours=get_settings().conversation_retention_hours)
    db.execute(delete(Conversation).where(Conversation.updated_at < cutoff))
    db.commit()


def _now() -> str:
    return datetime.now(UTC).isoformat()


def _append(c: Conversation, **message) -> None:
    c.transcript = [*c.transcript, {**message, "at": _now()}]


def _reply(db: Session, c: Conversation, content: str, cards: list[dict] | None = None, status: str = "ok") -> dict:
    _append(c, role="assistant", content=content, cards=cards or [])
    c.updated_at = datetime.now(UTC)
    db.commit()
    return {"reply": {"role": "assistant", "content": content, "cards": cards or []}, "status": status, "ai": llm.ai_status(),
            "pending_action": bool(c.pending_action)}


def _llm_history(c: Conversation) -> list[dict]:
    """Keep the words of the conversation, and tool detail only for recent turns.

    A registration given one field at a time can span many turns, so older tool chatter is dropped first
    rather than the patient's own earlier answers.
    """
    user_turns = [i for i, m in enumerate(c.transcript) if m["role"] == "user"]
    detail_from = user_turns[-TOOL_DETAIL_TURNS] if len(user_turns) >= TOOL_DETAIL_TURNS else 0
    kept = [m for i, m in enumerate(c.transcript) if i >= detail_from or (m["role"] != "tool" and not m.get("tool_calls"))]
    window = kept[-get_settings().ai_history_messages:]
    # The API rejects a window that begins with a tool result or a dangling assistant tool call.
    while window and window[0]["role"] != "user":
        window = window[1:]
    allowed = ("role", "content", "tool_calls", "tool_call_id")
    return [{k: m[k] for k in allowed if k in m} for m in window]


def _success_card(result: dict) -> dict:
    return {"type": "success", "kind": result["kind"], "code": result["code"],
            "appointment": result.get("appointment"), "patient": result.get("patient")}


def _run_confirmed(db: Session, c: Conversation, user: User, pending: dict, ip: str | None) -> dict:
    """Execute the action and only then report success, from the committed record."""
    lang = c.language
    # Spend the pending action first, so a second "yes" cannot start a second execution.
    c.pending_action = None
    db.commit()
    try:
        result = actions.execute(db, c, user, pending, ip)
    except SlotUnavailable as exc:
        db.rollback()
        alternatives = exc.details.get("alternatives", [])
        cards = [{"type": "slots", "items": alternatives}] if alternatives else []
        return _reply(db, c, t("slot_gone", lang), cards, status="slot_unavailable")
    except AppError as exc:
        db.rollback()
        reason = exc.message_th if lang == "th" else exc.message
        return _reply(db, c, t("action_failed", lang, reason=reason), status=exc.code)
    db.refresh(user)
    message_key = {"book": "booked", "register": "registered", "cancel": "cancelled", "reschedule": "rescheduled"}[result["kind"]]
    return _reply(db, c, t(message_key, lang, code=result["code"]), [_success_card(result)], status="completed")


def _guard(reply: str, ctx: tools.ToolContext, c: Conversation, tool_names: set[str], tool_text: str) -> tuple[str, bool]:
    """Stop the model from stating outcomes or IDs that no system record supports."""
    known = tool_text + json.dumps(c.transcript, ensure_ascii=False)
    if ctx.user.patient:
        known += ctx.user.patient.patient_code
    invented_code = any(code not in known for code in CODE.findall(reply))
    claims_success = bool(SUCCESS_CLAIM.search(reply)) and not (tool_names & READ_TOOLS_THAT_MAY_STATE_STATUS)
    if invented_code or claims_success:
        log.warning("reply replaced: unverified outcome (code=%s claim=%s)", invented_code, claims_success)
        key = "pending_reminder" if c.pending_action else "unverified_claim"
        return t(key, ctx.language), True
    return reply, False


def _run_model(db: Session, c: Conversation, user: User, ip: str | None, leading_cards: list[dict]) -> dict:
    s = get_settings()
    lang = c.language
    hospital = settings_service.get_all(db)["hospital_name"]
    ctx = tools.ToolContext(db=db, user=user, conversation=c, language=lang, ip=ip, cards=list(leading_cards))
    system = {"role": "system", "content": prompts.system_prompt(hospital, user, lang)}
    tool_names: set[str] = set()
    tool_text = ""
    try:
        for _ in range(s.ai_max_tool_rounds):
            message = llm.complete([system, *_llm_history(c)], tools.TOOL_SCHEMAS)
            if not message.tool_calls:
                reply, _replaced = _guard((message.content or "").strip() or t("max_rounds", lang), ctx, c, tool_names, tool_text)
                if c.pending_action and t("confirm_prompt", lang) not in reply and any(x["type"] == "confirmation" for x in ctx.cards):
                    reply = f"{reply}\n\n{t('confirm_prompt', lang)}"
                return _reply(db, c, reply, ctx.cards)
            _append(c, role="assistant", content=message.content or "", tool_calls=[
                {"id": call.id, "type": "function", "function": {"name": call.function.name, "arguments": call.function.arguments}}
                for call in message.tool_calls])
            for call in message.tool_calls:
                result = tools.execute(ctx, call.function.name, call.function.arguments)
                tool_names.add(call.function.name)
                payload = json.dumps(result, ensure_ascii=False, default=str)
                tool_text += payload
                _append(c, role="tool", tool_call_id=call.id, content=payload)
            db.flush()
        return _reply(db, c, t("max_rounds", lang), ctx.cards, status="incomplete")
    except llm.LLMUnavailable as exc:
        key = "ai_not_configured" if exc.reason == "not_configured" else "ai_unavailable"
        return _reply(db, c, t(key, lang), [*leading_cards, {"type": "ai_unavailable", "reason": exc.reason}], status="ai_unavailable")


def handle_message(db: Session, c: Conversation, user: User, text: str, language: str | None, ip: str | None) -> dict:
    if language:
        c.language = validate_language(language)
    if THAI.search(text):
        c.language = "th"
    lang = c.language
    _append(c, role="user", content=text.strip())

    if not settings_service.get_value(db, "chatbot_enabled"):
        return _reply(db, c, t("chat_disabled", lang), status="disabled")

    pending = c.pending_action
    if pending and actions.is_expired(pending):
        c.pending_action = pending = None
    if pending and is_affirmative(text):
        return _run_confirmed(db, c, user, pending, ip)
    if pending and is_negative(text):
        c.pending_action = None
        return _reply(db, c, t("discarded", lang))

    cards = [{"type": "emergency_notice", "text": t("emergency", lang)}] if mentions_emergency(text) else []
    return _run_model(db, c, user, ip, cards)


def handle_decision(db: Session, c: Conversation, user: User, token: str, decision: str, ip: str | None) -> dict:
    lang = c.language
    pending = c.pending_action
    if not pending or pending["token"] != token or actions.is_expired(pending):
        # A double click: the first press already completed the action. Report that record again.
        if pending is None and decision == "confirm":
            for message in reversed(c.transcript):
                for card in message.get("cards", []):
                    if card["type"] == "success":
                        return {"reply": {"role": "assistant", "content": message["content"], "cards": message["cards"]},
                                "status": "completed", "ai": llm.ai_status(), "pending_action": False, "duplicate": True}
                if message["role"] == "user":
                    break
        return {"reply": {"role": "assistant", "content": t("nothing_pending", lang), "cards": []}, "status": "expired",
                "ai": llm.ai_status(), "pending_action": bool(c.pending_action)}
    label = {"th": "ยืนยัน" if decision == "confirm" else "ยังไม่ยืนยัน"}.get(lang, "Confirm" if decision == "confirm" else "Not now")
    _append(c, role="user", content=label)
    if decision == "confirm":
        return _run_confirmed(db, c, user, pending, ip)
    c.pending_action = None
    return _reply(db, c, t("discarded", lang))


def handle_slot_selection(db: Session, c: Conversation, user: User, slot_id: int, reschedule_id: int | None, ip: str | None) -> dict:
    """A tap on a slot card. The backend prepares the summary directly, so this works even if the AI is down."""
    lang = c.language
    ctx = tools.ToolContext(db=db, user=user, conversation=c, language=lang, ip=ip)
    slot = db.get(tools.AppointmentSlot, slot_id)
    if slot:
        info = presenters.slot(slot)
        _append(c, role="user", content=t("select_slot", lang, time=info["time"], date=info["date"]))
    name = "reschedule_appointment" if reschedule_id else "create_appointment"
    arguments = {"appointment_id": reschedule_id, "new_slot_id": slot_id} if reschedule_id else {"slot_id": slot_id}
    result = tools.execute(ctx, name, json.dumps(arguments))
    if result.get("ok"):
        return _reply(db, c, t("confirm_prompt", lang), ctx.cards)
    alternatives = _full_alternatives(db, slot)
    cards = [{"type": "slots", "items": alternatives, "reschedule_appointment_id": reschedule_id}] if alternatives else []
    return _reply(db, c, result.get("message") or t("slot_gone", lang), cards, status=result.get("error", "failed"))


def _full_alternatives(db: Session, slot) -> list[dict]:
    from app.repositories.slots import alternatives_for
    return [presenters.slot(s) for s in alternatives_for(db, slot)] if slot else []
