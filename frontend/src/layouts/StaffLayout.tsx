import { BedDouble, Bot, Building2, CalendarDays, CalendarRange, ChartColumn, LayoutDashboard, LogOut, Menu, PanelLeftClose, PanelLeftOpen, Settings, Stethoscope, Users, X } from "lucide-react";
import { useState } from "react";
import { Link, Navigate, NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import { LangSwitch, Loading, Logo } from "../components/ui";
import { useAuth } from "../contexts/AuthContext";
import { useLang } from "../contexts/LangContext";
import "../dashboard.css";

function DashboardSidebar({ admin, name, collapsed, open, onToggle, onClose, onLogout }: {
  admin: boolean; name?: string; collapsed: boolean; open: boolean; onToggle: () => void; onClose: () => void; onLogout: () => void;
}) {
  const { t, pick } = useLang();
  const items = [
    { to: "/staff", end: true, label: t("sDashboard"), Icon: LayoutDashboard },
    { to: "/staff/patients", label: t("sPatients"), Icon: Users },
    { to: "/staff/doctors", label: t("sDoctors"), Icon: Stethoscope },
    { to: "/staff/departments", label: t("sDepartments"), Icon: Building2 },
    { to: "/staff/appointments", label: t("sAppointments"), Icon: CalendarDays },
    { to: "/staff/calendar", label: t("sCalendar"), Icon: CalendarRange },
    { to: "/staff/beds", label: pick("Bed management", "จัดการเตียง"), Icon: BedDouble },
    { to: "/staff/analytics", label: pick("Analytics", "การวิเคราะห์"), Icon: ChartColumn },
    ...(admin ? [{ to: "/staff/admin?tab=settings", label: pick("Settings", "การตั้งค่า"), Icon: Settings }] : []),
  ];
  const toggleLabel = collapsed ? pick("Expand sidebar", "ขยายแถบด้านข้าง") : pick("Collapse sidebar", "ย่อแถบด้านข้าง");
  return <aside className={`dashboard-sidebar ${open ? "is-open" : ""}`} id="staff-sidebar">
    <div className="dashboard-sidebar-brand"><Link to="/staff" aria-label="Medora"><Logo /></Link>
      <button className="dashboard-desktop-toggle" type="button" title={toggleLabel} aria-label={toggleLabel} onClick={onToggle}>{collapsed ? <PanelLeftOpen size={19} /> : <PanelLeftClose size={19} />}</button>
      <button className="dashboard-mobile-close" type="button" aria-label={pick("Close navigation", "ปิดเมนู")} onClick={onClose}><X size={20} /></button>
    </div>
    <nav aria-label={t("menu")}>
      {items.map(({ to, end, label, Icon }) => <NavLink key={to} to={to} end={end} title={label} aria-label={label} onClick={onClose}>
        <Icon size={19} aria-hidden /><span>{label}</span></NavLink>)}
      <Link to="/login" state={{ from: "/chat" }} title={pick("Medora AI Chatbot", "แชตบอต Medora AI")} aria-label={pick("Medora AI Chatbot", "แชตบอต Medora AI")} onClick={onClose}>
        <Bot size={19} aria-hidden /><span>{pick("Medora AI Chatbot", "แชตบอต Medora AI")}</span></Link>
    </nav>
    <div className="dashboard-sidebar-account">
      <div className="dashboard-account-name"><strong>{name}</strong><span>{admin ? t("roleAdmin") : t("roleStaff")}</span></div>
      <button type="button" onClick={onLogout} title={t("logOut")} aria-label={t("logOut")}><LogOut size={18} aria-hidden /><span>{t("logOut")}</span></button>
    </div>
  </aside>;
}

export function StaffLayout() {
  const { user, ready, logout, expired } = useAuth();
  const { pick } = useLang();
  const navigate = useNavigate();
  const location = useLocation();
  const [collapsed, setCollapsed] = useState(false);
  const [open, setOpen] = useState(false);
  if (!ready) return <div className="p-6"><Loading /></div>;
  if (!user) return <Navigate to="/staff/login" state={{ from: location.pathname, expired }} replace />;
  if (user.role === "patient") return <Navigate to="/portal" replace />;

  return <div className={`dashboard-shell ${collapsed ? "is-collapsed" : ""}`} onKeyDown={(event) => { if (event.key === "Escape") setOpen(false); }}>
    <div className="dashboard-mobile-header">
      <button type="button" onClick={() => setOpen(!open)} aria-label={pick("Open navigation", "เปิดเมนู")} aria-expanded={open} aria-controls="staff-sidebar"><Menu size={22} /></button>
      <Link to="/staff" aria-label="Medora"><Logo /></Link>
      <LangSwitch />
    </div>
    {open && <button type="button" className="dashboard-backdrop" aria-label={pick("Close navigation", "ปิดเมนู")} onClick={() => setOpen(false)} />}
    <DashboardSidebar admin={user.role === "admin"} name={user.staff?.full_name} collapsed={collapsed} open={open}
      onToggle={() => setCollapsed(!collapsed)} onClose={() => setOpen(false)} onLogout={async () => { await logout(); navigate("/staff/login"); }} />
    <div className="dashboard-shell-content">
      <header className="dashboard-desktop-header"><span>{pick("Staff portal", "พอร์ทัลเจ้าหน้าที่")}</span><LangSwitch /></header>
      <main className="dashboard-main"><Outlet /></main>
    </div>
  </div>;
}
