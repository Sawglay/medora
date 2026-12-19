import { RotateCcw, TriangleAlert, UserRound } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { AnimatedMedora, type MedoraState } from "../../components/AnimatedMedora";
import { ChatCardView } from "../../components/ChatCards";
import { ChatInput } from "../../components/ChatInput";
import { GuidedChat, QuickActions, type GuidedAction } from "../../components/GuidedChat";
import { MedoraHome } from "../../components/MedoraHome";
import { Button, Failure, Loading, Note } from "../../components/ui";
import { useAuth } from "../../contexts/AuthContext";
import { useLang } from "../../contexts/LangContext";
import { useChatVoice } from "../../hooks/useChatVoice";
import { api } from "../../services/api";
import { takeChatIntent } from "../../services/chatIntent";
import type { AiStatus, ChatMessage as Message, ChatResponse, ChatSession, Slot } from "../../types";

function ChatMessage({ message, actions }: { message: Message; actions: React.ComponentProps<typeof ChatCardView>["actions"] }) {
  const patient = message.role === "user";
  return <article className={patient ? "medora-message medora-message-patient" : "medora-message"}>
    {message.content && <div className="medora-bubble-row">
      {patient ? <span className="user-avatar"><UserRound size={16} aria-hidden /></span> : <AnimatedMedora compact />}
      <p>{message.content}</p>
    </div>}
    {message.cards.map((card, index) => <ChatCardView key={index} card={card} actions={actions} />)}
  </article>;
}

