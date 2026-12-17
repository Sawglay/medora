import { ArrowDownRight, ArrowUpRight, BedDouble, CalendarCheck, CalendarClock, CalendarDays, CalendarX, HeartPulse } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";
import { useLang } from "../contexts/LangContext";
import type { AppointmentMetric, BedCapacity, DashboardData, DashboardPeriod } from "../types";
import { Empty, Table } from "./ui";

export const metrics = [
  { key: "today", label: "kToday", Icon: CalendarDays },
  { key: "upcoming", label: "kUpcoming", Icon: CalendarClock },
  { key: "completed", label: "kCompleted", Icon: CalendarCheck },
  { key: "cancelled", label: "kCancelled", Icon: CalendarX },
] as const;

export function StatCard({ metric, value, selected, onClick }: {
  metric: AppointmentMetric; value: number; selected: boolean; onClick: () => void;
}) {
  const { t, lang } = useLang();
  const { label, Icon } = metrics.find((item) => item.key === metric)!;
  return <button type="button" className="dashboard-stat" aria-pressed={selected} onClick={onClick}>
    <span className={`dashboard-stat-icon ${metric === "cancelled" ? "warning" : ""}`}><Icon size={17} aria-hidden /></span>
    <ArrowDownRight size={15} className="dashboard-stat-arrow" aria-hidden />
    <strong>{value.toLocaleString(lang)}</strong>
    <span>{t(label)}</span>
  </button>;
}

function CapacityDetails({ capacity }: { capacity: BedCapacity }) {
  const { pick, lang } = useLang();
  return <dl className="dashboard-capacity-details">
    {[[pick("Total beds", "เตียงทั้งหมด"), capacity.total], [pick("Occupied", "กำลังใช้งาน"), capacity.occupied],
      [pick("Available", "เตียงว่าง"), capacity.total - capacity.occupied]].map(([label, value]) =>
      <div key={label}><dt>{label}</dt><dd>{value.toLocaleString(lang)}</dd></div>)}
  </dl>;
}

export function ICUCapacityCard({ capacity }: { capacity: BedCapacity }) {
  const { pick } = useLang();
  const percent = capacity.total ? Math.round(capacity.occupied * 100 / capacity.total) : 0;
  return <section className="dashboard-panel">
    <header className="dashboard-panel-heading"><h2><HeartPulse size={18} aria-hidden />{pick("ICU capacity", "ความจุหอผู้ป่วยวิกฤต")}</h2>
      <Link to="/staff/beds" aria-label={pick("View bed wards", "ดูหอผู้ป่วย")}><ArrowUpRight size={18} /></Link></header>
    {capacity.wards ? <>
      <p className="dashboard-feature-number">{capacity.total ? `${percent}%` : "—"} <small>{pick("Occupied", "กำลังใช้งาน")}</small></p>
      <div className="dashboard-icu-track" aria-hidden><span style={{ width: `${percent}%` }} /></div>
      <CapacityDetails capacity={capacity} />
    </> : <>
      <div className="dashboard-icu-track" aria-hidden />
      <p className="dashboard-hint">{pick("No ICU wards have been recorded.", "ยังไม่มีข้อมูลหอผู้ป่วยวิกฤต")}</p>
    </>}
  </section>;
}

export function BedCapacityGauge({ capacity }: { capacity: BedCapacity }) {
  const { pick } = useLang();
  const percent = capacity.total ? Math.round(capacity.occupied * 100 / capacity.total) : 0;
  return <section className="dashboard-panel">
    <header className="dashboard-panel-heading"><h2><BedDouble size={18} aria-hidden />{pick("Hospital bed capacity", "ความจุเตียงโรงพยาบาล")}</h2>
      <Link to="/staff/beds" aria-label={pick("View bed wards", "ดูหอผู้ป่วย")}><ArrowUpRight size={18} /></Link></header>
    <div className="dashboard-gauge">
      <div className="dashboard-gauge-ring" style={{ background: `conic-gradient(from 270deg, #268e8e ${percent / 2}%, #e8edf0 0 50%, transparent 0)` }} aria-hidden />
      <div>
        <strong aria-hidden={!capacity.total}>{capacity.total ? `${percent}%` : "—"}</strong>
        <span>{capacity.total ? pick("Occupied", "กำลังใช้งาน") : capacity.wards ? pick("No beds recorded", "ยังไม่มีเตียง") : pick("No wards recorded", "ยังไม่มีข้อมูลหอผู้ป่วย")}</span>
      </div>
    </div>
    {capacity.wards > 0 && <CapacityDetails capacity={capacity} />}
  </section>;
}

