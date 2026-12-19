import { Stethoscope } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";
import { Button, buttonClass, Empty, Failure, Field, Loading } from "../../components/ui";
import { useLang } from "../../contexts/LangContext";
import { useApi } from "../../hooks/useApi";
import { api } from "../../services/api";
import type { Department, Doctor, Specialization } from "../../types";

export default function Doctors() {
  const { t, pick, date } = useLang();
  const [q, setQ] = useState(""); const [dept, setDept] = useState(""); const [spec, setSpec] = useState(""); const [day, setDay] = useState("");
  const { data: departments } = useApi(() => api<Department[]>("/departments"), []);
  const { data: specs } = useApi(() => api<Specialization[]>("/specializations"), []);
  const { data, error, loading, reload } = useApi(() => api<Doctor[]>("/doctors", { query: { q, department_id: dept, specialization_id: spec, available_on: day } }), [q, dept, spec, day]);
  const filtered = q || dept || spec || day;
  return <div className="mx-auto max-w-6xl px-4 py-8">
    <h1 className="text-3xl font-bold">{t("doctorsTitle")}</h1>
    <div className="mt-5 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
      <Field label={t("searchName")}>{(p) => <input {...p} className="field" value={q} onChange={(e) => setQ(e.target.value)} />}</Field>
      <Field label={t("department")}>{(p) => <select {...p} className="field" value={dept} onChange={(e) => setDept(e.target.value)}><option value="">{t("allDepts")}</option>{departments?.map((d) => <option key={d.id} value={d.id}>{pick(d.name_en, d.name_th)}</option>)}</select>}</Field>
      <Field label={t("specialization")}>{(p) => <select {...p} className="field" value={spec} onChange={(e) => setSpec(e.target.value)}><option value="">{t("allSpecs")}</option>{specs?.map((s) => <option key={s.id} value={s.id}>{pick(s.name_en, s.name_th)}</option>)}</select>}</Field>
      <Field label={t("availableOn")}>{(p) => <input {...p} type="date" className="field" value={day} onChange={(e) => setDay(e.target.value)} />}</Field>
    </div>
    {filtered && <Button small variant="ghost" className="mt-2" onClick={() => { setQ(""); setDept(""); setSpec(""); setDay(""); }}>{t("clearFilters")}</Button>}
    <div className="mt-5">
      {loading && !data ? <Loading /> : error ? <Failure error={error} onRetry={reload} /> : !data?.length ? <Empty>{t("noDoctors")}</Empty> :
        <ul className="grid gap-4 md:grid-cols-2">{data.map((d) => <li key={d.id} className="card flex flex-col p-4">
          <div className="flex gap-3"><span className="h-fit rounded-lg bg-blue-soft p-2 text-blue"><Stethoscope className="h-5 w-5" aria-hidden /></span>
            <div className="min-w-0"><h2 className="text-lg font-semibold">{pick(d.full_name, d.full_name_th)}</h2><p>{pick(d.department.name_en, d.department.name_th)}</p>
              <p className="text-sm text-quiet">{d.specializations.map((s) => pick(s.name_en, s.name_th)).join(", ")}</p></div></div>
          <div className="mt-3 flex flex-1 flex-wrap items-end justify-between gap-2">
            <p className="text-sm">{d.next_available_dates?.length ? <>{t("nextOpen")}: {d.next_available_dates.slice(0, 3).map((x) => date(x, { day: "numeric", month: "short" })).join(", ")}<br /><span className="text-quiet tnum">{d.available_slot_count} {t("openTimes")}</span></> : t("noTimes")}</p>
            <Link to={`/book?doctor=${d.id}`} className={buttonClass("secondary", true)}>{t("seeTimes")}</Link>
          </div>
        </li>)}</ul>}
    </div>
  </div>;
}
