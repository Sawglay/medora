import { ChevronLeft, ChevronRight } from "lucide-react";
import { useMemo, useState } from "react";
import { ALL_STATUSES, Button, Failure, Field, Loading, Note, statusKey, statusStyle, StatusBadge } from "../../components/ui";
import { useLang } from "../../contexts/LangContext";
import { useApi } from "../../hooks/useApi";
import { api } from "../../services/api";
import type { Appointment, Doctor, Paged } from "../../types";

type View = "day" | "week" | "month";
const iso = (d: Date) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
const addDays = (d: Date, n: number) => new Date(d.getFullYear(), d.getMonth(), d.getDate() + n);
const monday = (d: Date) => addDays(d, -((d.getDay() + 6) % 7));

function rangeFor(view: View, anchor: Date): Date[] {
  if (view === "day") return [anchor];
  if (view === "week") return Array.from({ length: 7 }, (_, i) => addDays(monday(anchor), i));
  const first = monday(new Date(anchor.getFullYear(), anchor.getMonth(), 1));
  const lastOfMonth = new Date(anchor.getFullYear(), anchor.getMonth() + 1, 0);
  const days: Date[] = [];
  for (let d = first; d <= lastOfMonth || days.length % 7 !== 0; d = addDays(d, 1)) days.push(d);
  return days;
}

export default function Calendar() {
  const { t, date, pick } = useLang();
  const [view, setView] = useState<View>("week");
  const [anchor, setAnchor] = useState(() => new Date());
  const [doctor, setDoctor] = useState("");
  const days = useMemo(() => rangeFor(view, anchor), [view, anchor]);
  const from = iso(days[0]), to = iso(days[days.length - 1]);
  const { data: doctors } = useApi(() => api<Doctor[]>("/doctors"), []);
  const { data, error, loading, reload } = useApi(() => api<Paged<Appointment>>("/appointments", { query: { date_from: from, date_to: to, doctor_id: doctor, page_size: 500 } }), [from, to, doctor]);
  const byDay = useMemo(() => {
    const map = new Map<string, Appointment[]>();
    [...(data?.items ?? [])].sort((a, b) => a.start_at.localeCompare(b.start_at)).forEach((a) => map.set(a.date, [...(map.get(a.date) ?? []), a]));
    return map;
  }, [data]);
  const move = (n: number) => setAnchor(view === "day" ? addDays(anchor, n) : view === "week" ? addDays(anchor, 7 * n) : new Date(anchor.getFullYear(), anchor.getMonth() + n, 1));
  const title = view === "month" ? date(iso(anchor), { month: "long", year: "numeric" }) : view === "day" ? date(iso(anchor), { weekday: "long", day: "numeric", month: "long", year: "numeric" }) : `${date(from, { day: "numeric", month: "short" })} ${t("toLabel").toLowerCase()} ${date(to, { day: "numeric", month: "short", year: "numeric" })}`;
  const todayIso = iso(new Date());
  const Chip = ({ a }: { a: Appointment }) => <li title={`${a.time} ${a.patient_name}: ${t(statusKey(a.status))}`} className={`relative truncate rounded px-1.5 py-0.5 text-xs ${statusStyle(a.status)}`}><span className="tnum">{a.time}</span> {a.patient_name}<span className="sr-only">, {t(statusKey(a.status))}</span></li>;
  return <div className="space-y-4">
    <div className="flex flex-wrap items-end justify-between gap-3">
      <h1 className="text-2xl font-bold">{t("sCalendar")}</h1>
      <div className="w-56"><Field label={t("doctor")}>{(p) => <select {...p} className="field" value={doctor} onChange={(e) => setDoctor(e.target.value)}><option value="">{t("allDoctors")}</option>{doctors?.map((d) => <option key={d.id} value={d.id}>{pick(d.full_name, d.full_name_th)}</option>)}</select>}</Field></div>
    </div>
    <div className="flex flex-wrap items-center justify-between gap-2">
      <div className="flex items-center gap-1">
        <Button small variant="secondary" aria-label={t("previous")} onClick={() => move(-1)}><ChevronLeft className="h-4 w-4" aria-hidden /></Button>
        <Button small variant="secondary" onClick={() => setAnchor(new Date())}>{t("today")}</Button>
        <Button small variant="secondary" aria-label={t("next")} onClick={() => move(1)}><ChevronRight className="h-4 w-4" aria-hidden /></Button>
        <h2 className="ml-2 text-lg font-semibold">{title}</h2>
      </div>
      <div role="group" aria-label={t("sCalendar")} className="inline-flex overflow-hidden rounded-lg border border-line">{(["day", "week", "month"] as View[]).map((v) => <button key={v} type="button" aria-pressed={view === v} onClick={() => setView(v)} className={`min-h-[36px] px-3 text-sm font-medium ${view === v ? "bg-blue-soft text-blue-deep" : "text-quiet"}`}>{t(v)}</button>)}</div>
    </div>
    {error ? <Failure error={error} onRetry={reload} /> : loading && !data ? <Loading /> : view === "day" ? (
      (byDay.get(from)?.length ?? 0) === 0 ? <Note kind="info">{t("nothingBooked")}</Note> :
      <ul className="divide-y divide-line rounded-card border border-line">{byDay.get(from)!.map((a) => <li key={a.id} className="flex flex-wrap items-center gap-3 px-3 py-2"><span className="font-display font-semibold text-ink tnum">{a.time}</span><span className="min-w-0 flex-1">{a.patient_name} <span className="text-quiet">{pick(a.doctor_name, a.doctor_name_th)}, {pick(a.department_en, a.department_th)}</span></span><StatusBadge status={a.status} /></li>)}</ul>
    ) : <div className="overflow-x-auto"><div className="grid min-w-[720px] grid-cols-7 gap-px overflow-hidden rounded-card border border-line bg-line">
      {days.slice(0, 7).map((d) => <div key={iso(d)} className="bg-wash px-2 py-1 text-sm font-semibold text-ink">{date(iso(d), { weekday: "short" })}</div>)}
      {days.map((d) => { const key = iso(d); const items = byDay.get(key) ?? []; const limit = view === "week" ? 12 : 3; const outside = view === "month" && d.getMonth() !== anchor.getMonth();
        return <div key={key} className={`bg-white p-1.5 ${view === "week" ? "min-h-[260px]" : "min-h-[104px]"} ${outside ? "opacity-50" : ""}`}>
          <button type="button" onClick={() => { setAnchor(d); setView("day"); }} aria-label={date(key)} className={`mb-1 h-7 w-7 rounded-full text-sm tnum ${key === todayIso ? "bg-blue font-semibold text-white" : "text-ink hover:bg-wash"}`}>{d.getDate()}</button>
          <ul className="space-y-0.5">{items.slice(0, limit).map((a) => <Chip key={a.id} a={a} />)}</ul>
          {items.length > limit && <div className="mt-0.5 text-xs text-quiet tnum">+{items.length - limit} {t("more")}</div>}
        </div>; })}
    </div></div>}
    <div className="flex flex-wrap gap-2" aria-hidden>{ALL_STATUSES.map((s) => <StatusBadge key={s} status={s} />)}</div>
  </div>;
}