export function PatientDemographicsChart({ rows, department }: { rows: DashboardData["demographics"]; department: string }) {
  const { pick, lang, t } = useLang();
  const ages = { infants: pick("Infants (0–2)", "ทารก (0–2)"), children: pick("Children (3–12)", "เด็ก (3–12)"),
    teenagers: pick("Teenagers (13–19)", "วัยรุ่น (13–19)"), adults: pick("Adults (20–64)", "ผู้ใหญ่ (20–64)"), elderly: pick("Older adults (65+)", "ผู้สูงอายุ (65+)") };
  const genders = [["male", pick("Male", "ชาย")], ["female", pick("Female", "หญิง")], ["other", pick("Other or unspecified", "อื่น ๆ หรือไม่ระบุ")]] as const;
  const count = (row: DashboardData["demographics"][number]) => row.male + row.female + row.other;
  const total = rows.reduce((sum, row) => sum + count(row), 0);
  const max = Math.max(1, ...rows.map(count));
  return <section className="dashboard-panel">
    <header className="dashboard-panel-heading"><h2>{pick("Patient demographics", "ข้อมูลประชากรผู้ป่วย")}</h2>
      <Link to={department ? `/staff/patients?department_id=${department}` : "/staff/patients"} aria-label={t("sPatients")}><ArrowUpRight size={18} /></Link></header>
    <p className="dashboard-feature-number">{total.toLocaleString(lang)} <small>{t("kTotalPatients")}</small></p>
    {total ? <>
      <div className="dashboard-legend">{genders.map(([key, label]) => <span key={key}><i className={key} />{label}</span>)}</div>
      <div className="dashboard-bars">{rows.map((row) => <div key={row.age_group}>
        <div className="dashboard-bar-label"><span>{ages[row.age_group]}</span><strong>{count(row).toLocaleString(lang)}</strong></div>
        <div className="dashboard-bar" aria-label={genders.map(([key, label]) => `${label} ${row[key]}`).join(", ")} role="img">
          {genders.map(([key]) => <span key={key} className={key} style={{ width: `${row[key] * 100 / max}%` }} />)}
        </div>
      </div>)}</div>
    </> : <Empty>{t("noResults")}</Empty>}
  </section>;
}

