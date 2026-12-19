import { CalendarPlus, FileText, MessageCircle } from "lucide-react";
import { Link } from "react-router-dom";
import { fromAppointment, Slip } from "../../components/Slip";
import { buttonClass, Empty, Failure, Loading } from "../../components/ui";
import { useAuth } from "../../contexts/AuthContext";
import { useLang } from "../../contexts/LangContext";
import { useApi } from "../../hooks/useApi";
import { api } from "../../services/api";
import type { Appointment } from "../../types";

export default function Portal() {
  const { user } = useAuth();
  const { t, pick } = useLang();
  const patient = user?.patient;
  const { data, error, loading, reload } = useApi(() => (patient ? api<Appointment[]>("/appointments/me", { query: { scope: "upcoming" } }) : Promise.resolve([])), [patient?.id]);
  if (!patient) return <div className="mx-auto max-w-3xl px-4 py-10">
    <h1 className="text-3xl font-bold">{t("finishTitle")}</h1>
    <p className="mt-2">{t("finishBody")}</p>
    <div className="mt-5 flex flex-wrap gap-3">
      <Link to="/chat" className={buttonClass()}><MessageCircle className="h-4 w-4" aria-hidden />{t("finishChat")}</Link>
      <Link to="/register" className={buttonClass("secondary")}><FileText className="h-4 w-4" aria-hidden />{t("finishForm")}</Link>
    </div>
  </div>;
  const next = data?.[0];
  return <div className="mx-auto max-w-6xl px-4 py-8">
    <div className="flex flex-wrap items-baseline justify-between gap-2">
      <h1 className="text-3xl font-bold">{t("hello")}, {patient.full_name}</h1>
      <span className="text-quiet">{t("yourId")} <span className="font-display font-semibold text-ink tnum">{patient.patient_code}</span></span>
    </div>
    <div className="mt-6 grid gap-8 lg:grid-cols-[minmax(0,1fr)_320px]">
      <section>
        <h2 className="mb-3 text-xl font-semibold">{t("nextVisit")}</h2>
        {loading ? <Loading /> : error ? <Failure error={error} onRetry={reload} /> : next ? <Slip printable data={fromAppointment(next, pick)} /> : <Empty>{t("noUpcoming")}</Empty>}
        {data && data.length > 1 && <Link to="/appointments" className="mt-3 inline-block font-medium text-blue hover:underline">{t("viewAll")} ({data.length})</Link>}
      </section>
      <section className="space-y-2">
        <Link to="/chat" className={`${buttonClass()} w-full`}><MessageCircle className="h-4 w-4" aria-hidden />{t("askMedora")}</Link>
        <Link to="/book" className={`${buttonClass("secondary")} w-full`}><CalendarPlus className="h-4 w-4" aria-hidden />{t("bookOne")}</Link>
        <Link to="/appointments" className={`${buttonClass("secondary")} w-full`}>{t("viewAll")}</Link>
      </section>
    </div>
  </div>;
}
