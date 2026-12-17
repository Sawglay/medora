import { AlertTriangle, BookOpen, CalendarClock, Hospital, Stethoscope } from "lucide-react";
import { useLang } from "../contexts/LangContext";
import type { ChatCard, DepartmentCardItem, DoctorCardItem, Slot } from "../types";
import { fromAppointment, Slip } from "./Slip";
import { Button, StatusBadge } from "./ui";

interface Actions {
  onSlot: (slot: Slot, rescheduleId?: number | null) => void;
  onDecide: (token: string, decision: "confirm" | "reject") => void;
  onMessage: (message: string) => void;
  live: boolean;
  busy: boolean;
}

export function SlotGrid({ slots, onPick, disabled, selectedSlotId }: { slots: Slot[]; onPick: (s: Slot) => void; disabled?: boolean; selectedSlotId?: number | null }) {
  const { date, pick } = useLang();
  const groups = new Map<string, Slot[]>();
  slots.forEach((s) => { const k = `${s.date}|${s.doctor_id}`; groups.set(k, [...(groups.get(k) ?? []), s]); });
  return <div className="space-y-3">{[...groups.values()].map((items) => <div key={items[0].id}>
    <div className="text-sm"><span className="font-semibold text-ink">{date(items[0].date)}</span> <span className="text-quiet">{pick(items[0].doctor_name, items[0].doctor_name_th)}</span></div>
    <div className="mt-1 flex flex-wrap gap-2">{items.map((s) => <button key={s.id} type="button" disabled={disabled} onClick={() => onPick(s)}
      aria-label={`${date(s.date)} ${s.time}, ${pick(s.doctor_name, s.doctor_name_th)}`}
      aria-pressed={selectedSlotId === s.id}
      className={`min-h-[40px] rounded-lg border px-3 font-medium tnum transition-all disabled:opacity-50 ${selectedSlotId === s.id ? "border-teal bg-teal text-white shadow-sm" : "border-teal/40 bg-white text-teal-deep hover:bg-teal-soft hover:-translate-y-0.5"}`}>{s.time}</button>)}</div>
  </div>)}</div>;
}

function DoctorSelectionCard({ d, onPick, disabled }: { d: DoctorCardItem; onPick: (s: Slot) => void; disabled: boolean }) {
  const { t, pick, date } = useLang();
  return <div className="rounded-xl border border-line bg-white p-3">
    <div className="flex items-start gap-3">
      <span className="rounded-lg bg-blue-soft p-2 text-blue"><Stethoscope className="h-5 w-5" aria-hidden /></span>
      <div className="min-w-0">
        <div className="font-display font-semibold text-ink">{pick(d.full_name, d.full_name_th)}</div>
        <div className="text-sm">{pick(d.department_en, d.department_th)}</div>
        <div className="text-sm text-quiet">{(pick(d.specializations_en.join(", "), d.specializations_th.join(", ")))}</div>
        {pick(d.profile_en ?? "", d.profile_th ?? "") && <div className="mt-1 text-xs text-quiet">{pick(d.profile_en ?? "", d.profile_th ?? "")}</div>}
      </div>
    </div>
    {d.next_slots.length ? <div className="mt-2">
      <div className="text-sm text-quiet">{t("nextOpen")}: {d.available_dates.slice(0, 3).map((x) => date(x, { day: "numeric", month: "short" })).join(", ")}</div>
      <div className="mt-1 flex flex-wrap gap-2">{d.next_slots.map((s) => <button key={s.id} type="button" disabled={disabled} onClick={() => onPick(s)}
        className="min-h-[36px] rounded-lg border border-teal/40 px-2 text-sm font-medium text-teal-deep tnum hover:bg-teal-soft disabled:opacity-50">{date(s.date, { day: "numeric", month: "short" })} {s.time}</button>)}</div>
    </div> : <div className="mt-2 text-sm text-quiet">{t("noTimes")}</div>}
  </div>;
}

function DepartmentCard({ item, onPick, disabled }: { item: DepartmentCardItem; onPick: () => void; disabled: boolean }) {
  const { pick } = useLang();
  return <button type="button" disabled={disabled} onClick={onPick} className="flex w-full gap-3 rounded-xl border border-line bg-white p-3 text-left transition hover:border-teal/50 hover:bg-teal-soft disabled:opacity-50">
    <span className="rounded-lg bg-teal-soft p-2 text-teal"><Hospital className="h-5 w-5" aria-hidden /></span>
    <span className="min-w-0"><strong className="block font-display text-ink">{pick(item.name_en, item.name_th)}</strong>
      {pick(item.description_en ?? "", item.description_th ?? "") && <small className="mt-0.5 block text-body">{pick(item.description_en ?? "", item.description_th ?? "")}</small>}
      {item.services.length > 0 && <small className="mt-1 block text-quiet">{item.services.join(" · ")}</small>}
    </span>
  </button>;
}

function Rows({ rows }: { rows: [string, string | null | undefined][] }) {
  return <dl className="divide-y divide-line text-sm">{rows.filter(([, v]) => v).map(([k, v]) => <div key={k} className="grid grid-cols-[120px_1fr] gap-2 py-1.5 sm:grid-cols-[150px_1fr]"><dt className="text-quiet">{k}</dt><dd className="break-words font-medium text-ink">{v}</dd></div>)}</dl>;
}

