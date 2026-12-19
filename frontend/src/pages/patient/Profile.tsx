import { FormEvent, useState } from "react";
import { Navigate } from "react-router-dom";
import { Button, Note } from "../../components/ui";
import { useAuth } from "../../contexts/AuthContext";
import { useLang } from "../../contexts/LangContext";
import { api, ApiError } from "../../services/api";
import { emptyRegistration, RegistrationFields } from "./RegisterForm";

export default function Profile() {
  const { user, refresh } = useAuth();
  const { t, err } = useLang();
  const p = user?.patient;
  const [values, setValues] = useState(() => ({ ...emptyRegistration(), full_name: p?.full_name ?? "", date_of_birth: p?.date_of_birth ?? "", gender: p?.gender ?? "", phone: p?.phone ?? "", email: p?.email ?? "", preferred_language: p?.preferred_language ?? "en" }));
  const [error, setError] = useState<ApiError | null>(null);
  const [saved, setSaved] = useState(false);
  const [busy, setBusy] = useState(false);
  if (!p) return <Navigate to="/portal" replace />;
  const submit = async (e: FormEvent) => {
    e.preventDefault(); setBusy(true); setError(null); setSaved(false);
    try {
      const { full_name, date_of_birth, phone, email, preferred_language, gender } = values;
      await api("/patients/me", { method: "PUT", body: { full_name, date_of_birth, phone, email, preferred_language, gender: gender || null } });
      await refresh(); setSaved(true);
    } catch (x) { setError(x as ApiError); } finally { setBusy(false); }
  };
  const fieldError = (k: string) => (error?.details?.field === k ? err(error) : undefined);
  return <div className="mx-auto max-w-2xl px-4 py-8">
    <h1 className="text-3xl font-bold">{t("profileTitle")}</h1>
    <p className="mt-1 text-quiet">{t("yourId")} <span className="font-semibold text-ink tnum">{p.patient_code}</span></p>
    <form onSubmit={submit} className="mt-6 space-y-5">
      {saved && <Note kind="success">{t("saved")}</Note>}
      {error && !error.details?.field && <Note>{err(error)}</Note>}
      <RegistrationFields full={false} values={values} set={(k, v) => { setSaved(false); setValues({ ...values, [k]: v }); }} fieldError={fieldError} />
      <Button type="submit" busy={busy}>{t("save")}</Button>
    </form>
  </div>;
}
