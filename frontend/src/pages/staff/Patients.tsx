import { FormEvent, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { Button, Failure, Field, Loading, Modal, Note, Pagination, Table, Empty } from "../../components/ui";
import { useLang } from "../../contexts/LangContext";
import { useApi } from "../../hooks/useApi";
import { api, ApiError } from "../../services/api";
import type { Department, Paged, Patient } from "../../types";
import { emptyRegistration, registrationBody, RegistrationFields } from "../patient/RegisterForm";

function Detail({ id, onClose, onSaved }: { id: number; onClose: () => void; onSaved: () => void }) {
  const { t, err, date } = useLang();
  const { data, error, loading, reload } = useApi(() => api<Patient>(`/patients/${id}`), [id]);
  const [edit, setEdit] = useState<ReturnType<typeof emptyRegistration> | null>(null);
  const [problem, setProblem] = useState<ApiError | null>(null); const [busy, setBusy] = useState(false);
  const save = async (e: FormEvent) => {
    e.preventDefault(); if (!edit) return;
    setBusy(true); setProblem(null);
    try {
      const { full_name, date_of_birth, phone, email, preferred_language, gender } = edit;
      await api(`/patients/${id}`, { method: "PUT", body: { full_name, date_of_birth, phone, email, preferred_language, gender: gender || null } });
      setEdit(null); reload(); onSaved();
    } catch (x) { setProblem(x as ApiError); } finally { setBusy(false); }
  };
  return <Modal wide title={data?.patient_code ?? t("details")} onClose={onClose}>
    {loading && !data ? <Loading /> : error ? <Failure error={error} onRetry={reload} /> : data && (edit ? <form onSubmit={save} className="space-y-4">
      {problem && !problem.details?.field && <Note>{err(problem)}</Note>}
      <RegistrationFields full={false} values={edit} set={(k, v) => setEdit({ ...edit, [k]: v })} fieldError={(k) => (problem?.details?.field === k ? err(problem) : undefined)} />
      <div className="flex gap-2"><Button type="submit" busy={busy}>{t("save")}</Button><Button variant="secondary" onClick={() => setEdit(null)}>{t("cancel")}</Button></div>
    </form> : <div className="space-y-3">
      <dl className="grid gap-x-6 gap-y-2 sm:grid-cols-2">{([[t("fullName"), data.full_name], [t("dob"), data.date_of_birth && date(data.date_of_birth)], [t("phone"), data.phone], [t("email"), data.email], [t("gender"), data.gender ?? t("notSpecified")], [t("prefLang"), data.preferred_language === "th" ? t("thai") : t("english")], [t("reason"), data.reason_for_visit], [t("channel"), data.registration_channel], [t("registeredOn"), date(data.created_at)]] as [string, string][]).map(([k, v]) => <div key={k}><dt className="text-sm text-quiet">{k}</dt><dd className="text-ink">{v}</dd></div>)}</dl>
      <Button variant="secondary" small onClick={() => setEdit({ ...emptyRegistration(), full_name: data.full_name, date_of_birth: data.date_of_birth ?? "", gender: data.gender ?? "", phone: data.phone, email: data.email, preferred_language: data.preferred_language ?? "en" })}>{t("edit")}</Button>
    </div>)}
  </Modal>;
}

function Register({ onClose, onDone }: { onClose: () => void; onDone: () => void }) {
  const { t, err } = useLang();
  const [values, setValues] = useState(() => emptyRegistration());
  const [problem, setProblem] = useState<ApiError | null>(null); const [busy, setBusy] = useState(false);
  const submit = async (e: FormEvent) => {
    e.preventDefault(); setBusy(true); setProblem(null);
    try { await api("/patients", { body: registrationBody(values) }); onDone(); } catch (x) { setProblem(x as ApiError); setBusy(false); }
  };
  return <Modal wide title={t("registerPatient")} onClose={onClose}><form onSubmit={submit} className="space-y-4">
    {problem && !problem.details?.field && <Note>{err(problem)}</Note>}
    <RegistrationFields values={values} set={(k, v) => setValues({ ...values, [k]: v })} fieldError={(k) => (problem?.details?.field === k ? err(problem) : undefined)} />
    <Button type="submit" busy={busy}>{t("registerSubmit")}</Button>
  </form></Modal>;
}

export default function Patients() {
  const { t, date, pick } = useLang();
  const [params, setParams] = useSearchParams();
  const department = params.get("department_id") ?? "";
  const [q, setQ] = useState(""); const [page, setPage] = useState(1); const [open, setOpen] = useState<number | null>(null); const [adding, setAdding] = useState(false);
  const { data: departments } = useApi(() => api<Department[]>("/departments"), []);
  const { data, error, loading, reload } = useApi(() => api<Paged<Patient>>("/patients", { query: { q, page, department_id: department } }), [q, page, department]);
  return <div className="space-y-4">
    <div className="flex flex-wrap items-center justify-between gap-2"><h1 className="text-2xl font-bold">{t("sPatients")}</h1><Button small onClick={() => setAdding(true)}>{t("registerPatient")}</Button></div>
    <div className="grid max-w-3xl gap-3 sm:grid-cols-2">
      <Field label={t("searchPatients")}>{(p) => <input {...p} type="search" className="field" value={q} onChange={(e) => { setQ(e.target.value); setPage(1); }} />}</Field>
      <Field label={t("prefDept")}>{(p) => <select {...p} className="field" value={department} onChange={(event) => {
        setPage(1); setParams(event.target.value ? { department_id: event.target.value } : {});
      }}><option value="">{t("allDepts")}</option>{departments?.map((row) => <option key={row.id} value={row.id}>{pick(row.name_en, row.name_th)}</option>)}</select>}</Field>
    </div>
    {loading && !data ? <Loading /> : error ? <Failure error={error} onRetry={reload} /> : !data?.items.length ? <Empty>{t("noResults")}</Empty> : <>
      <Table head={[t("yourId"), t("fullName"), t("phone"), t("email"), t("registeredOn"), ""]}>{data.items.map((p) => <tr key={p.id}>
        <td className="px-3 py-2 font-medium text-ink tnum">{p.patient_code}</td><td className="px-3">{p.full_name}</td><td className="px-3 tnum">{p.phone}</td><td className="px-3">{p.email}</td><td className="px-3 whitespace-nowrap">{date(p.created_at)}</td>
        <td className="px-3 text-right"><Button small variant="ghost" aria-label={`${t("details")} ${p.patient_code}`} onClick={() => setOpen(p.id)}>{t("details")}</Button></td></tr>)}</Table>
      <Pagination page={page} pageSize={data.page_size} total={data.total} onPage={setPage} /></>}
    {open !== null && <Detail id={open} onClose={() => setOpen(null)} onSaved={reload} />}
    {adding && <Register onClose={() => setAdding(false)} onDone={() => { setAdding(false); reload(); }} />}
  </div>;
}
