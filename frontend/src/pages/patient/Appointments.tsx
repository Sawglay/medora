import { useState } from "react";
import { Link } from "react-router-dom";
import { SlotGrid } from "../../components/ChatCards";
import { Button, buttonClass, Empty, Failure, Field, Loading, Modal, Note, StatusBadge } from "../../components/ui";
import { useLang } from "../../contexts/LangContext";
import { useApi } from "../../hooks/useApi";
import { api } from "../../services/api";
import type { Appointment, Slot } from "../../types";

function CancelDialog({ item, onClose, onDone }: { item: Appointment; onClose: () => void; onDone: () => void }) {
  const { t, err, date, pick } = useLang();
  const [reason, setReason] = useState(""); const [busy, setBusy] = useState(false); const [problem, setProblem] = useState<string | null>(null);
  const go = async () => {
    setBusy(true); setProblem(null);
    try { await api(`/appointments/${item.id}/cancel`, { body: { reason: reason || null } }); onDone(); }
    catch (e) { setProblem(err(e)); setBusy(false); }
  };
  return <Modal title={t("sumCancel")} onClose={onClose}><div className="space-y-3">
    <p className="text-ink">{date(item.date)} {item.time}, {pick(item.doctor_name, item.doctor_name_th)}</p>
    {problem && <Note>{problem}</Note>}
    <Field label={t("cancelReason")}>{(p) => <input {...p} className="field" maxLength={300} value={reason} onChange={(e) => setReason(e.target.value)} />}</Field>
    <div className="flex flex-wrap gap-2"><Button variant="danger" busy={busy} onClick={go}>{t("cancelAppt")}</Button><Button variant="secondary" onClick={onClose}>{t("keepAppt")}</Button></div>
  </div></Modal>;
}

function RescheduleDialog({ item, onClose, onDone }: { item: Appointment; onClose: () => void; onDone: () => void }) {
  const { t, err, date } = useLang();
  const { data, error, loading, reload } = useApi(() => api<Slot[]>("/slots", { query: { department_id: item.department_id, limit: 40 } }), []);
  const [picked, setPicked] = useState<Slot | null>(null); const [busy, setBusy] = useState(false); const [problem, setProblem] = useState<string | null>(null);
  const go = async () => {
    if (!picked) return;
    setBusy(true); setProblem(null);
    try { await api(`/appointments/${item.id}/reschedule`, { body: { new_slot_id: picked.id } }); onDone(); }
    catch (e) { setProblem(err(e)); setPicked(null); setBusy(false); reload(); }
  };
  return <Modal wide title={t("reschedule")} onClose={onClose}><div className="space-y-3">
    {problem && <Note>{problem}</Note>}
    {loading ? <Loading /> : error ? <Failure error={error} onRetry={reload} /> : !data?.length ? <Empty>{t("noSlots")}</Empty> : <SlotGrid slots={data} onPick={setPicked} />}
    {picked && <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg bg-blue-soft p-3"><span className="font-medium text-ink">{date(picked.date)} {picked.time}</span><Button busy={busy} onClick={go}>{t("moveHere")}</Button></div>}
  </div></Modal>;
}

export default function Appointments() {
  const { t, pick, date } = useLang();
  const [tab, setTab] = useState<"upcoming" | "history">("upcoming");
  const [cancelling, setCancelling] = useState<Appointment | null>(null);
  const [moving, setMoving] = useState<Appointment | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const { data, error, loading, reload } = useApi(() => api<Appointment[]>("/appointments/me", { query: { scope: tab } }), [tab]);
  const done = (message: string) => { setCancelling(null); setMoving(null); setNotice(message); reload(); };
  return <div className="mx-auto max-w-4xl px-4 py-8">
    <div className="flex flex-wrap items-center justify-between gap-3"><h1 className="text-3xl font-bold">{t("apptTitle")}</h1><Link to="/book" className={buttonClass("primary", true)}>{t("bookOne")}</Link></div>
    <div role="tablist" className="mt-5 flex gap-1 border-b border-line">{(["upcoming", "history"] as const).map((x) => <button key={x} role="tab" type="button" aria-selected={tab === x} onClick={() => { setTab(x); setNotice(null); }} className={`-mb-px border-b-2 px-3 py-2 font-medium ${tab === x ? "border-teal text-ink" : "border-transparent text-quiet"}`}>{t(x)}</button>)}</div>
    <div className="mt-4 space-y-3">
      {notice && <Note kind="success">{notice}</Note>}
      {loading && !data ? <Loading /> : error ? <Failure error={error} onRetry={reload} /> : !data?.length ? <Empty>{tab === "upcoming" ? t("noUpcoming") : t("noHistory")}</Empty> :
        <ul className="space-y-3">{data.map((a) => <li key={a.id} className="card flex flex-wrap items-center justify-between gap-3 p-4">
          <div className="min-w-0"><div className="flex flex-wrap items-center gap-2"><span className="font-display font-semibold text-ink">{date(a.date)} {a.time}</span><StatusBadge status={a.status} /></div>
            <div>{pick(a.doctor_name, a.doctor_name_th)}, {pick(a.department_en, a.department_th)}</div><div className="text-sm text-quiet tnum">{a.appointment_code}</div></div>
          {tab === "upcoming" && <div className="flex flex-wrap gap-2"><Button small variant="secondary" onClick={() => setMoving(a)}>{t("reschedule")}</Button><Button small variant="danger" onClick={() => setCancelling(a)}>{t("cancelAppt")}</Button></div>}
        </li>)}</ul>}
    </div>
    {cancelling && <CancelDialog item={cancelling} onClose={() => setCancelling(null)} onDone={() => done(t("cancelled"))} />}
    {moving && <RescheduleDialog item={moving} onClose={() => setMoving(null)} onDone={() => done(t("moved"))} />}
  </div>;
}
