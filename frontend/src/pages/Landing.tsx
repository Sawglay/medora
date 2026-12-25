import { Building2, CalendarCheck, MessageCircle, ShieldCheck } from "lucide-react";
import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { ChatInput } from "../components/ChatInput";
import { MedoraHome } from "../components/MedoraHome";
import { useAuth } from "../contexts/AuthContext";
import { useLang } from "../contexts/LangContext";
import { useApi } from "../hooks/useApi";
import { useChatVoice } from "../hooks/useChatVoice";
import { api } from "../services/api";
import { holdChatIntent, type ChatIntent } from "../services/chatIntent";
import type { Department } from "../types";
import Chat from "./patient/Chat";

export default function Landing() {
  const { t, pick, lang } = useLang();
  const { user, ready } = useAuth();
  const navigate = useNavigate();
  const [text, setText] = useState("");
  const [greeting, setGreeting] = useState(true);
  useEffect(() => {
    const timer = window.setTimeout(() => setGreeting(false), 1600);
    return () => window.clearTimeout(timer);
  }, []);
  const voice = useChatVoice(lang);
  function openChat(chatIntent: ChatIntent) {
    if (!ready) return;
    if (user) { navigate("/staff"); return; }
    navigate("/login", { state: { from: "/chat", chatIntentKey: holdChatIntent(chatIntent) } });
  }
  const { data: departments } = useApi(() => api<Department[]>("/departments"), []);
  const steps = [[t("how1"), t("how1b"), MessageCircle], [t("how2"), t("how2b"), ShieldCheck], [t("how3"), t("how3b"), CalendarCheck]] as const;
  if (user?.role === "patient") return <Chat home key={user.id} />;
  const state = voice.listening ? "listening" : greeting ? "greeting" : "idle";
  return <>
    <MedoraHome state={state}
      onChoose={(action) => openChat({ action })}
      composer={<ChatInput home value={text} onChange={setText} onSend={(message) => openChat({ message: message.trim() })} busy={!ready} voice={{ ...voice, canSpeak: false }} />} />
    <section className="bg-wash">
      <div className="mx-auto max-w-6xl px-4 py-10">
        <h2 className="text-2xl font-semibold">{t("howTitle")}</h2>
        <ol className="mt-5 grid gap-6 md:grid-cols-3">
          {steps.map(([title, body, Icon], i) => <li key={title} className="flex gap-3">
            <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-teal font-display font-semibold text-white" aria-hidden>{i + 1}</span>
            <div><h3 className="flex items-center gap-2 font-semibold"><Icon className="h-4 w-4 text-teal" aria-hidden />{title}</h3><p>{body}</p></div>
          </li>)}
        </ol>
      </div>
    </section>
    <section className="mx-auto grid max-w-6xl gap-8 px-4 py-10 lg:grid-cols-[2fr_1fr]">
      <div>
        <h2 className="text-2xl font-semibold">{t("deptTitle")}</h2>
        <ul className="mt-4 grid gap-x-8 sm:grid-cols-2">{departments?.map((d) => <li key={d.id} className="border-b border-line py-3">
          <div className="flex items-center gap-2 font-semibold text-ink"><Building2 className="h-4 w-4 text-blue" aria-hidden />{pick(d.name_en, d.name_th)}</div>
          <div className="text-sm">{pick(d.description_en, d.description_th)}</div>
          <div className="text-sm text-quiet">{pick(d.location_en, d.location_th)}</div>
        </li>)}</ul>
      </div>
      <aside className="self-start rounded-card bg-blue-soft p-5"><h2 className="text-lg font-semibold">{t("limitsTitle")}</h2><p className="mt-2 text-ink">{t("limitsBody")}</p></aside>
    </section>
  </>;
}

