import { FormEvent, useState } from "react";
import { Button, Empty, Failure, Field, Loading, Modal, Note } from "../../components/ui";
import { useAuth } from "../../contexts/AuthContext";
import { useLang } from "../../contexts/LangContext";
import { useApi } from "../../hooks/useApi";
import { api } from "../../services/api";
import type { Department, Doctor } from "../../types";

function DepartmentForm({ item, onClose, onDone }: { item: Department | null; onClose: () => void; onDone: () => void }) {
  const { t, err } = useLang();
  const [v, setV] = useState({ code: item?.code ?? "", name_en: item?.name_en ?? "", name_th: item?.name_th ?? "", description_en: item?.description_en ?? "", description_th: item?.description_th ?? "", location_en: item?.location_en ?? "", location_th: item?.location_th ?? "", phone: item?.phone ?? "", is_active: item?.is_active ?? true });
  const [problem, setProblem] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const submit = async (e: FormEvent) => {
    e.preventDefault(); setBusy(true); setProblem(null);
    try { await api(item ? `/departments/${item.id}` : "/departments", { method: item ? "PUT" : "POST", body: v }); onDone(); } catch (x) { setProblem(err(x)); setBusy(false); }
  };
  const input = (key: keyof typeof v, label: string, required = false) => <Field label={label}>{(p) => <input {...p} required={required} className="field" value={v[key] as string} onChange={(e) => setV({ ...v, [key]: e.target.value })} />}</Field>;
  return <Modal wide title={item ? t("editDept") : t("addDept")} onClose={onClose}><form onSubmit={submit} className="grid gap-4 sm:grid-cols-2">
    {problem && <div className="sm:col-span-2"><Note>{problem}</Note></div>}
    {input("code", t("code"), true)}{input("phone", t("phone"))}{input("name_en", t("nameEn"), true)}{input("name_th", t("nameTh"), true)}{input("description_en", t("descEn"))}{input("description_th", t("descTh"))}{input("location_en", t("locEn"))}{input("location_th", t("locTh"))}
    <label className="flex items-center gap-2 text-sm text-ink"><input type="checkbox" className="h-4 w-4 accent-teal" checked={v.is_active} onChange={(e) => setV({ ...v, is_active: e.target.checked })} />{t("active")}</label>
    <div className="sm:col-span-2"><Button type="submit" busy={busy}>{t("save")}</Button></div>
  </form></Modal>;
}

function AddService({ department, onDone }: { department: Department; onDone: () => void }) {
  const { t, err } = useLang();
  const [en, setEn] = useState(""); const [th, setTh] = useState(""); const [problem, setProblem] = useState<string | null>(null);
  const submit = async (e: FormEvent) => {
    e.preventDefault(); setProblem(null);
    try { await api("/services", { body: { department_id: department.id, name_en: en, name_th: th } }); setEn(""); setTh(""); onDone(); } catch (x) { setProblem(err(x)); }
  };
  return <form onSubmit={submit} className="mt-2 space-y-2">{problem && <Note>{problem}</Note>}<div className="grid gap-2 sm:grid-cols-[1fr_1fr_auto] sm:items-end">
    <Field label={t("nameEn")}>{(p) => <input {...p} required minLength={2} className="field" value={en} onChange={(e) => setEn(e.target.value)} />}</Field>
    <Field label={t("nameTh")}>{(p) => <input {...p} required minLength={2} className="field" value={th} onChange={(e) => setTh(e.target.value)} />}</Field>
    <Button type="submit" variant="secondary">{t("addService")}</Button></div></form>;
}

export default function Departments() {
  const { user } = useAuth();
  const { t, pick } = useLang();
  const admin = user?.role === "admin";
  const { data, error, loading, reload } = useApi(() => api<Department[]>("/departments", { query: { include_inactive: true } }), []);
  const { data: doctors } = useApi(() => api<Doctor[]>("/doctors"), []);
  const [editing, setEditing] = useState<Department | "new" | null>(null);
  return <div className="space-y-4">
    <div className="flex flex-wrap items-center justify-between gap-2"><h1 className="text-2xl font-bold">{t("sDepartments")}</h1>{admin ? <Button small onClick={() => setEditing("new")}>{t("addDept")}</Button> : <span className="text-sm text-quiet">{t("adminOnly")}</span>}</div>
    {loading && !data ? <Loading /> : error ? <Failure error={error} onRetry={reload} /> : !data?.length ? <Empty>{t("noResults")}</Empty> :
      <div className="grid gap-4 xl:grid-cols-2">{data.map((d) => <article key={d.id} className={`card p-4 ${d.is_active ? "" : "opacity-70"}`}>
        <div className="flex items-start justify-between gap-2"><div><h2 className="text-lg font-semibold">{pick(d.name_en, d.name_th)}</h2><p className="text-sm text-quiet">{pick(d.location_en, d.location_th)}{d.phone ? `, ${d.phone}` : ""}{d.is_active ? "" : `, ${t("inactive")}`}</p></div>{admin && <Button small variant="ghost" onClick={() => setEditing(d)}>{t("edit")}</Button>}</div>
        <p className="mt-1 text-sm">{pick(d.description_en, d.description_th)}</p>
        <h3 className="mt-3 text-sm font-semibold">{t("doctorsIn")}</h3><p className="text-sm">{doctors?.filter((x) => x.department.id === d.id).map((x) => pick(x.full_name, x.full_name_th)).join(", ") || "-"}</p>
        <h3 className="mt-3 text-sm font-semibold">{t("services")}</h3><p className="text-sm">{d.services?.map((s) => pick(s.name_en, s.name_th)).join(", ") || "-"}</p>
        {admin && <AddService department={d} onDone={reload} />}
      </article>)}</div>}
    {editing && <DepartmentForm item={editing === "new" ? null : editing} onClose={() => setEditing(null)} onDone={() => { setEditing(null); reload(); }} />}
  </div>;
}