export default function Chat({ home = false }: { home?: boolean }) {
  const { t, lang, err } = useLang();
  const { refresh, user } = useAuth();
  const location = useLocation();
  const navigate = useNavigate();
  const intentKey = useRef((location.state as { chatIntentKey?: string } | null)?.chatIntentKey);
  const [session, setSession] = useState<ChatSession | null>(null);
  const [messages, setMessages] = useState<Message[]>([]);
  const [ai, setAi] = useState<AiStatus | null>(null);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [resetting, setResetting] = useState(false);
  const [failure, setFailure] = useState<unknown>(null);
  const [sendError, setSendError] = useState<string | null>(null);
  const [outcome, setOutcome] = useState<"success" | "error" | null>(null);
  const [greeting, setGreeting] = useState(true);
  const [active, setActive] = useState(false);
  const [guidedAction, setGuidedAction] = useState<GuidedAction | null>(null);
  const requestLocked = useRef(false);
  const end = useRef<HTMLDivElement>(null);
  const input = useRef<HTMLTextAreaElement>(null);
  const voice = useChatVoice(lang);

  function adopt(next: ChatSession) {
    setSession(next);
    setMessages(next.messages);
    setAi(next.ai);
  }

  async function start() {
    if (requestLocked.current) return;
    requestLocked.current = true;
    setResetting(true);
    setFailure(null);
    setSendError(null);
    setOutcome(null);
    voice.stopListening();
    voice.stopSpeaking();
    try {
      adopt(await api<ChatSession>("/chat/sessions", { body: { language: lang } }));
      setActive(false);
      setGuidedAction(null);
      setText("");
      setGreeting(true);
    } catch (error) {
      if (session) setSendError(err(error));
      else setFailure(error);
      setOutcome("error");
    } finally {
      requestLocked.current = false;
      setResetting(false);
    }
  }

  useEffect(() => {
    let mounted = true;
    api<ChatSession | null>("/chat/sessions/latest").then((latest) => {
      if (!mounted) return;
      if (latest) adopt(latest);
      else void start();
    }).catch((error) => { if (mounted) setFailure(error); });
    return () => { mounted = false; };
    // A language change applies to the next message or new session.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    if (!greeting) return;
    const timer = window.setTimeout(() => setGreeting(false), 1600);
    return () => window.clearTimeout(timer);
  }, [greeting]);

  useEffect(() => {
    if (outcome !== "success" || voice.speaking) return;
    const timer = window.setTimeout(() => setOutcome(null), 1800);
    return () => window.clearTimeout(timer);
  }, [outcome, voice.speaking]);

  const isConversation = active || (!home && messages.length > 0);
  useEffect(() => {
    if (isConversation) end.current?.scrollIntoView?.({ block: "nearest" });
  }, [isConversation, messages, busy, guidedAction]);

  async function run(show: string, call: () => Promise<ChatResponse>, restoreDraft?: string) {
    if (requestLocked.current || !session) return;
    requestLocked.current = true;
    voice.stopListening();
    voice.stopSpeaking();
    setActive(true);
    setGuidedAction(null);
    setOutcome(null);
    setSendError(null);
    setBusy(true);
    setMessages((current) => [...current, { role: "user", content: show, cards: [] }]);
    try {
      const result = await call();
      setMessages((current) => [...current, result.reply]);
      setAi(result.ai);
      const cards = result.reply.cards;
      if (cards.some((card) => card.type === "success" && card.kind === "book" && card.appointment)) setOutcome("success");
      if (result.status !== "ok" && result.status !== "completed") setOutcome("error");
      voice.speak(result.reply.content);
      if (cards.some((card) => card.type === "success")) void refresh().catch(() => undefined);
    } catch (error) {
      setSendError(err(error));
      setOutcome("error");
      setMessages((current) => current.slice(0, -1));
      if (restoreDraft) setText((draft) => draft || restoreDraft);
    } finally {
      requestLocked.current = false;
      setBusy(false);
    }
  }

  const path = (suffix: string) => `/chat/sessions/${session?.session_id}${suffix}`;
  function send(message: string) {
    const value = message.trim();
    if (!value || requestLocked.current || !session) return;
    setText("");
    void run(value, () => api<ChatResponse>(path("/messages"), { body: { message: value, language: lang } }), value);
  }

  function choose(action: GuidedAction) {
    if (requestLocked.current || !session) return;
    voice.stopListening();
    voice.stopSpeaking();
    setOutcome(null);
    setSendError(null);
    setActive(true);
    setGuidedAction(action);
  }

  useEffect(() => {
    if (!session || resetting || !intentKey.current) return;
    const next = takeChatIntent(intentKey.current);
    intentKey.current = undefined;
    navigate(location.pathname, { replace: true, state: null });
    if (!next) return;
    if ("message" in next) send(next.message);
    else choose(next.action);
    // The pending action is consumed once, after a session has been restored.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [session, resetting]);

  const onSlot = (slot: Slot, rescheduleId?: number | null) => {
    void run(`${slot.date} ${slot.time}`, () => api<ChatResponse>(path("/select-slot"), { body: { slot_id: slot.id, reschedule_appointment_id: rescheduleId ?? null } }));
  };
  const onDecide = (token: string, decision: "confirm" | "reject") => {
    void run(decision === "confirm" ? t("confirm") : t("notNow"), () => api<ChatResponse>(path("/decision"), { body: { token, decision } }));
  };

  const state: MedoraState = voice.listening ? "listening" : busy ? "thinking" : voice.speaking ? "speaking"
    : outcome ?? (failure ? "error" : !isConversation && greeting ? "greeting" : "idle");
  const status = <>
    {ai?.mode === "offline_stub" && <Note kind="info">{t("stubBadge")}</Note>}
    {ai?.state === "not_configured" && <Note><TriangleAlert size={16} className="mr-1 inline" aria-hidden />{t("aiMissing")}</Note>}
    {Boolean(failure) && <Failure error={failure} onRetry={() => void start()} />}
    {!session && !failure && <Loading />}
    {sendError && <Note>{sendError}</Note>}
  </>;
  const composer = <ChatInput inputRef={input} value={text} onChange={setText} onSend={send} busy={busy || resetting || !session} disabled={!session || resetting} voice={voice} home={!isConversation} />;
  if (!isConversation) return <MedoraHome state={state} onChoose={choose} status={status} composer={<>
    {composer}
    {home && messages.length > 0 && <button className="medora-resume" type="button" onClick={() => setActive(true)}>{lang === "th" ? "สนทนาต่อ" : "Resume conversation"}</button>}
  </>} />;

  const suggestions = user?.patient ? [t("s1"), t("s2"), t("s4"), t("s5"), t("s6")] : [t("chatStartRegister"), t("s2"), t("s5")];
  return <section className="medora-conversation">
    <header className="medora-thread-header">
      <AnimatedMedora compact state={state} />
      <div><h1>{t("chatTitle")}</h1><p>{ai?.state === "configured" ? t("chatOnline") : t("chatNeedsSetup")}</p></div>
      <Button small variant="secondary" disabled={busy || resetting} onClick={() => void start()}><RotateCcw size={16} aria-hidden />{t("newChat")}</Button>
    </header>
    <div className="medora-thread" aria-label={t("chatTitle")}>
      <details className="medora-thread-actions">
        <summary>{t("chatChooseHelp")}</summary>
        <QuickActions onChoose={choose} />
      </details>
      <div className="medora-messages" role="log" aria-label={t("chatTitle")}>
        {messages.map((message, index) => <ChatMessage key={`${session?.session_id}-${index}`} message={message}
          actions={{ onSlot, onDecide, onMessage: send, live: index === messages.length - 1, busy: busy || resetting }} />)}
      </div>
      {guidedAction && <GuidedChat key={guidedAction} action={guidedAction} patient={user?.patient} onClose={() => setGuidedAction(null)} onSlot={onSlot} onAsk={send} />}
      {busy && <div className="typing medora-typing" role="status"><span /><span /><span />{t("chatTyping")}</div>}
      <div ref={end} />
    </div>
    <div className="medora-thread-bottom">
      {status}
      {!busy && !guidedAction && <div className="medora-suggestions">{suggestions.map((suggestion) => <button key={suggestion} type="button" onClick={() => send(suggestion)} className="composer-suggestion">{suggestion}</button>)}</div>}
      {composer}
    </div>
  </section>;
}

