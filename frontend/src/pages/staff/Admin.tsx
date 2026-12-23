import { FormEvent, useState } from "react";
import { Navigate, useSearchParams } from "react-router-dom";
import { Button, Empty, Failure, Field, Loading, Modal, Note, Pagination, Table } from "../../components/ui";
import { useAuth } from "../../contexts/AuthContext";
import { useLang } from "../../contexts/LangContext";
import { useApi } from "../../hooks/useApi";
import { api } from "../../services/api";
import type { AuditEntry, Doctor, Paged, Slot, StaffMember } from "../../types";

function StaffForm({ item, onClose, onDone }: { item: StaffMember | null; onClose: () => void; onDone: () => void }) {
  const { t, err } = useLang();
  const [v, setV] = useState({ email: item?.email ?? "", password: "", full_name: item?.full_name ?? "", position: item?.position ?? "", phone: item?.phone ?? "", role: item?.role ?? "staff", is_active: item?.is_active ?? true });
  const [problem, setProblem] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const submit = async (e: FormEvent) => {
    e.preventDefault(); setBusy(true); setProblem(null);
    try {
      if (item) { const { email: _e, password, ...rest } = v; await api(`/admin/staff/${item.id}`, { method: "PUT", body: { ...rest, ...(password ? { password } : {}) } }); }
      else { const { is_active: _a, ...rest } = v; await api("/admin/staff", { body: rest }); }
      onDone();
    } catch (x) { setProblem(err(x)); setBusy(false); }
  };
  return <Modal title={item ? item.full_name : t("addStaff")} onClose={onClose}><form onSubmit={submit} className="space-y-3">
    {problem && <Note>{problem}</Note>}
    {!item && <Field label={t("email")}>{(p) => <input {...p} required type="email" className="field" value={v.email} onChange={(e) => setV({ ...v, email: e.target.value })} />}</Field>}
    <Field label={item ? t("newPassword") : t("password")} hint={t("passwordHint")}>{(p) => <input {...p} required={!item} type="password" autoComplete="new-password" className="field" value={v.password} onChange={(e) => setV({ ...v, password: e.target.value })} />}</Field>
    <Field label={t("fullName")}>{(p) => <input {...p} required className="field" value={v.full_name} onChange={(e) => setV({ ...v, full_name: e.target.value })} />}</Field>
    <Field label={t("position")}>{(p) => <input {...p} required className="field" value={v.position} onChange={(e) => setV({ ...v, position: e.target.value })} />}</Field>
    <Field label={t("role")}>{(p) => <select {...p} className="field" value={v.role} onChange={(e) => setV({ ...v, role: e.target.value as "staff" | "admin" })}><option value="staff">{t("roleStaff")}</option><option value="admin">{t("roleAdmin")}</option></select>}</Field>
    {item && <label className="flex items-center gap-2 text-sm text-ink"><input type="checkbox" className="h-4 w-4 accent-teal" checked={v.is_active} onChange={(e) => setV({ ...v, is_active: e.target.checked })} />{t("active")}</label>}
    <Button type="submit" busy={busy}>{t("save")}</Button>
  </form></Modal>;
}

function StaffTab() {
  const { t } = useLang();
  const { data, error, loading, reload } = useApi(() => api<StaffMember[]>("/admin/staff"), []);
  const [editing, setEditing] = useState<StaffMember | "new" | null>(null);
  return <div className="space-y-3"><Button small onClick={() => setEditing("new")}>{t("addStaff")}</Button>
    {loading && !data ? <Loading /> : error ? <Failure error={error} onRetry={reload} /> : <Table head={[t("fullName"), t("email"), t("position"), t("role"), t("status"), ""]}>{data?.map((s) => <tr key={s.id}><td className="px-3 py-2 font-medium text-ink">{s.full_name}</td><td className="px-3">{s.email}</td><td className="px-3">{s.position}</td><td className="px-3">{s.role === "admin" ? t("roleAdmin") : t("roleStaff")}</td><td className="px-3">{s.is_active ? t("active") : t("inactive")}</td><td className="px-3 text-right"><Button small variant="ghost" onClick={() => setEditing(s)}>{t("edit")}</Button></td></tr>)}</Table>}
    {editing && <StaffForm item={editing === "new" ? null : editing} onClose={() => setEditing(null)} onDone={() => { setEditing(null); reload(); }} />}</div>;
}

