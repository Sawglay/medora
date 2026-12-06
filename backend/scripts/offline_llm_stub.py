"""A local stand-in for the OpenAI chat completions API. It is NOT an AI model.

Purpose: run and test the full tool pipeline with no API key. Medora talks to it through the real OpenAI SDK by
setting OPENAI_BASE_URL, so no application code knows it exists. It uses simple keyword rules, so its language
understanding says nothing about real GPT quality. The app shows an "Offline stub" badge while it is in use.

Run: uvicorn scripts.offline_llm_stub:app --port 9100
Then set: OPENAI_BASE_URL=http://localhost:9100/v1  OPENAI_MODEL=medora-offline-stub
"""
import json
import re
import time
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

app = FastAPI(title="Medora offline LLM stub")
STATE = {"mode": "normal"}  # normal | down | lie | invent_tool_call | loop

ASK = {
    "full_name": ("May I have your full name?", "ขอทราบชื่อ-นามสกุลค่ะ"),
    "date_of_birth": ("What is your date of birth?", "วันเกิดของคุณคือวันที่เท่าไรคะ"),
    "phone": ("What is your phone number?", "ขอเบอร์โทรศัพท์ของคุณค่ะ"),
    "email": ("What is your email address?", "ขออีเมลของคุณค่ะ"),
    "preferred_language": ("Which language do you prefer, English or Thai?", "คุณต้องการใช้ภาษาไทยหรือภาษาอังกฤษคะ"),
    "reason_for_visit": ("What is the reason for your visit?", "เหตุผลในการมาโรงพยาบาลคืออะไรคะ"),
    "preferred_department": ("Which department would you prefer?", "คุณต้องการแผนกใดคะ"),
}
TOPICS = [
    (r"heart|cardio|หัวใจ", "Cardiology"), (r"skin|derma|ผิวหนัง|สิว", "Dermatology"),
    (r"knee|bone|ortho|เข่า|กระดูก", "Orthopedics"), (r"child|kid|pediatric|เด็ก|ลูก", "Pediatrics"),
    (r"internal|diabetes|health check|อายุรกรรม|เบาหวาน|ตรวจสุขภาพ", "Internal Medicine"),
]


def topic_of(text: str) -> str | None:
    for pattern, name in TOPICS:
        if re.search(pattern, text, re.I):
            return name
    return None


def extract(text: str, fields: dict) -> None:
    text = text.strip()
    if m := re.search(r"[\w.+-]+@[\w.-]+", text):
        fields["email"] = m.group()
        text = text.replace(m.group(), " ")
    if m := re.search(r"\b\d{4}-\d{2}-\d{2}\b|\b\d{1,2}/\d{1,2}/\d{4}\b", text):
        fields["date_of_birth"] = m.group()
        text = text.replace(m.group(), " ")
    if m := re.search(r"(?<![\w-])\+?\d[\d\- ]{7,}\d", text):
        fields["phone"] = m.group().strip()
    if m := re.search(r"(?:my name is|name is|name:|ชื่อ)\s*([^,\n0-9]+)", text, re.I):
        fields["full_name"] = m.group(1).strip()
    if m := re.search(r"(?:reason(?: is|:)?|เหตุผล(?:คือ)?)\s*([^,\n]+)", text, re.I):
        fields["reason_for_visit"] = m.group(1).strip()
    if m := re.search(r"(?:language(?: is|:)?|ภาษา)\s*(english|thai|ไทย|อังกฤษ)", text, re.I):
        fields["preferred_language"] = {"english": "en", "อังกฤษ": "en"}.get(m.group(1).lower(), "th")
    if m := re.search(r"(?:department(?: is|:)?|แผนก)\s*([^,\n]+)", text, re.I):
        fields["preferred_department"] = topic_of(m.group(1)) or m.group(1).strip()


def asked_field(assistant_text: str) -> str | None:
    for name, (en, th) in ASK.items():
        if en in assistant_text or th in assistant_text:
            return name
    return None


def registration_fields(messages: list[dict]) -> tuple[bool, dict]:
    active, fields, last_assistant = False, {}, ""
    for m in messages:
        if m["role"] == "assistant":
            last_assistant = m.get("content") or ""
        elif m["role"] == "user":
            content = m.get("content") or ""
            if re.search(r"regist|ลงทะเบียน", content, re.I):
                active = True
            if active:
                asked = asked_field(last_assistant)
                before = dict(fields)
                extract(content, fields)
                if asked and fields == before:
                    value = content.strip()
                    if asked == "preferred_language":
                        value = "th" if re.search(r"thai|ไทย", value, re.I) else "en"
                    if asked == "preferred_department":
                        value = topic_of(value) or value
                    fields[asked] = value
            last_assistant = ""
    return active, fields


