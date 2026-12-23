import { FormEvent, useState } from "react";
import { Button, Empty, Failure, Field, Loading, Modal, Note, Table } from "../../components/ui";
import { useAuth } from "../../contexts/AuthContext";
import { useLang } from "../../contexts/LangContext";
import { useApi } from "../../hooks/useApi";
import { api } from "../../services/api";
import type { Department, Doctor, Specialization } from "../../types";

interface FormValues { full_name: string; full_name_th: string; department_id: string; specialization_ids: number[]; bio_en: string; bio_th: string; is_active: boolean }

function DoctorForm({ doctor, departments, onClose, onDone }: { doctor: Doctor | null; departments: Department[]; onClose: () => void; onDone: () => void }) {
  const { t, pick, err } = useLang();
  const { data: specs } = useApi(() => api<Specialization[]>("/specializations"), []);
  const [v, setV] = useState<FormValues>({ full_name: doctor?.full_name ?? "", full_name_th: doctor?.full_name_th ?? "", department_id: String(doctor?.department.id ?? departments[0]?.id ?? ""), specialization_ids: doctor?.specializations.map((s) => s.id) ?? [], bio_en: doctor?.bio_en ?? "", bio_th: doctor?.bio_th ?? "", is_active: doctor?.is_active ?? true });
  const [problem, setProblem] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const submit = async (e: FormEvent) => {
    e.preventDefault(); setBusy(true); setProblem(null);
    const body = { ...v, department_id: Number(v.department_id) };
    try { await api(doctor ? `/doctors/${doctor.id}` : "/doctors", { method: doctor ? "PUT" : "POST", body }); onDone(); } catch (x) { setProblem(err(x)); setBusy(false); }
  };
  return <Modal wide title={doctor ? t("editDoctor") : t("addDoctor")} onClose={onClose}><form onSubmit={submit} className="grid gap-4 sm:grid-cols-2">
    {problem && <div className="sm:col-span-2"><Note>{problem}</Note></div>}
    <Field label={t("nameEn")}>{(p) => <input {...p} required className="field" value={v.full_name} onChange={(e) => setV({ ...v, full_name: e.target.value })} />}</Field>
    <Field label={t("nameTh")}>{(p) => <input {...p} required className="field" value={v.full_name_th} onChange={(e) => setV({ ...v, full_name_th: e.target.value })} />}</Field>
    <Field label={t("department")}>{(p) => <select {...p} className="field" value={v.department_id} onChange={(e) => setV({ ...v, department_id: e.target.value })}>{departments.map((d) => <option key={d.id} value={d.id}>{pick(d.name_en, d.name_th)}</option>)}</select>}</Field>
    <fieldset className="sm:col-span-2"><legend className="mb-1 text-sm font-medium text-ink">{t("specialization")}</legend><div className="grid gap-1 sm:grid-cols-2">{specs?.map((s) => <label key={s.id} className="flex items-center gap-2 text-sm"><input type="checkbox" className="h-4 w-4 accent-teal" checked={v.specialization_ids.includes(s.id)} onChange={(e) => setV({ ...v, specialization_ids: e.target.checked ? [...v.specialization_ids, s.id] : v.specialization_ids.filter((x) => x !== s.id) })} />{pick(s.name_en, s.name_th)}</label>)}</div></fieldset>
    <Field label={t("bioEn")}>{(p) => <textarea {...p} rows={2} className="field" value={v.bio_en} onChange={(e) => setV({ ...v, bio_en: e.target.value })} />}</Field>
    <Field label={t("bioTh")}>{(p) => <textarea {...p} rows={2} className="field" value={v.bio_th} onChange={(e) => setV({ ...v, bio_th: e.target.value })} />}</Field>
    <div className="sm:col-span-2"><Button type="submit" busy={busy}>{t("save")}</Button></div>
  </form></Modal>;
}