function SlotsTab() {
  const { t, pick, date, err } = useLang();
  const { data: doctors } = useApi(() => api<Doctor[]>("/doctors"), []);
  const start = new Date().toISOString().slice(0, 10);
  const [doctor, setDoctor] = useState(""); const [from, setFrom] = useState(start); const [to, setTo] = useState(new Date(Date.now() + 7 * 864e5).toISOString().slice(0, 10));
  const [day, setDay] = useState(start); const [time, setTime] = useState("17:00"); const [problem, setProblem] = useState<string | null>(null);
  const { data, error, loading, reload } = useApi(() => (doctor ? api<Slot[]>("/slots/manage", { query: { doctor_id: doctor, date_from: from, date_to: to } }) : Promise.resolve([])), [doctor, from, to]);
  const act = async (fn: () => Promise<unknown>) => { setProblem(null); try { await fn(); reload(); } catch (x) { setProblem(err(x)); } };
  return <div className="space-y-4">
    <div className="grid gap-3 sm:grid-cols-3">
      <Field label={t("chooseDoctor")}>{(p) => <select {...p} className="field" value={doctor} onChange={(e) => setDoctor(e.target.value)}><option value="" />{doctors?.map((d) => <option key={d.id} value={d.id}>{pick(d.full_name, d.full_name_th)}</option>)}</select>}</Field>
      <Field label={t("fromDate")}>{(p) => <input {...p} type="date" className="field" value={from} onChange={(e) => setFrom(e.target.value)} />}</Field>
      <Field label={t("toDate")}>{(p) => <input {...p} type="date" className="field" value={to} onChange={(e) => setTo(e.target.value)} />}</Field>
    </div>
    {problem && <Note>{problem}</Note>}
    {doctor && <div className="grid items-end gap-3 sm:grid-cols-[1fr_1fr_auto]">
      <Field label={t("date")}>{(p) => <input {...p} type="date" className="field" value={day} onChange={(e) => setDay(e.target.value)} />}</Field>
      <Field label={t("time")}>{(p) => <input {...p} type="time" className="field" value={time} onChange={(e) => setTime(e.target.value)} />}</Field>
      <Button variant="secondary" onClick={() => void act(() => api("/slots", { body: { doctor_id: Number(doctor), date: day, start_time: time } }))}>{t("addSlot")}</Button></div>}
    {!doctor ? <Empty>{t("chooseDoctor")}</Empty> : loading && !data ? <Loading /> : error ? <Failure error={error} onRetry={reload} /> : !data?.length ? <Empty>{t("noSlots")}</Empty> :
      <Table head={[t("date"), t("time"), t("status"), ""]}>{data.map((s) => <tr key={s.id}><td className="px-3 py-1.5">{date(s.date)}</td><td className="px-3 tnum">{s.time}</td><td className="px-3">{s.booked ? t("bookedLabel") : s.is_active ? t("openLabel") : t("blockedLabel")}</td>
        <td className="px-3 text-right">{!s.booked && <Button small variant="ghost" onClick={() => void act(() => api(`/slots/${s.id}`, { method: "PUT", body: { is_active: !s.is_active } }))}>{s.is_active ? t("block") : t("unblock")}</Button>}</td></tr>)}</Table>}
  </div>;
}

type Settings = Record<string, { value?: number | boolean; en?: string; th?: string }>;
interface Health { status: string; database: string; knowledge_graph: string; ai: { state: string; mode: string; model: string | null } }