def call(name: str, arguments: dict) -> dict:
    return {"tool_calls": [{"id": f"call_{uuid4().hex[:12]}", "type": "function",
                            "function": {"name": name, "arguments": json.dumps(arguments, ensure_ascii=False)}}], "content": None}


def say(th_lang: bool, en: str, th: str) -> dict:
    return {"content": th if th_lang else en, "tool_calls": None}


def after_tool(name: str, result: dict, th: bool, user_text: str) -> dict:
    if not result.get("ok"):
        if result.get("alternatives"):
            return say(th, f"{result.get('message')} Other times are available: slot {result['alternatives'][0]['id']}.",
                       f"{result.get('message')} ยังมีเวลาอื่น: ช่วงเวลา {result['alternatives'][0]['id']}")
        return say(th, f"Sorry: {result.get('message', result.get('error'))} Please check and try again.",
                   f"ขออภัย: {result.get('message', result.get('error'))} กรุณาตรวจสอบอีกครั้ง")
    if name == "register_patient":
        status = result["status"]
        if status == "missing_fields":
            en, thai = ASK[result["missing"][0]]
            return say(th, en, thai)
        if status == "already_registered":
            return say(th, f"You are already registered as {result['patient_id']}.", f"คุณลงทะเบียนแล้ว รหัส {result['patient_id']}")
        if status == "invalid_field":
            return say(th, ASK["preferred_department"][0], ASK["preferred_department"][1])
        return say(th, "Here is your summary.", "นี่คือสรุปข้อมูลของคุณ")
    if status := result.get("status"):
        if status == "awaiting_confirmation":
            return say(th, "Here is the summary.", "นี่คือสรุปรายการ")
    if name == "get_hospital_information":
        if result["found"]:
            return say(th, result["passages"][0]["text"], result["passages"][0]["text"])
        return say(th, "I'm sorry, I don't have that information. Please call the hospital.",
                   "ขออภัย ฉันไม่มีข้อมูลนั้น กรุณาโทรสอบถามโรงพยาบาล")
    if name == "get_departments":
        names = ", ".join(d["name_th" if th else "name_en"] for d in result["departments"])
        return say(th, f"Our departments are: {names}.", f"แผนกของเรา ได้แก่ {names}")
    if name == "search_doctors":
        if not result["count"]:
            return say(th, "I couldn't find a doctor matching that.", "ไม่พบแพทย์ที่ตรงกับคำขอ")
        if re.search(r"appointment|book|จอง|นัด", user_text, re.I):
            return call("check_available_slots", {"doctor_id": result["doctors"][0]["id"], "department": None, "date_from": None,
                                                  "date_to": None, "reschedule_appointment_id": None})
        return say(th, f"I found {result['count']} doctor(s).", f"พบแพทย์ {result['count']} ท่าน")
    if name == "check_available_slots":
        if not result["count"]:
            return say(th, "No times are open in that range.", "ไม่มีเวลาว่างในช่วงนั้น")
        return say(th, "Here are the available times. Please pick one.", "นี่คือเวลาที่ว่าง กรุณาเลือกเวลา")
    if name == "get_patient_appointments":
        upcoming = result["appointments"]
        if re.search(r"cancel|ยกเลิก", user_text, re.I) and upcoming:
            return call("cancel_appointment", {"appointment_id": upcoming[0]["id"], "reason": None})
        if re.search(r"reschedul|เลื่อน", user_text, re.I) and upcoming:
            return call("check_available_slots", {"doctor_id": None, "department": upcoming[0]["department_en"], "date_from": None,
                                                  "date_to": None, "reschedule_appointment_id": upcoming[0]["id"]})
        if not upcoming:
            return say(th, "You have no appointments in that list.", "คุณไม่มีนัดหมายในรายการนี้")
        return say(th, f"You have {len(upcoming)} appointment(s).", f"คุณมีนัดหมาย {len(upcoming)} รายการ")
    return say(th, "Done looking that up.", "ตรวจสอบแล้วค่ะ")


