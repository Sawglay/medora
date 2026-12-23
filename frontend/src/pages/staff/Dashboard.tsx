import { Activity, Filter, RefreshCw, Search, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import {
  AppointmentAnalyticsChart, BedCapacityGauge, DepartmentAnalyticsChart, DoctorAvailabilityCard,
  ICUCapacityCard, metrics, PatientDemographicsChart, StatCard,
} from "../../components/DashboardCards";
import { ALL_STATUSES, Button, Empty, Failure, Field, Loading, Note, Pagination, statusKey, StatusBadge, Table } from "../../components/ui";
import { useLang } from "../../contexts/LangContext";
import { useApi } from "../../hooks/useApi";
import { api } from "../../services/api";
import type { Appointment, AppointmentMetric, DashboardData, DashboardPeriod, Department, Paged } from "../../types";

interface DateRange { from: string; to: string }
const blankRange = { from: "", to: "" };

function DashboardHeader({ analytics, loading, onRefresh }: { analytics: boolean; loading: boolean; onRefresh: () => void }) {
  const { pick } = useLang();
  return <header className="dashboard-heading">
    <div><p><Activity size={16} aria-hidden />{pick("Hospital operations", "การดำเนินงานโรงพยาบาล")}</p>
      <h1>{analytics ? pick("Hospital analytics", "การวิเคราะห์โรงพยาบาล") : pick("Hospital dashboard", "แดชบอร์ดโรงพยาบาล")}</h1></div>
    <Button variant="secondary" onClick={onRefresh} disabled={loading}><RefreshCw size={16} aria-hidden />{pick("Refresh", "รีเฟรช")}</Button>
  </header>;
}

function RecentAppointmentsTable({ department, range, metric, revision, onClear }: {
  department: string; range: DateRange; metric: AppointmentMetric | null; revision: number; onClear: () => void;
}) {
  const { t, pick, date } = useLang();
  const [draft, setDraft] = useState("");
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState("");
  const [page, setPage] = useState(1);
  const scope = metric === "today" || metric === "upcoming" ? metric : undefined;
  const currentStatus = status || (metric === "completed" || metric === "cancelled" ? metric : "");
  const { data, error, loading, reload } = useApi(() => api<Paged<Appointment>>("/appointments", { query: {
    q: search, status: currentStatus, scope, department_id: department, date_from: scope ? "" : range.from,
    date_to: scope ? "" : range.to, page, page_size: 8, recent: true,
  } }), [department, range.from, range.to, scope, currentStatus, search, page, revision]);

  return <section className="dashboard-panel">
    <header className="dashboard-panel-heading">
      <h2>{metric ? t(metrics.find(({ key }) => key === metric)!.label) : pick("Recent appointments", "การนัดหมายล่าสุด")}</h2>
      <Link to="/staff/appointments">{pick("Manage appointments", "จัดการการนัดหมาย")}</Link>
    </header>
    <div className="dashboard-table-controls">
      <form onSubmit={(event) => { event.preventDefault(); setSearch(draft.trim()); setPage(1); }}>
        <Field label={t("searchAppts")}>{(props) => <input {...props} className="field" type="search" value={draft} onChange={(event) => setDraft(event.target.value)} />}</Field>
        <Button type="submit" variant="secondary"><Search size={16} aria-hidden />{pick("Search", "ค้นหา")}</Button>
      </form>
      {metric !== "completed" && metric !== "cancelled" && <Field label={t("status")}>{(props) => <select {...props} className="field" value={status} onChange={(event) => { setStatus(event.target.value); setPage(1); }}>
        <option value="">{t("allStatuses")}</option>{ALL_STATUSES.map((value) => <option key={value} value={value}>{t(statusKey(value))}</option>)}</select>}</Field>}
      {(metric || range.from || range.to) && <Button variant="ghost" onClick={onClear}><X size={16} aria-hidden />{pick("Reset table selection", "ล้างตัวกรองตาราง")}</Button>}
    </div>
    {loading && !data ? <Loading /> : error ? <Failure error={error} onRetry={reload} /> : !data?.items.length ? <Empty>{t("noResults")}</Empty> :
      <><Table head={[t("patient"), t("yourId"), t("doctor"), t("department"), t("date"), t("time"), t("status")]}>
        {data.items.map((row) => <tr key={row.id}>
          <td><Link to={`/staff/appointments?q=${encodeURIComponent(row.appointment_code)}`}>{row.patient_name}</Link></td>
          <td className="tnum">{row.patient_code}</td><td>{pick(row.doctor_name, row.doctor_name_th)}</td>
          <td>{pick(row.department_en, row.department_th)}</td><td>{date(row.date)}</td><td className="tnum">{row.time}</td><td><StatusBadge status={row.status} /></td>
        </tr>)}
      </Table><Pagination page={page} pageSize={data.page_size} total={data.total} onPage={setPage} /></>}
  </section>;
}

function periodRange(start: string, period: DashboardPeriod): DateRange {
  const end = new Date(`${start}T00:00:00Z`);
  if (period === "month") end.setUTCMonth(end.getUTCMonth() + 1, 0);
  if (period === "week") end.setUTCDate(end.getUTCDate() + 6);
  return { from: start, to: end.toISOString().slice(0, 10) };
}

export default function Dashboard({ analytics = false }: { analytics?: boolean }) {
  const { t, pick } = useLang();
  const [draft, setDraft] = useState<DateRange>(blankRange);
  const [range, setRange] = useState<DateRange>(blankRange);
  const [department, setDepartment] = useState("");
  const [period, setPeriod] = useState<DashboardPeriod>("day");
  const [metric, setMetric] = useState<AppointmentMetric | null>(null);
  const [bucket, setBucket] = useState<DateRange | null>(null);
  const [revision, setRevision] = useState(0);
  const [invalidRange, setInvalidRange] = useState(false);
  const records = useRef<HTMLDivElement>(null);
  const { data: departments, error: departmentError, reload: reloadDepartments } = useApi(() => api<Department[]>("/departments"), []);
  const { data, error, loading, reload } = useApi(() => api<DashboardData>("/stats/dashboard", { query: {
    date_from: range.from, date_to: range.to, department_id: department, period,
  } }), [range.from, range.to, department, period]);

  useEffect(() => {
    const refreshVisible = () => {
      if (document.visibilityState === "visible") {
        reload();
        setRevision((current) => current + 1);
      }
    };
    const timer = window.setInterval(refreshVisible, 60_000);
    window.addEventListener("focus", refreshVisible);
    return () => { window.clearInterval(timer); window.removeEventListener("focus", refreshVisible); };
  }, [reload]);

  function clearSelection() { setMetric(null); setBucket(null); }
  function showRecords() { records.current?.focus({ preventScroll: true }); records.current?.scrollIntoView({ block: "start" }); }
  function selectBucket(day: string) {
    if (!data || loading) return;
    const next = periodRange(day, period);
    setBucket({ from: data.window.from > next.from ? data.window.from : next.from, to: data.window.to < next.to ? data.window.to : next.to });
    setMetric(null);
    showRecords();
  }

  const tableRange = bucket ?? range;
  const stats = data && <div className="dashboard-stats">{metrics.map(({ key }) => <StatCard key={key} metric={key} value={data.appointments[key]} selected={metric === key}
    onClick={() => { setMetric(key); setBucket(null); showRecords(); }} />)}</div>;
  const charts = data && <div className="dashboard-grid">
    <AppointmentAnalyticsChart rows={data.trend} period={period} onPeriod={(next) => { setPeriod(next); setBucket(null); }} onSelect={selectBucket} />
    <DepartmentAnalyticsChart rows={data.departments} unassigned={data.unassigned} selected={department} onSelect={(next) => { setDepartment(next); clearSelection(); }} />
  </div>;
  return <div className="dashboard-page">
    <DashboardHeader analytics={analytics} loading={loading} onRefresh={() => { reload(); reloadDepartments(); setRevision((current) => current + 1); }} />
    <form className="dashboard-filters" onSubmit={(event) => {
      event.preventDefault();
      const invalid = Boolean(draft.from && draft.to && (draft.from > draft.to || Date.parse(draft.to) - Date.parse(draft.from) > 365 * 86_400_000));
      setInvalidRange(invalid);
      if (!invalid) { setRange(draft); clearSelection(); }
    }}>
      <Field label={t("department")}>{(props) => <select {...props} className="field" value={department} onChange={(event) => { setDepartment(event.target.value); clearSelection(); }}>
        <option value="">{t("allDepts")}</option>{departments?.map((item) => <option key={item.id} value={item.id}>{pick(item.name_en, item.name_th)}</option>)}
      </select>}</Field>
      <Field label={t("fromDate")}>{(props) => <input {...props} className="field" type="date" value={draft.from} onChange={(event) => setDraft({ ...draft, from: event.target.value })} />}</Field>
      <Field label={t("toDate")}>{(props) => <input {...props} className="field" type="date" value={draft.to} onChange={(event) => setDraft({ ...draft, to: event.target.value })} />}</Field>
      <Button type="submit" variant="secondary"><Filter size={16} aria-hidden />{pick("Apply dates", "ใช้ช่วงวันที่")}</Button>
      {(draft.from || draft.to) && <Button type="button" variant="ghost" onClick={() => { setDraft(blankRange); setRange(blankRange); setInvalidRange(false); clearSelection(); }}>{pick("Clear dates", "ล้างวันที่")}</Button>}
    </form>
    {invalidRange && <Note>{pick("Choose a date range of up to 366 days.", "เลือกช่วงวันที่ไม่เกิน 366 วัน")}</Note>}
    {Boolean(departmentError) && <Failure error={departmentError} onRetry={reloadDepartments} />}
    {loading && !data ? <Loading /> : error || !data ? <Failure error={error} onRetry={reload} /> : <>
      {analytics && stats}
      {analytics && charts}
      <div className="dashboard-grid">
        <ICUCapacityCard capacity={data.icu} /><BedCapacityGauge capacity={data.capacity} />
        <PatientDemographicsChart rows={data.demographics} department={department} /><DoctorAvailabilityCard rows={data.doctors} />
      </div>
      {!analytics && stats}
      {!analytics && charts}
      <div ref={records} tabIndex={-1} className="dashboard-records">
        <RecentAppointmentsTable key={JSON.stringify([department, tableRange, metric])} department={department} range={tableRange} metric={metric} revision={revision} onClear={() => {
          clearSelection();
          if (!bucket && !metric) { setRange(blankRange); setDraft(blankRange); }
        }} />
      </div>
    </>}
  </div>;
}

