import { useState } from "react";
import { useSearchParams } from "react-router-dom";
import { ALL_STATUSES, Empty, Failure, Field, Loading, Note, Pagination, statusKey, StatusBadge, Table } from "../../components/ui";
import { useLang } from "../../contexts/LangContext";
import { useApi } from "../../hooks/useApi";
import { api } from "../../services/api";
import type { Appointment, AppointmentStatus, Department, Doctor, Paged } from "../../types";

export default function StaffAppointments() {
  const { t, pick, date, err } = useLang();
  const [params] = useSearchParams();
  const [q, setQ] = useState(params.get("q") ?? ""); const [status, setStatus] = useState(""); const [doctor, setDoctor] = useState(""); const [dept, setDept] = useState(""); const [from, setFrom] = useState(""); const [to, setTo] = useState(""); const [page, setPage] = useState(1);
  const [problem, setProblem] = useState<string | null>(null);
  const { data: departments } = useApi(() => api<Department[]>("/departments"), []);
  const { data: doctors } = useApi(() => api<Doctor[]>("/doctors", { query: { include_inactive: true } }), []);
  const { data, error, loading, reload } = useApi(() => api<Paged<Appointment>>("/appointments", { query: { q, status, doctor_id: doctor, department_id: dept, date_from: from, date_to: to, page } }), [q, status, doctor, dept, from, to, page]);
  const on = <T,>(set: (v: T) => void) => (v: T) => { set(v); setPage(1); };
  const change = async (a: Appointment, next: AppointmentStatus) => {
    setProblem(null);
    try { await api(`/appointments/${a.id}/status`, { method: "PATCH", body: { status: next } }); } catch (e) { setProblem(err(e)); }
    reload();
  };
  return <div className="space-y-4">
    <h1 className="text-2xl font-bold">{t("sAppointments")}</h1>
    <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-6">
      <div className="sm:col-span-2 xl:col-span-2"><Field label={t("searchAppts")}>{(p) => <input {...p} type="search" className="field" value={q} onChange={(e) => on(setQ)(e.target.value)} />}</Field></div>
      <Field label={t("status")}>{(p) => <select {...p} className="field" value={status} onChange={(e) => on(setStatus)(e.target.value)}><option value="">{t("allStatuses")}</option>{ALL_STATUSES.map((s) => <option key={s} value={s}>{t(statusKey(s))}</option>)}</select>}</Field>
      <Field label={t("doctor")}>{(p) => <select {...p} className="field" value={doctor} onChange={(e) => on(setDoctor)(e.target.value)}><option value="">{t("allDoctors")}</option>{doctors?.map((d) => <option key={d.id} value={d.id}>{pick(d.full_name, d.full_name_th)}</option>)}</select>}</Field>
      <Field label={t("department")}>{(p) => <select {...p} className="field" value={dept} onChange={(e) => on(setDept)(e.target.value)}><option value="">{t("allDepts")}</option>{departments?.map((d) => <option key={d.id} value={d.id}>{pick(d.name_en, d.name_th)}</option>)}</select>}</Field>
      <div className="grid grid-cols-2 gap-2 sm:col-span-2 xl:col-span-1 xl:grid-cols-1"><Field label={t("fromDate")}>{(p) => <input {...p} type="date" className="field" value={from} onChange={(e) => on(setFrom)(e.target.value)} />}</Field>
        <Field label={t("toDate")}>{(p) => <input {...p} type="date" className="field" value={to} onChange={(e) => on(setTo)(e.target.value)} />}</Field></div>
    </div>
    {problem && <Note>{problem}</Note>}
    {loading && !data ? <Loading /> : error ? <Failure error={error} onRetry={reload} /> : !data?.items.length ? <Empty>{t("noResults")}</Empty> : <>
      <Table head={[t("appointmentId"), t("date"), t("patient"), t("doctor"), t("department"), t("status"), ""]}>{data.items.map((a) => <tr key={a.id}>
        <td className="px-3 py-2 font-medium text-ink tnum whitespace-nowrap">{a.appointment_code}</td><td className="px-3 whitespace-nowrap">{date(a.date)} {a.time}</td>
        <td className="px-3">{a.patient_name}<div className="text-xs text-quiet tnum">{a.patient_code}</div></td><td className="px-3">{pick(a.doctor_name, a.doctor_name_th)}</td><td className="px-3">{pick(a.department_en, a.department_th)}</td>
        <td className="px-3"><StatusBadge status={a.status} /></td>
        <td className="px-3"><select aria-label={`${t("changeStatus")} ${a.appointment_code}`} className="field !min-h-[36px] !py-1 text-sm" value={a.status} onChange={(e) => void change(a, e.target.value as AppointmentStatus)}>{ALL_STATUSES.map((s) => <option key={s} value={s}>{t(statusKey(s))}</option>)}</select></td></tr>)}</Table>
      <Pagination page={page} pageSize={data.page_size} total={data.total} onPage={setPage} /></>}
  </div>;
}