function Schedule({ doctorId, canEdit, onClose }: { doctorId: number; canEdit: boolean; onClose: () => void }) {
  const { t, err, date, lang } = useLang();
  const { data, error, loading, reload } = useApi(() => api<Doctor>(`/doctors/${doctorId}`), [doctorId]);
  const [weekday, setWeekday] = useState("0"); const [start, setStart] = useState("09:00"); const [end, setEnd] = useState("12:00"); const [minutes, setMinutes] = useState("30");
  const today = new Date().toISOString().slice(0, 10);
  const [from, setFrom] = useState(today); const [to, setTo] = useState(new Date(Date.now() + 28 * 864e5).toISOString().slice(0, 10));
  const [problem, setProblem] = useState<string | null>(null); const [notice, setNotice] = useState<string | null>(null);
  const days = Array.from({ length: 7 }, (_, i) => date(`2024-01-0${i + 1}`, { weekday: "long" }));
  const act = async (fn: () => Promise<unknown>) => { setProblem(null); setNotice(null); try { await fn(); reload(); } catch (x) { setProblem(err(x)); } };
  return <Modal wide title={`${t("schedule")}: ${data ? (lang === "th" ? data.full_name_th : data.full_name) : ""}`} onClose={onClose}>
    {loading && !data ? <Loading /> : error ? <Failure error={error} onRetry={reload} /> : data && <div className="space-y-4">
      {problem && <Note>{problem}</Note>}{notice && <Note kind="success">{notice}</Note>}
      <section><h3 className="mb-2 font-semibold">{t("weeklyHours")}</h3>
        <ul className="divide-y divide-line rounded-lg border border-line">{data.availability?.map((a) => <li key={a.id} className="flex items-center justify-between px-3 py-1.5"><span><span className="font-medium text-ink">{days[a.weekday]}</span> <span className="tnum">{a.start_time} - {a.end_time}</span> <span className="text-sm text-quiet tnum">({a.slot_minutes})</span></span>
          {canEdit && <Button small variant="ghost" onClick={() => void act(() => api(`/doctors/${doctorId}/availability/${a.id}`, { method: "DELETE" }))}>{t("remove")}</Button>}</li>)}</ul></section>
      {canEdit ? <>
        <section className="grid items-end gap-2 sm:grid-cols-5">
          <Field label={t("weekday")}>{(p) => <select {...p} className="field" value={weekday} onChange={(e) => setWeekday(e.target.value)}>{days.map((d, i) => <option key={d} value={i}>{d}</option>)}</select>}</Field>
          <Field label={t("start")}>{(p) => <input {...p} type="time" className="field" value={start} onChange={(e) => setStart(e.target.value)} />}</Field>
          <Field label={t("end")}>{(p) => <input {...p} type="time" className="field" value={end} onChange={(e) => setEnd(e.target.value)} />}</Field>
          <Field label={t("minutes")}>{(p) => <input {...p} type="number" min={5} max={240} className="field" value={minutes} onChange={(e) => setMinutes(e.target.value)} />}</Field>
          <Button variant="secondary" onClick={() => void act(() => api(`/doctors/${doctorId}/availability`, { body: { weekday: Number(weekday), start_time: start, end_time: end, slot_minutes: Number(minutes) } }))}>{t("addHours")}</Button>
        </section>
        <section className="grid items-end gap-2 sm:grid-cols-3">
          <Field label={t("fromDate")}>{(p) => <input {...p} type="date" className="field" value={from} onChange={(e) => setFrom(e.target.value)} />}</Field>
          <Field label={t("toDate")}>{(p) => <input {...p} type="date" className="field" value={to} onChange={(e) => setTo(e.target.value)} />}</Field>
          <Button onClick={() => void act(async () => { const r = await api<{ created: number }>("/slots/generate", { body: { doctor_id: doctorId, date_from: from, date_to: to } }); setNotice(`${r.created} ${t("generated")}`); })}>{t("generate")}</Button>
        </section></> : <p className="text-sm text-quiet">{t("adminOnly")}</p>}
    </div>}
  </Modal>;
}

export default function StaffDoctors() {
  const { user } = useAuth();
  const { t, pick, err } = useLang();
  const admin = user?.role === "admin";
  const { data, error, loading, reload } = useApi(() => api<Doctor[]>("/doctors", { query: { include_inactive: true } }), []);
  const { data: departments } = useApi(() => api<Department[]>("/departments"), []);
  const [editing, setEditing] = useState<Doctor | "new" | null>(null); const [schedule, setSchedule] = useState<number | null>(null); const [problem, setProblem] = useState<string | null>(null);
  const toggle = async (d: Doctor) => {
    setProblem(null);
    try {
      if (d.is_active) await api(`/doctors/${d.id}`, { method: "DELETE" });
      else await api(`/doctors/${d.id}`, { method: "PUT", body: { full_name: d.full_name, full_name_th: d.full_name_th, department_id: d.department.id, specialization_ids: d.specializations.map((s) => s.id), bio_en: d.bio_en, bio_th: d.bio_th, is_active: true } });
      reload();
    } catch (x) { setProblem(err(x)); }
  };
  return <div className="space-y-4">
    <div className="flex flex-wrap items-center justify-between gap-2"><h1 className="text-2xl font-bold">{t("sDoctors")}</h1>{admin ? <Button small onClick={() => setEditing("new")}>{t("addDoctor")}</Button> : <span className="text-sm text-quiet">{t("adminOnly")}</span>}</div>
    {problem && <Note>{problem}</Note>}
    {loading && !data ? <Loading /> : error ? <Failure error={error} onRetry={reload} /> : !data?.length ? <Empty>{t("noResults")}</Empty> :
      <Table head={[t("doctor"), t("department"), t("specialization"), t("status"), ""]}>{data.map((d) => <tr key={d.id} className={d.is_active ? "" : "bg-wash"}>
        <td className="px-3 py-2 font-medium text-ink">{pick(d.full_name, d.full_name_th)}</td><td className="px-3">{pick(d.department.name_en, d.department.name_th)}</td><td className="px-3">{d.specializations.map((s) => pick(s.name_en, s.name_th)).join(", ")}</td>
        <td className="px-3">{d.is_active ? t("active") : t("inactive")}</td>
        <td className="px-3"><div className="flex justify-end gap-1"><Button small variant="ghost" onClick={() => setSchedule(d.id)}>{t("schedule")}</Button>{admin && <><Button small variant="ghost" onClick={() => setEditing(d)}>{t("edit")}</Button><Button small variant="ghost" onClick={() => void toggle(d)}>{d.is_active ? t("deactivate") : t("reactivate")}</Button></>}</div></td></tr>)}</Table>}
    {editing && departments && <DoctorForm doctor={editing === "new" ? null : editing} departments={departments} onClose={() => setEditing(null)} onDone={() => { setEditing(null); reload(); }} />}
    {schedule !== null && <Schedule doctorId={schedule} canEdit={admin} onClose={() => setSchedule(null)} />}
  </div>;
}
