import { CalendarDays, Home, Menu, MessageCircle, Search, UserRound, X } from "lucide-react";
import { useState } from "react";
import { Link, NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import { AnimatedMedora } from "../components/AnimatedMedora";
import { buttonClass, LangSwitch } from "../components/ui";
import { useAuth } from "../contexts/AuthContext";
import { useLang } from "../contexts/LangContext";

export function PublicLayout() {
  const { user, logout } = useAuth();
  const { t, lang } = useLang();
  const navigate = useNavigate();
  const { pathname } = useLocation();
  const [open, setOpen] = useState(false);
  const patient = user?.role === "patient";
  const staff = user && !patient;
  const links = [
    ...(!patient ? [{ to: "/", label: t("navHome"), Icon: Home }] : []),
    { to: "/chat", label: t("navChat"), Icon: MessageCircle },
    { to: "/doctors", label: t("navDoctors"), Icon: Search },
    { to: "/appointments", label: t("navAppointments"), Icon: CalendarDays },
    { to: "/profile", label: t("navProfile"), Icon: UserRound },
  ];
  const assistant = pathname === "/" || pathname === "/chat";
  const linkClass = ({ isActive }: { isActive: boolean }) => `medora-nav-link ${isActive ? "medora-nav-active" : ""}`;
  const out = async () => { await logout(); navigate("/"); };
  return <div className="flex min-h-screen flex-col">
    <header className="medora-nav sticky top-0 z-20 bg-white/95 backdrop-blur print:hidden">
      <div className="mx-auto flex h-16 max-w-6xl items-center justify-between gap-3 px-4">
        <Link to="/" className="medora-brand" aria-label="Medora"><AnimatedMedora compact />Medora</Link>
        <nav className="hidden items-center gap-1 lg:flex" aria-label={t("menu")}>{links.map((l) => <NavLink key={l.to} to={l.to} className={linkClass}>{l.label}</NavLink>)}</nav>
        <div className="flex items-center gap-2">
          <LangSwitch />
          <div className="hidden items-center gap-2 lg:flex">
            {user ? <button type="button" onClick={out} className={buttonClass("secondary", true)}>{t("logOut")}</button>
              : <><Link to="/login" className={buttonClass("ghost", true)}>{t("logIn")}</Link><Link to="/signup" className={buttonClass("primary", true)}>{t("createAccount")}</Link></>}
            {staff && <Link to="/staff" className={buttonClass("ghost", true)}>{t("staffPortal")}</Link>}
          </div>
          <button type="button" aria-label={t("menu")} aria-expanded={open} onClick={() => setOpen(!open)} className="rounded-lg p-2 text-ink hover:bg-wash lg:hidden">{open ? <X aria-hidden /> : <Menu aria-hidden />}</button>
        </div>
      </div>
      {open && <nav className="grid gap-1 border-t border-line px-4 py-3 lg:hidden" aria-label={t("menu")} onClick={() => setOpen(false)}>
        {links.map((l) => <NavLink key={l.to} to={l.to} className={linkClass}><l.Icon className="h-4 w-4" aria-hidden />{l.label}</NavLink>)}
        {user ? <button type="button" onClick={out} className={buttonClass("secondary", true)}>{t("logOut")}</button>
          : <div className="grid grid-cols-2 gap-2"><Link to="/login" className={buttonClass("secondary", true)}>{t("logIn")}</Link><Link to="/signup" className={buttonClass("primary", true)}>{t("createAccount")}</Link></div>}
      </nav>}
    </header>
    <main className="flex-1"><Outlet /></main>
    <footer className={`border-t print:hidden ${assistant ? "medora-footer" : "border-line bg-wash"}`}>
      <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-2 px-4 py-4 text-sm text-quiet">
        <span>{t("footer")}</span><div className="flex flex-wrap gap-4">
          {patient && <><Link to="/portal" className="font-medium hover:underline">{lang === "th" ? "พอร์ทัลผู้ป่วย" : "Patient portal"}</Link><Link to="/book" className="font-medium hover:underline">{t("navBook")}</Link></>}
          <Link to={staff ? "/staff" : "/staff/login"} className="font-medium hover:underline">{t("staffPortal")}</Link>
        </div>
      </div>
    </footer>
  </div>;
}
