import { CalendarDays, CheckCircle2, MessageCircle, Sparkles } from "lucide-react";
import { useMemo, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { SlotGrid } from "../../components/ChatCards";
import { fromAppointment, Slip } from "../../components/Slip";
import { Button, buttonClass, Empty, Failure, Field, Loading, Note } from "../../components/ui";
import { useAuth } from "../../contexts/AuthContext";
import { useLang } from "../../contexts/LangContext";
import { useApi } from "../../hooks/useApi";
import { api, ApiError, newKey } from "../../services/api";
import type { Appointment, Department, Doctor, Slot } from "../../types";

export default function Book() {
  const { user } = useAuth();
  const { t, pick, date, err } = useLang();
  const [params] = useSearchParams();
  const [doctor, setDoctor] = useState(params.get("doctor") ?? "");
  const [dept, setDept] = useState("");
  const [from, setFrom] = useState(""); const [to, setTo] = useState("");
  const [chosen, setChosen] = useState<Slot | null>(null);
  const [reason, setReason] = useState("");
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);
  const [alternatives, setAlternatives] = useState<Slot[] | null>(null);
  const [done, setDone] = useState<Appointment | null>(null);
  const key = useRef(newKey());
  const { data: departments } = useApi(() => api<Department[]>("/departments"), []);
  const { data: doctors } = useApi(() => api<Doctor[]>("/doctors", { query: { department_id: dept } }), [dept]);
  const { data: slots, error, loading, reload } = useApi(() => api<Slot[]>("/slots", { query: { doctor_id: doctor, department_id: dept, date_from: from, date_to: to, limit: 60 } }), [doctor, dept, from, to]);
  const list = useMemo(() => alternatives ?? slots ?? [], [alternatives, slots]);

  const book = async () => {
    if (!chosen) return;
    setBusy(true); setProblem(null);
    try {
      setDone(await api<Appointment>("/appointments", { body: { slot_id: chosen.id, reason: reason || null }, headers: { "Idempotency-Key": key.current } }));
    } catch (e) {
      const x = e as ApiError;
      setProblem(err(x));
      if (x.details?.alternatives) { setAlternatives(x.details.alternatives); setChosen(null); key.current = newKey(); }
      reload();
    } finally { setBusy(false); }
  };

  if (done) return <div className="mx-auto max-w-xl px-4 py-8"><h1 className="mb-4 text-3xl font-bold">{t("booked")}</h1><Slip arrive printable data={fromAppointment(done, pick)} />
    <Link to="/appointments" className={`${buttonClass("secondary")} mt-4`}>{t("viewAll")}</Link></div>;

  return <div className="mx-auto max-w-5xl px-4 py-8">
    <section className="booking-hero rounded-[24px] px-5 py-6 sm:px-7">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div><div className="mb-2 inline-flex items-center gap-2 rounded-full bg-white/70 px-3 py-1 text-sm font-medium text-teal-deep"><Sparkles className="h-4 w-4" aria-hidden />{t("bookingLive")}</div>
          <h1 className="text-3xl font-bold">{t("bookTitle")}</h1><p className="mt-2 max-w-2xl text-body">{t("bookingIntro")}</p></div>
        <Link to="/chat" className="inline-flex items-center gap-2 rounded-xl border border-blue/20 bg-white px-3 py-2 text-sm font-medium text-blue-deep shadow-sm hover:bg-blue-soft"><MessageCircle className="h-4 w-4" aria-hidden />{t("bookWithChat")}</Link>
      </div>
      <div className="mt-5 grid gap-2 text-sm sm:grid-cols-3"><div className="booking-step"><span>1</span>{t("bookingStepFind")}</div><div className="booking-step"><span>2</span>{t("bookingStepPick")}</div><div className="booking-step"><span>3</span>{t("bookingStepConfirm")}</div></div>
    </section>
    {!user && <div className="mt-3"><Note kind="info"><Link to="/login" state={{ from: `/book${doctor ? `?doctor=${doctor}` : ""}` }} className="font-medium underline">{t("loginToBook")}</Link></Note></div>}
    {user && !user.patient && <div className="mt-3"><Note kind="info">{t("registerFirst")} <Link to="/portal" className="font-medium underline">{t("finishTitle")}</Link></Note></div>}
    <div className="mt-5 card p-4 sm:p-5"><div className="mb-3 flex items-center gap-2 font-semibold text-ink"><CalendarDays className="h-5 w-5 text-teal" aria-hidden />{t("bookingFilters")}</div><div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
      <Field label={t("department")}>{(p) => <select {...p} className="field" value={dept} onChange={(e) => { setDept(e.target.value); setDoctor(""); setAlternatives(null); }}><option value="">{t("allDepts")}</option>{departments?.map((d) => <option key={d.id} value={d.id}>{pick(d.name_en, d.name_th)}</option>)}</select>}</Field>
      <Field label={t("doctor")}>{(p) => <select {...p} className="field" value={doctor} onChange={(e) => { setDoctor(e.target.value); setAlternatives(null); }}><option value="">{t("anyDoctor")}</option>{doctors?.map((d) => <option key={d.id} value={d.id}>{pick(d.full_name, d.full_name_th)}</option>)}</select>}</Field>
      <Field label={t("fromDate")}>{(p) => <input {...p} type="date" className="field" value={from} onChange={(e) => setFrom(e.target.value)} />}</Field>
      <Field label={t("toDate")}>{(p) => <input {...p} type="date" className="field" value={to} onChange={(e) => setTo(e.target.value)} />}</Field>
    </div></div>
    <div className="mt-6 grid gap-6 lg:grid-cols-[minmax(0,1fr)_320px]">
      <section aria-label={t("pickTime")}>
        {problem && <div className="mb-3"><Note>{problem}{alternatives?.length ? ` ${t("otherTimes")}` : ""}</Note></div>}
        {loading && !slots ? <Loading /> : error ? <Failure error={error} onRetry={reload} /> : !list.length ? <Empty>{t("noSlots")}</Empty> : <SlotGrid slots={list} selectedSlotId={chosen?.id} disabled={!user?.patient} onPick={setChosen} />}
      </section>
      {chosen && <aside className="card h-fit space-y-3 border-teal/30 p-4 lg:sticky lg:top-20" data-testid="booking-summary">
        <div className="flex items-center gap-2"><span className="rounded-full bg-teal-soft p-1 text-teal"><CheckCircle2 className="h-4 w-4" aria-hidden /></span><h2 className="text-lg font-semibold">{t("sumBook")}</h2></div>
        <dl className="text-sm"><dt className="text-quiet">{t("patient")}</dt><dd className="font-medium text-ink">{user?.patient?.full_name} ({user?.patient?.patient_code})</dd>
          <dt className="mt-2 text-quiet">{t("doctor")}</dt><dd className="font-medium text-ink">{pick(chosen.doctor_name, chosen.doctor_name_th)}</dd>
          <dt className="mt-2 text-quiet">{t("department")}</dt><dd className="font-medium text-ink">{pick(chosen.department_en, chosen.department_th)}</dd>
          <dt className="mt-2 text-quiet">{t("date")}</dt><dd className="font-medium text-ink">{date(chosen.date)} {chosen.time}</dd></dl>
        <Field label={t("reasonOpt")}>{(p) => <input {...p} className="field" maxLength={500} value={reason} onChange={(e) => setReason(e.target.value)} />}</Field>
        <Button className="w-full" busy={busy} onClick={book}>{t("confirmBooking")}</Button>
      </aside>}
    </div>
  </div>;
}
