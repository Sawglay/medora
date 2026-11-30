"""Fixed wording for messages the backend produces itself.

Outcomes (booked, cancelled, failed) are reported with these templates rather than model text,
so a success message can only appear after the transaction has really committed.
"""
import re

THAI = re.compile(r"[฀-๿]")

_T = {
    "ai_unavailable": ("I can't reach the AI service right now, so nothing was processed for that message. Please try again in a moment; registration and booking are completed here in the chat.",
                       "ขณะนี้ไม่สามารถเชื่อมต่อบริการ AI ได้ จึงยังไม่มีการดำเนินการใดๆ จากข้อความนี้ กรุณาลองใหม่อีกสักครู่ การลงทะเบียนและการจองจะดำเนินการในแชตนี้"),
    "ai_not_configured": ("The AI assistant isn't set up on this server (no OpenAI API key), so I can't process messages yet. When it is available, registration and booking happen here in the chat.",
                          "เซิร์ฟเวอร์นี้ยังไม่ได้ตั้งค่าผู้ช่วย AI (ไม่มี OpenAI API key) จึงยังประมวลผลข้อความไม่ได้ เมื่อพร้อมใช้งาน การลงทะเบียนและการจองจะทำในแชตนี้"),
    "chat_disabled": ("The chat assistant has been turned off by the hospital. Please contact hospital staff for help.",
                      "โรงพยาบาลปิดการใช้งานผู้ช่วยแชตชั่วคราว กรุณาติดต่อเจ้าหน้าที่โรงพยาบาลเพื่อขอความช่วยเหลือ"),
    "confirm_prompt": ("Please check the details above. Reply \"yes\" or press Confirm to save, or tell me what to change.",
                       "กรุณาตรวจสอบรายละเอียดด้านบน ตอบว่า \"ยืนยัน\" หรือกดปุ่มยืนยันเพื่อบันทึก หรือบอกสิ่งที่ต้องการแก้ไข"),
    "discarded": ("No problem, nothing was saved. What would you like to change?",
                  "ได้เลย ยังไม่มีการบันทึกข้อมูล ต้องการเปลี่ยนแปลงอะไรคะ"),
    "booked": ("Your appointment is booked. Your appointment ID is {code}.", "จองนัดหมายสำเร็จแล้ว รหัสนัดหมายของคุณคือ {code}"),
    "registered": ("Your registration is complete. Your patient ID is {code}.", "ลงทะเบียนสำเร็จแล้ว รหัสผู้ป่วยของคุณคือ {code}"),
    "cancelled": ("Appointment {code} has been cancelled, and the time is open for others again.", "ยกเลิกนัดหมาย {code} เรียบร้อยแล้ว"),
    "rescheduled": ("Appointment {code} has been moved to the new time.", "เลื่อนนัดหมาย {code} เป็นเวลาใหม่เรียบร้อยแล้ว"),
    "action_failed": ("That couldn't be completed: {reason}", "ไม่สามารถดำเนินการได้: {reason}"),
    "slot_gone": ("That time has just been taken, so nothing was booked. Here are other available times.",
                  "เวลานี้เพิ่งถูกจองไป จึงยังไม่มีการจอง นี่คือเวลาอื่นที่ยังว่าง"),
    "nothing_pending": ("That request has expired, so nothing was saved. Please choose again.", "คำขอนี้หมดอายุแล้ว จึงยังไม่มีการบันทึก กรุณาเลือกใหม่อีกครั้ง"),
    "pending_reminder": ("I haven't saved anything yet. Please use Confirm on the summary card to finish.", "ยังไม่มีการบันทึกข้อมูล กรุณากดยืนยันที่การ์ดสรุปเพื่อดำเนินการให้เสร็จ"),
    "unverified_claim": ("I need to correct myself: nothing has been saved yet. Please choose a time, then confirm on the summary card.",
                         "ขออภัย ขอแก้ไขข้อความ: ยังไม่มีการบันทึกข้อมูล กรุณาเลือกเวลาแล้วกดยืนยันที่การ์ดสรุป"),
    "emergency": ("If this may be an emergency, please call 1669 or go to the nearest emergency department now. I can only help with registration and appointments, and I can't assess symptoms.",
                  "หากเป็นเหตุฉุกเฉิน กรุณาโทร 1669 หรือไปห้องฉุกเฉินที่ใกล้ที่สุดทันที ผู้ช่วยนี้ช่วยได้เฉพาะการลงทะเบียนและการนัดหมาย และไม่สามารถประเมินอาการได้"),
    "select_slot": ("I'd like the {time} slot on {date}.", "ขอเลือกเวลา {time} วันที่ {date}"),
    "max_rounds": ("I wasn't able to finish that. Nothing new was saved. Could you try rephrasing?", "ไม่สามารถดำเนินการให้เสร็จได้ และยังไม่มีการบันทึกใหม่ ช่วยลองพิมพ์อีกครั้งได้ไหมคะ"),
}


def t(key: str, lang: str, **kwargs) -> str:
    text = _T[key][1 if lang == "th" else 0]
    return text.format(**kwargs) if kwargs else text


_YES = re.compile(r"^(yes|yep|yeah|y|confirm|confirmed|ok|okay|correct|sure|that'?s (right|correct)|yes,? (please|confirm|that'?s (right|correct)|book it)|please (confirm|book it)|go ahead|book it"
                  r"|ใช่|ใช่ครับ|ใช่ค่ะ|ใช่คะ|ยืนยัน|ยืนยันครับ|ยืนยันค่ะ|ตกลง|ตกลงครับ|ตกลงค่ะ|ถูกต้อง|ถูกต้องครับ|ถูกต้องค่ะ|โอเค|ได้เลย|ครับ|ค่ะ|จองเลย|จองเลยครับ|จองเลยค่ะ)$", re.I)
_NO = re.compile(r"^(no|nope|n|cancel( (it|that))?|don'?t|stop|never ?mind|ไม่|ไม่ครับ|ไม่ค่ะ|ไม่ใช่|ยกเลิก|ยังก่อน|ไม่เอา)$", re.I)
_EMERGENCY = re.compile(r"chest pain|can'?t breathe|cannot breathe|difficulty breathing|severe bleeding|heavy bleeding|unconscious|heart attack|stroke|overdose|suicid|kill myself"
                        r"|เจ็บหน้าอก|หายใจไม่ออก|หายใจไม่ได้|เลือดออกมาก|หมดสติ|หัวใจวาย|โรคหลอดเลือดสมอง|อยากตาย|ฆ่าตัวตาย|กินยาเกินขนาด", re.I)


def _plain(message: str) -> str:
    return message.strip().rstrip(".!?… ").strip()


def is_affirmative(message: str) -> bool:
    return bool(_YES.fullmatch(_plain(message)))


def is_negative(message: str) -> bool:
    return bool(_NO.fullmatch(_plain(message)))


def mentions_emergency(message: str) -> bool:
    return bool(_EMERGENCY.search(message))