export function DoctorAvailabilityCard({ rows }: { rows: DashboardData["doctors"] }) {
  const { pick, t } = useLang();
  const total = rows.reduce((sum, row) => sum + row.total, 0);
  const available = rows.reduce((sum, row) => sum + row.available, 0);
  return <section className="dashboard-panel">
    <header className="dashboard-panel-heading"><h2>{pick("Doctor availability", "ความพร้อมของแพทย์")}</h2>
      <Link to="/staff/doctors" aria-label={t("sDoctors")}><ArrowUpRight size={18} /></Link></header>
    <dl className="dashboard-capacity-details doctors">
      {[[pick("Total", "ทั้งหมด"), total], [pick("Available", "พร้อมรับนัด"), available], [pick("Unavailable", "ไม่พร้อมรับนัด"), total - available]].map(([label, value]) =>
        <div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}
    </dl>
    <p className="dashboard-hint">{pick("Available means a doctor has an open appointment slot right now.", "พร้อมรับนัดหมายถึงแพทย์มีช่วงเวลานัดว่างในขณะนี้")}</p>
    {total ? <ul className="dashboard-doctor-list">{rows.filter((row) => row.total > 0).map((row) =>
      <li key={row.id}><span>{pick(row.name_en, row.name_th)}</span><strong>{row.available} / {row.total}</strong></li>)}</ul> : <Empty>{t("noDoctors")}</Empty>}
  </section>;
}

export function AppointmentAnalyticsChart({ rows, period, onPeriod, onSelect }: {
  rows: DashboardData["trend"]; period: DashboardPeriod; onPeriod: (period: DashboardPeriod) => void; onSelect: (day: string) => void;
}) {
  const { pick, t, date } = useLang();
  const [showTable, setShowTable] = useState(false);
  const [focused, setFocused] = useState<string | null>(null);
  const max = Math.max(1, ...rows.map((row) => row.total));
  const active = rows.find((row) => row.date === focused);
  const format = (day: string) => date(day, period === "month" ? { month: "short", year: "numeric" } : { day: "numeric", month: "short" });
  return <section className="dashboard-panel" id="appointment-analytics">
    <header className="dashboard-panel-heading"><h2>{pick("Appointment trends", "แนวโน้มการนัดหมาย")}</h2>
      <select aria-label={pick("Group trend by", "จัดกลุ่มแนวโน้ม")} className="field dashboard-period" value={period} onChange={(event) => onPeriod(event.target.value as DashboardPeriod)}>
        <option value="day">{pick("Daily", "รายวัน")}</option><option value="week">{pick("Weekly", "รายสัปดาห์")}</option><option value="month">{pick("Monthly", "รายเดือน")}</option>
      </select></header>
    <div className="dashboard-chart-tools"><span role="status">{active ? `${format(active.date)} · ${active.total}` : pick("Select a bar to view appointments", "เลือกแท่งเพื่อดูการนัดหมาย")}</span>
      <button type="button" onClick={() => setShowTable(!showTable)}>{showTable ? t("showChart") : t("showTable")}</button></div>
    {!rows.some((row) => row.total) ? <Empty>{t("noResults")}</Empty> : showTable ?
      <div className="dashboard-trend-table"><Table head={[t("date"), t("total"), t("kCompleted"), t("kCancelled")]}>
        {rows.map((row) => <tr key={row.date}><td><button type="button" onClick={() => onSelect(row.date)}>{format(row.date)}</button></td><td>{row.total}</td><td>{row.completed}</td><td>{row.cancelled}</td></tr>)}
      </Table></div> : <>
        <div className="dashboard-trend-scroll"><div className="dashboard-trend" style={{ minWidth: Math.max(0, rows.length * 14) }}>
          {rows.map((row) => <button key={row.date} type="button" aria-label={`${format(row.date)}: ${row.total}`} title={`${format(row.date)}: ${row.total} · ${t("kCompleted")} ${row.completed} · ${t("kCancelled")} ${row.cancelled}`}
            onFocus={() => setFocused(row.date)} onBlur={() => setFocused(null)} onMouseEnter={() => setFocused(row.date)} onMouseLeave={() => setFocused(null)}
            onClick={() => onSelect(row.date)}><span style={{ height: `max(2px, ${row.total * 100 / max}%)` }} /></button>)}
        </div></div>
        <div className="dashboard-chart-axis"><span>{format(rows[0].date)}</span><span>{format(rows[rows.length - 1].date)}</span></div>
      </>}
  </section>;
}

export function DepartmentAnalyticsChart({ rows, unassigned, selected, onSelect }: {
  rows: DashboardData["departments"]; unassigned: number; selected: string; onSelect: (department: string) => void;
}) {
  const { pick } = useLang();
  const max = Math.max(1, unassigned, ...rows.map((row) => row.count));
  return <section className="dashboard-panel">
    <header className="dashboard-panel-heading"><h2>{pick("Patients by department", "ผู้ป่วยตามแผนก")}</h2></header>
    <p className="dashboard-hint">{pick("Preferred department from each patient’s latest registration.", "แผนกที่เลือกในการลงทะเบียนครั้งล่าสุดของผู้ป่วยแต่ละราย")}</p>
    <div className="dashboard-bars dashboard-department-bars">
      {rows.map((row) => <button type="button" key={row.id} aria-pressed={selected === String(row.id)} onClick={() => onSelect(selected === String(row.id) ? "" : String(row.id))}>
        <span className="dashboard-bar-label"><span>{pick(row.name_en, row.name_th)}</span><strong>{row.count}</strong></span>
        <span className="dashboard-bar"><span className="male" style={{ width: `${row.count * 100 / max}%` }} /></span>
      </button>)}
      <div><div className="dashboard-bar-label"><span>{pick("No preferred department", "ไม่ได้เลือกแผนก")}</span><strong>{unassigned}</strong></div>
        <div className="dashboard-bar"><span className="other" style={{ width: `${unassigned * 100 / max}%` }} /></div></div>
    </div>
  </section>;
}