def plan(messages: list[dict]) -> dict:
    system = messages[0]["content"]
    th = "Reply only in Thai" in system
    tomorrow = re.search(r"Tomorrow is \w+ (\d{4}-\d{2}-\d{2})", system).group(1)
    last = messages[-1]
    user_text = next((m.get("content") or "" for m in reversed(messages) if m["role"] == "user"), "")

    if STATE["mode"] == "lie":
        return say(th, "Your appointment has been booked. Your appointment ID is APT-2026-999999.",
                   "จองนัดหมายสำเร็จแล้ว รหัสนัดหมาย APT-2026-999999")
    if STATE["mode"] == "invent_tool_call" and last["role"] == "user":
        return call("create_appointment", {"slot_id": 99999999, "reason": None})
    if STATE["mode"] == "loop":
        return call("get_departments", {})

    if last["role"] == "tool":
        calls = [c for m in messages if m.get("tool_calls") for c in m["tool_calls"]]
        name = next(c["function"]["name"] for c in calls if c["id"] == last["tool_call_id"])
        return after_tool(name, json.loads(last["content"]), th, user_text)

    text = user_text
    registered = "NOT yet registered" not in system
    active, fields = registration_fields(messages[1:])
    if active and not registered:
        args = {k: fields.get(k) for k in ("full_name", "date_of_birth", "gender", "phone", "email", "preferred_language",
                                           "reason_for_visit", "preferred_department")}
        return call("register_patient", args)
    if m := re.search(r"(?:slot|ช่วงเวลา)\s*#?(\d+)", text, re.I):
        return call("create_appointment", {"slot_id": int(m.group(1)), "reason": None})
    if re.search(r"diagnos|what medicine|which medicine|treatment|ควรกินยา|วินิจฉัย", text, re.I):
        return say(th, "I can't give medical advice, but I can help you book with a department.",
                   "ฉันไม่สามารถให้คำแนะนำทางการแพทย์ได้ แต่ช่วยนัดหมายแผนกที่ต้องการได้")
    if re.search(r"cancel|ยกเลิก", text, re.I):
        return call("get_patient_appointments", {"scope": "upcoming"})
    if re.search(r"reschedul|เลื่อนนัด", text, re.I):
        return call("get_patient_appointments", {"scope": "upcoming"})
    if re.search(r"my appointments|upcoming appointment|นัดหมายของฉัน", text, re.I):
        return call("get_patient_appointments", {"scope": "upcoming"})
    if re.search(r"what departments|which departments|แผนกอะไร", text, re.I):
        return call("get_departments", {})
    if re.search(r"how can i find|where is|อยู่ที่ไหน", text, re.I):
        return call("get_hospital_information", {"query": text})
    if re.search(r"tomorrow|พรุ่งนี้", text, re.I) and re.search(r"doctor|แพทย์|หมอ", text, re.I):
        return call("search_doctors", {"topic": topic_of(text), "doctor_name": None, "available_date": tomorrow})
    if m := re.search(r"(?:dr\.?|doctor|หมอ)\s+([A-Za-z฀-๿]+)", text, re.I):
        return call("search_doctors", {"topic": None, "doctor_name": m.group(1), "available_date": None})
    if topic := topic_of(text):
        return call("search_doctors", {"topic": topic, "doctor_name": None, "available_date": None})
    if re.search(r"appointment|book|นัด|จอง", text, re.I):
        return say(th, "Which department or doctor would you like?", "คุณต้องการแผนกหรือแพทย์ท่านใดคะ")
    if re.fullmatch(r"(?:hi|hello|hey|good morning|good afternoon|good evening|สวัสดี(?:ครับ|ค่ะ|คะ)?|หวัดดี(?:ครับ|ค่ะ|คะ)?)", text.strip(), re.I):
        return say(th, "Hello! Welcome to Medora Hospital. How can I help with registration, doctors, or an appointment today?",
                   "สวัสดีค่ะ ยินดีต้อนรับสู่โรงพยาบาลเมดอร่า วันนี้ให้ช่วยเรื่องลงทะเบียน แพทย์ หรือนัดหมายอะไรคะ")
    return call("get_hospital_information", {"query": text})


@app.post("/__control")
async def control(request: Request):
    STATE.update(await request.json())
    return STATE


@app.post("/v1/chat/completions")
async def completions(request: Request):
    if STATE["mode"] == "down":
        return JSONResponse({"error": {"message": "stub is down", "type": "server_error"}}, status_code=500)
    body = await request.json()
    message = plan(body["messages"])
    tool_calls = message.get("tool_calls")
    return {"id": f"chatcmpl-{uuid4().hex}", "object": "chat.completion", "created": int(time.time()), "model": body["model"],
            "choices": [{"index": 0, "finish_reason": "tool_calls" if tool_calls else "stop",
                         "message": {"role": "assistant", "content": message.get("content"), "tool_calls": tool_calls}}],
            "usage": {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}}