function SettingsTab() {
  const { t, err } = useLang();
  const { data, error, loading, reload, setData } = useApi(() => api<Settings>("/admin/settings"), []);
  const { data: health } = useApi(() => api<Health>("/health"), []);
  const [notice, setNotice] = useState<string | null>(null); const [problem, setProblem] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  if (loading && !data) return <Loading />;
  if (error || !data) return <Failure error={error} onRetry={reload} />;
  const set = (key: string, value: Settings[string]) => { setNotice(null); setData({ ...data, [key]: value }); };
  const save = async (e: FormEvent) => {
    e.preventDefault(); setBusy(true); setProblem(null); setNotice(null);
    try { setData(await api<Settings>("/admin/settings", { method: "PUT", body: { values: data } })); setNotice(t("saved")); } catch (x) { setProblem(err(x)); } finally { setBusy(false); }
  };
  const num = (key: string, label: string) => <Field label={label}>{(p) => <input {...p} type="number" min={0} max={365} className="field" value={Number(data[key].value)} onChange={(e) => set(key, { value: Number(e.target.value) })} />}</Field>;
  return <div className="grid gap-6 lg:grid-cols-[2fr_1fr]">
    <form onSubmit={save} className="grid gap-4 sm:grid-cols-2">
      {notice && <div className="sm:col-span-2"><Note kind="success">{notice}</Note></div>}{problem && <div className="sm:col-span-2"><Note>{problem}</Note></div>}
      <Field label={t("setHospitalEn")}>{(p) => <input {...p} required className="field" value={data.hospital_name.en} onChange={(e) => set("hospital_name", { ...data.hospital_name, en: e.target.value })} />}</Field>
      <Field label={t("setHospitalTh")}>{(p) => <input {...p} required className="field" value={data.hospital_name.th} onChange={(e) => set("hospital_name", { ...data.hospital_name, th: e.target.value })} />}</Field>
      {num("cancellation_cutoff_hours", t("setCutoff"))}{num("booking_horizon_days", t("setHorizon"))}{num("max_active_appointments", t("setMax"))}
      <label className="flex items-center gap-2 self-end pb-2 text-ink"><input type="checkbox" className="h-4 w-4 accent-teal" checked={Boolean(data.chatbot_enabled.value)} onChange={(e) => set("chatbot_enabled", { value: e.target.checked })} />{t("setChat")}</label>
      <div className="sm:col-span-2"><Button type="submit" busy={busy}>{t("save")}</Button></div>
    </form>
    {health && <aside className="rounded-card bg-wash p-4 text-sm"><h3 className="mb-2 font-semibold">{t("systemHealth")}</h3><dl className="space-y-1"><div>PostgreSQL: <span className="font-medium text-ink">{health.database}</span></div><div>Neo4j: <span className="font-medium text-ink">{health.knowledge_graph}</span></div><div>AI: <span className="font-medium text-ink">{health.ai.mode}{health.ai.model ? ` (${health.ai.model})` : ""}</span></div></dl></aside>}
  </div>;
}

function LogsTab() {
  const { t } = useLang();
  const [q, setQ] = useState(""); const [page, setPage] = useState(1);
  const { data, error, loading, reload } = useApi(() => api<Paged<AuditEntry>>("/admin/audit-logs", { query: { q, page } }), [q, page]);
  return <div className="space-y-3"><div className="max-w-md"><Field label={t("searchLogs")}>{(p) => <input {...p} type="search" className="field" value={q} onChange={(e) => { setQ(e.target.value); setPage(1); }} />}</Field></div>
    {loading && !data ? <Loading /> : error ? <Failure error={error} onRetry={reload} /> : !data?.items.length ? <Empty>{t("noResults")}</Empty> : <><Table head={[t("when"), t("who"), t("action"), t("record")]}>{data.items.map((a) => <tr key={a.id}><td className="px-3 py-1.5 whitespace-nowrap tnum">{new Date(a.created_at).toLocaleString("en-GB", { timeZone: "Asia/Bangkok" })}</td><td className="px-3">{a.actor_email ?? "-"}</td><td className="px-3 font-medium text-ink">{a.action}</td><td className="px-3 tnum">{a.entity_id ?? "-"}</td></tr>)}</Table><Pagination page={page} pageSize={data.page_size} total={data.total} onPage={setPage} /></>}</div>;
}

export default function Admin() {
  const { user } = useAuth();
  const { t } = useLang();
  const [params, setParams] = useSearchParams();
  const requested = params.get("tab");
  const tab = requested === "slots" || requested === "settings" || requested === "logs" ? requested : "staff";
  if (user?.role !== "admin") return <Navigate to="/staff" replace />;
  const tabs = [["staff", t("tabStaff")], ["slots", t("tabSlots")], ["settings", t("tabSettings")], ["logs", t("tabLogs")]] as const;
  return <div className="space-y-4"><h1 className="text-2xl font-bold">{t("sAdmin")}</h1>
    <div role="tablist" className="flex gap-1 overflow-x-auto border-b border-line">{tabs.map(([k, label]) => <button key={k} role="tab" type="button" aria-selected={tab === k} onClick={() => setParams(k === "staff" ? {} : { tab: k })} className={`-mb-px shrink-0 border-b-2 px-3 py-2 font-medium ${tab === k ? "border-teal text-ink" : "border-transparent text-quiet"}`}>{label}</button>)}</div>
    {tab === "staff" && <StaffTab />}{tab === "slots" && <SlotsTab />}{tab === "settings" && <SettingsTab />}{tab === "logs" && <LogsTab />}
  </div>;
}

