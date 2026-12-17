import { Mic, SendHorizontal, Square, Volume2, VolumeX } from "lucide-react";
import type { Ref } from "react";
import { useLang } from "../contexts/LangContext";
import type { useChatVoice } from "../hooks/useChatVoice";

export function ChatInput({ inputRef, value, onChange, onSend, busy, disabled, voice, home }: {
  inputRef?: Ref<HTMLTextAreaElement>;
  value: string;
  onChange: (text: string) => void;
  onSend: (message: string) => void;
  busy?: boolean;
  disabled?: boolean;
  voice?: ReturnType<typeof useChatVoice>;
  home?: boolean;
}) {
  const { lang, t } = useLang();
  const th = lang === "th";
  const micLabel = voice?.micActive ? (th ? "หยุดไมโครโฟน" : "Stop microphone") : (th ? "ใช้ไมโครโฟน" : "Use microphone");
  const audioLabel = th ? "อ่านคำตอบออกเสียง" : "Read replies aloud";
  const submit = () => { if (!busy && value.trim()) onSend(value); };
  return <div className="medora-input-wrap">
    <form className={`medora-input ${home ? "medora-input-home" : ""}`} onSubmit={(event) => { event.preventDefault(); submit(); }}>
      <label className="sr-only" htmlFor="chat-input">{t("typeMessage")}</label>
      <textarea ref={inputRef} id="chat-input" rows={home ? 2 : 1} maxLength={2000} value={value} disabled={disabled} placeholder={th ? "ถามเมโดร่าได้เลย..." : "Ask Medora anything..."}
        onChange={(event) => { voice?.stopSpeaking(); onChange(event.target.value); }}
        onKeyDown={(event) => {
          if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) { event.preventDefault(); submit(); }
        }} />
      <div className="medora-input-buttons">
        {voice?.canSpeak && <button type="button" title={audioLabel} aria-label={audioLabel} aria-pressed={voice.readAloud} onClick={voice.toggleReadAloud}>{voice.readAloud ? <Volume2 size={18} /> : <VolumeX size={18} />}</button>}
        {voice?.canListen && <button type="button" title={micLabel} aria-label={micLabel} aria-pressed={voice.micActive} disabled={busy} onClick={() => voice.toggleMic(onSend)}>{voice.micActive ? <Square size={16} /> : <Mic size={19} />}</button>}
        <button type="submit" className="medora-send" title={t("send")} aria-label={t("send")} disabled={!value.trim() || busy}><SendHorizontal size={19} /></button>
      </div>
    </form>
    {voice?.voiceError && <p className="medora-input-status" role="status">{th ? "ใช้ไมโครโฟนไม่ได้ในขณะนี้ คุณยังพิมพ์ข้อความได้" : "The microphone couldn’t capture your message. You can still type."}</p>}
    {voice?.listening && <p className="medora-input-status" role="status">{th ? "กำลังฟัง…" : "Listening…"}</p>}
  </div>;
}
