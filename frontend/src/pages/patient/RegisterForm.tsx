import { FormEvent, useState } from "react";
import { Navigate, useNavigate } from "react-router-dom";
import { Button, Field, Note } from "../../components/ui";
import { useAuth } from "../../contexts/AuthContext";
import { useLang } from "../../contexts/LangContext";
import { useApi } from "../../hooks/useApi";
import { api, ApiError } from "../../services/api";
import type { Department } from "../../types";

export interface RegistrationValues { full_name: string; date_of_birth: string; gender: string; phone: string; email: string; preferred_language: string; reason_for_visit: string; preferred_department_id: string }
export const emptyRegistration = (email = "", language = "en"): RegistrationValues => ({ full_name: "", date_of_birth: "", gender: "", phone: "", email, preferred_language: language, reason_for_visit: "", preferred_department_id: "" });
export const registrationBody = (v: RegistrationValues) => ({ ...v, gender: v.gender || null, preferred_department_id: v.preferred_department_id ? Number(v.preferred_department_id) : null });

export function RegistrationFields({ values, set, fieldError, full = true }: { values: RegistrationValues; set: (k: keyof RegistrationValues, v: string) => void; fieldError: (k: string) => string | undefined; full?: boolean }) {
  const { t, pick } = useLang();
  const { data: departments } = useApi(() => api<Department[]>("/departments"), []);
  return <div className="grid gap-4 sm:grid-cols-2">
    <div className="sm:col-span-2"><Field label={t("fullName")} error={fieldError("full_name")}>{(p) => <input {...p} required className="field" autoComplete="name" value={values.full_name} onChange={(e) => set("full_name", e.target.value)} />}</Field></div>
    <Field label={t("dob")} error={fieldError("date_of_birth")}>{(p) => <input {...p} required type="date" className="field" value={values.date_of_birth} onChange={(e) => set("date_of_birth", e.target.value)} />}</Field>
    <Field label={t("gender")} error={fieldError("gender")}>{(p) => <select {...p} className="field" value={values.gender} onChange={(e) => set("gender", e.target.value)}><option value="">{t("genderNone")}</option><option value="male">{t("male")}</option><option value="female">{t("female")}</option><option value="other">{t("other")}</option></select>}</Field>
    <Field label={t("phone")} error={fieldError("phone")}>{(p) => <input {...p} required type="tel" className="field" autoComplete="tel" value={values.phone} onChange={(e) => set("phone", e.target.value)} />}</Field>
    <Field label={t("email")} error={fieldError("email")}>{(p) => <input {...p} required type="email" className="field" value={values.email} onChange={(e) => set("email", e.target.value)} />}</Field>
    <Field label={t("prefLang")} error={fieldError("preferred_language")}>{(p) => <select {...p} className="field" value={values.preferred_language} onChange={(e) => set("preferred_language", e.target.value)}><option value="en">{t("english")}</option><option value="th">{t("thai")}</option></select>}</Field>
    {full && <><Field label={t("prefDept")}>{(p) => <select {...p} required className="field" value={values.preferred_department_id} onChange={(e) => set("preferred_department_id", e.target.value)}><option value="" />{departments?.map((d) => <option key={d.id} value={d.id}>{pick(d.name_en, d.name_th)}</option>)}</select>}</Field>
    <div className="sm:col-span-2"><Field label={t("reason")} error={fieldError("reason_for_visit")}>{(p) => <input {...p} required className="field" value={values.reason_for_visit} onChange={(e) => set("reason_for_visit", e.target.value)} />}</Field></div></>}
  </div>;
}

export default function RegisterForm() {
  const { user, refresh } = useAuth();
  const { t, err, lang } = useLang();
  const navigate = useNavigate();
  const [values, setValues] = useState(() => emptyRegistration(user?.email ?? "", lang));
  const [error, setError] = useState<ApiError | null>(null);
  const [busy, setBusy] = useState(false);
  if (user?.patient) return <Navigate to="/portal" replace />;
  const submit = async (e: FormEvent) => {
    e.preventDefault(); setBusy(true); setError(null);
    try { await api("/patients/me/registration", { body: registrationBody(values) }); await refresh(); navigate("/portal"); }
    catch (x) { setError(x as ApiError); } finally { setBusy(false); }
  };
  const fieldError = (k: string) => (error?.details?.field === k ? err(error) : undefined);
  return <div className="mx-auto max-w-2xl px-4 py-8">
    <h1 className="text-3xl font-bold">{t("finishTitle")}</h1>
    <form onSubmit={submit} className="mt-6 space-y-5">
      {error && !error.details?.field && <Note>{err(error)}</Note>}
      <RegistrationFields values={values} set={(k, v) => setValues({ ...values, [k]: v })} fieldError={fieldError} />
      <Button type="submit" busy={busy}>{t("registerSubmit")}</Button>
    </form>
  </div>;
}
