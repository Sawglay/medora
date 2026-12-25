import { FormEvent, useEffect, useState } from "react";
import { Link, Navigate, useLocation, useNavigate } from "react-router-dom";
import { Button, Field, LangSwitch, Logo, Note } from "../components/ui";
import { useAuth } from "../contexts/AuthContext";
import { useLang } from "../contexts/LangContext";
type LoginDestination = { from?: string; chatIntentKey?: string };

export function PrivacyNotice() {
  const { t } = useLang();
  return <details className="rounded-lg bg-wash px-3 py-2 text-sm"><summary className="cursor-pointer font-medium text-ink">{t("privacyTitle")}</summary><p className="mt-2">{t("privacyBody")}</p></details>;
}

function useFormState() {
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  return { error, setError, busy, setBusy };
}

export function Login() {
  const { user, login, expired } = useAuth();
  const { t, err } = useLang();
  const navigate = useNavigate();
  const location = useLocation();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const f = useFormState();
  const destination = location.state as LoginDestination | null;
  const from = destination?.from ?? "/portal";
  const chatState = destination?.chatIntentKey ? { chatIntentKey: destination.chatIntentKey } : null;
  if (user?.role === "patient") return <Navigate to={from} state={chatState} replace />;
  const submit = async (e: FormEvent) => {
    e.preventDefault(); f.setBusy(true); f.setError(null);
    try { await login(email, password, "patient"); navigate(from, { state: chatState, replace: true }); }
    catch (x) { f.setError(err(x)); } finally { f.setBusy(false); }
  };
  return <div className="mx-auto max-w-md px-4 py-10">
    <h1 className="text-3xl font-bold">{t("loginTitle")}</h1>
    <form onSubmit={submit} className="mt-6 space-y-4">
      {expired && <Note kind="info">{t("sessionExpired")}</Note>}
      {f.error && <Note>{f.error}</Note>}
      <Field label={t("email")}>{(p) => <input {...p} className="field" type="email" autoComplete="email" required value={email} onChange={(e) => setEmail(e.target.value)} />}</Field>
      <Field label={t("password")}>{(p) => <input {...p} className="field" type="password" autoComplete="current-password" required value={password} onChange={(e) => setPassword(e.target.value)} />}</Field>
      <Button type="submit" busy={f.busy} className="w-full">{t("logIn")}</Button>
    </form>
    <p className="mt-4 text-sm">{t("noAccount")} <Link to="/signup" state={destination} className="font-medium text-blue hover:underline">{t("createAccount")}</Link></p>
  </div>;
}

export function SignUp() {
  const { user, signUp } = useAuth();
  const { t, err } = useLang();
  const navigate = useNavigate();
  const location = useLocation();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [consent, setConsent] = useState(false);
  const f = useFormState();
  const destination = location.state as LoginDestination | null;
  const from = destination?.from ?? "/portal";
  const chatState = destination?.chatIntentKey ? { chatIntentKey: destination.chatIntentKey } : null;
  if (user?.role === "patient") return <Navigate to={from} state={chatState} replace />;
  const submit = async (e: FormEvent) => {
    e.preventDefault(); f.setBusy(true); f.setError(null);
    try { await signUp(email, password, consent); navigate(from, { state: chatState, replace: true }); }
    catch (x) { f.setError(err(x)); } finally { f.setBusy(false); }
  };
  return <div className="mx-auto max-w-md px-4 py-10">
    <h1 className="text-3xl font-bold">{t("signUpTitle")}</h1>
    <form onSubmit={submit} className="mt-6 space-y-4">
      {f.error && <Note>{f.error}</Note>}
      <Field label={t("email")}>{(p) => <input {...p} className="field" type="email" autoComplete="email" required value={email} onChange={(e) => setEmail(e.target.value)} />}</Field>
      <Field label={t("password")} hint={t("passwordHint")}>{(p) => <input {...p} className="field" type="password" autoComplete="new-password" required value={password} onChange={(e) => setPassword(e.target.value)} />}</Field>
      <PrivacyNotice />
      <label className="flex items-start gap-2 text-sm text-ink"><input type="checkbox" className="mt-1 h-4 w-4 accent-teal" checked={consent} onChange={(e) => setConsent(e.target.checked)} />{t("consent")}</label>
      <Button type="submit" busy={f.busy} disabled={!consent} className="w-full">{t("createAccount")}</Button>
    </form>
    <p className="mt-4 text-sm">{t("haveAccount")} <Link to="/login" state={destination} className="font-medium text-blue hover:underline">{t("logIn")}</Link></p>
  </div>;
}

export function StaffLogin() {
  const { user, login, expired } = useAuth();
  const { t, err } = useLang();
  const navigate = useNavigate();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const f = useFormState();
  useEffect(() => { if (user && user.role !== "patient") navigate("/staff", { replace: true }); }, [user, navigate]);
  const submit = async (e: FormEvent) => {
    e.preventDefault(); f.setBusy(true); f.setError(null);
    try { await login(email, password, "staff"); navigate("/staff"); }
    catch (x) { f.setError(err(x)); } finally { f.setBusy(false); }
  };
  return <div className="flex min-h-screen items-center justify-center bg-wash px-4 py-10">
    <div className="card w-full max-w-md p-6">
      <div className="flex items-center justify-between"><Logo /><LangSwitch /></div>
      <h1 className="mt-5 text-2xl font-bold">{t("staffLoginTitle")}</h1>
      <p className="text-sm text-quiet">{t("staffLoginBody")}</p>
      <form onSubmit={submit} className="mt-5 space-y-4">
        {expired && <Note kind="info">{t("sessionExpired")}</Note>}
        {f.error && <Note>{f.error}</Note>}
        <Field label={t("email")}>{(p) => <input {...p} className="field" type="email" autoComplete="username" required value={email} onChange={(e) => setEmail(e.target.value)} />}</Field>
        <Field label={t("password")}>{(p) => <input {...p} className="field" type="password" autoComplete="current-password" required value={password} onChange={(e) => setPassword(e.target.value)} />}</Field>
        <Button type="submit" busy={f.busy} className="w-full">{t("logIn")}</Button>
      </form>
      <p className="mt-4 text-sm"><Link to="/login" className="font-medium text-blue hover:underline">{t("patientLogin")}</Link></p>
    </div>
  </div>;
}