function AppointmentSummaryCard({ card, actions }: { card: Extract<ChatCard, { type: "confirmation" }>; actions: Actions }) {
  const { t, pick, date } = useLang();
  const s = card.summary;
  const titles = { register: "sumRegister", book: "sumBook", cancel: "sumCancel", reschedule: "sumReschedule" } as const;
  const doctor = pick(s.doctor_name, s.doctor_name_th);
  const department = pick(s.department_en, s.department_th);
  const rows: [string, string | null | undefined][] = card.kind === "register"
    ? [[t("fullName"), s.full_name], [t("dob"), s.date_of_birth && date(s.date_of_birth)], [t("phone"), s.phone], [t("email"), s.email],
       [t("prefLang"), s.preferred_language === "th" ? t("thai") : t("english")], [t("reason"), s.reason_for_visit], [t("prefDept"), department]]
    : [[t("patient"), s.patient_name && `${s.patient_name} (${s.patient_code ?? ""})`], ...(card.kind === "cancel" ? [[t("appointmentId"), s.appointment_code] as [string, string | null]] : []),
       [t("doctor"), doctor], [t("department"), department], ...(card.kind === "reschedule" ? [[t("fromLabel"), s.old_date && `${date(s.old_date)} ${s.old_time}`] as [string, string | null]] : []),
       [card.kind === "reschedule" ? t("toLabel") : t("date"), s.date && `${date(s.date)} ${s.time}`]];
  return <div className="rounded-xl border-2 border-blue/30 bg-white p-4" data-testid="confirmation-card">
    <h3 className="mb-2 font-semibold">{t(titles[card.kind])}</h3>
    <Rows rows={rows} />
    {actions.live && <div className="mt-3 flex flex-wrap gap-2">
      <Button busy={actions.busy} onClick={() => actions.onDecide(card.token, "confirm")}>{t("confirm")}</Button>
      <Button variant="secondary" disabled={actions.busy} onClick={() => actions.onDecide(card.token, "reject")}>{t("notNow")}</Button>
    </div>}
  </div>;
}

export function ChatCardView({ card, actions }: { card: ChatCard; actions: Actions }) {
  const { t, pick, date } = useLang();
  const disabled = !actions.live || actions.busy;
  switch (card.type) {
    case "departments":
      return <div className="grid gap-2 sm:grid-cols-2">{card.items.map((item) => <DepartmentCard key={item.id} item={item} disabled={disabled}
        onPick={() => actions.onMessage(`I would like to visit ${item.name_en}.`)} />)}</div>;
    case "doctors":
      return <div className="grid gap-2 sm:grid-cols-2">{card.items.map((d) => <DoctorSelectionCard key={d.id} d={d} disabled={disabled} onPick={(s) => actions.onSlot(s)} />)}</div>;
    case "slots":
      return <div className="rounded-xl border border-line bg-white p-3"><div className="mb-2 flex items-center gap-2 font-semibold text-ink"><CalendarClock className="h-4 w-4 text-teal" aria-hidden />{t("pickTime")}</div>
        <SlotGrid slots={card.items} disabled={disabled} onPick={(s) => actions.onSlot(s, card.reschedule_appointment_id)} /></div>;
    case "appointments":
      return <ul className="divide-y divide-line rounded-xl border border-line bg-white">{card.items.map((a) => <li key={a.id} className="flex flex-wrap items-center justify-between gap-2 px-3 py-2 text-sm">
        <span><span className="font-semibold text-ink">{date(a.date)} {a.time}</span><br />{pick(a.doctor_name, a.doctor_name_th)}, {pick(a.department_en, a.department_th)}</span><StatusBadge status={a.status} /></li>)}</ul>;
    case "confirmation":
      return <AppointmentSummaryCard card={card} actions={actions} />;
    case "success":
      if (card.appointment && card.kind !== "cancel") return <div className="space-y-2"><Slip arrive printable data={fromAppointment(card.appointment, (en, th) => pick(en, th))} />
        {actions.live && card.kind === "book" && <div className="flex flex-wrap gap-2"><Button small variant="secondary" onClick={() => actions.onMessage(`I want to cancel appointment ${card.code}.`)}>{t("cancelAppt")}</Button><Button small variant="secondary" onClick={() => actions.onMessage(t("chatMainMenu"))}>{t("chatMainMenu")}</Button></div>}
      </div>;
      if (card.patient) return <div className="rounded-xl bg-teal-soft p-4 text-teal-deep" data-testid="registration-done"><div className="font-display font-semibold">{t("regDone")}</div><div>{t("yourId")}: <span className="font-display text-xl font-bold tnum">{card.patient.patient_code}</span></div></div>;
      return null;
    case "sources":
      return <div className="flex items-center gap-1 text-sm text-quiet"><BookOpen className="h-3.5 w-3.5" aria-hidden />{t("sources")}: {card.items.join(", ")}</div>;
    case "emergency_notice":
      return <div role="alert" className="flex gap-2 rounded-xl bg-danger-soft p-3 font-medium text-danger"><AlertTriangle className="mt-1 h-5 w-5 shrink-0" aria-hidden />{card.text}</div>;
    case "ai_unavailable":
      return <div className="rounded-xl bg-amber-soft p-3 text-sm text-amber">{t("chatServiceUnavailable")}</div>;
  }
}
