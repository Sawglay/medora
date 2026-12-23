import { BedDouble, Plus } from "lucide-react";
import { useState } from "react";
import { Button, Empty, Failure, Field, Loading, Modal, Note, Table } from "../../components/ui";
import { useAuth } from "../../contexts/AuthContext";
import { useLang } from "../../contexts/LangContext";
import { useApi } from "../../hooks/useApi";
import { api } from "../../services/api";
import type { BedWard } from "../../types";

type WardEditor = Pick<BedWard, "name" | "is_icu"> & { total: string; occupied: string };

function BedWardForm({ ward, onClose, onSave }: { ward: BedWard | null; onClose: () => void; onSave: () => void }) {
  const { t, pick, err } = useLang();
  const [draft, setDraft] = useState<WardEditor>(() => ward ?
    { name: ward.name, is_icu: ward.is_icu, total: String(ward.total), occupied: String(ward.occupied) } :
    { name: "", is_icu: false, total: "", occupied: "" });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  return <Modal title={ward ? pick("Edit ward", "แก้ไขหอผู้ป่วย") : pick("Add ward", "เพิ่มหอผู้ป่วย")} onClose={onClose}>
    <form className="space-y-4" onSubmit={async (event) => {
      event.preventDefault();
      setError("");
      setBusy(true);
      const body = { ...draft, total: Number(draft.total), occupied: Number(draft.occupied) };
      try {
        if (ward) await api(`/bed-wards/${ward.id}`, { method: "PUT", body: { ...body, revision: ward.revision } });
        else await api("/bed-wards", { body });
        onSave();
      } catch (problem) { setError(err(problem)); } finally { setBusy(false); }
    }}>
      {error && <Note>{error}</Note>}
      <Field label={pick("Ward name", "ชื่อหอผู้ป่วย")}>{(props) => <input {...props} className="field" required maxLength={120} value={draft.name} onChange={(event) => setDraft({ ...draft, name: event.target.value })} />}</Field>
      <div className="grid grid-cols-2 gap-3">
        <Field label={pick("Total beds", "เตียงทั้งหมด")}>{(props) => <input {...props} className="field" type="number" required min={0} max={100000} value={draft.total} onChange={(event) => setDraft({ ...draft, total: event.target.value })} />}</Field>
        <Field label={pick("Occupied beds", "เตียงที่ใช้งาน")}>{(props) => <input {...props} className="field" type="number" required min={0} max={draft.total || 100000} value={draft.occupied} onChange={(event) => setDraft({ ...draft, occupied: event.target.value })} />}</Field>
      </div>
      <label className="flex items-center gap-2"><input type="checkbox" checked={draft.is_icu} onChange={(event) => setDraft({ ...draft, is_icu: event.target.checked })} />{pick("ICU ward", "หอผู้ป่วยวิกฤต")}</label>
      <div className="flex gap-2"><Button type="submit" busy={busy}>{t("save")}</Button>
        <Button type="button" variant="secondary" onClick={onClose}>{t("cancel")}</Button></div>
    </form>
  </Modal>;
}

export default function BedManagement() {
  const { user } = useAuth();
  const { t, pick } = useLang();
  const { data, error, loading, reload } = useApi(() => api<BedWard[]>("/bed-wards"), []);
  const [ward, setWard] = useState<BedWard | null | undefined>();
  const admin = user?.role === "admin";
  return <div className="dashboard-page">
    <header className="dashboard-heading"><div><p><BedDouble size={16} aria-hidden />{pick("Hospital operations", "การดำเนินงานโรงพยาบาล")}</p>
      <h1>{pick("Bed management", "จัดการเตียง")}</h1></div>
      {admin && <Button onClick={() => setWard(null)}><Plus size={18} aria-hidden />{pick("Add ward", "เพิ่มหอผู้ป่วย")}</Button>}
    </header>
    <section className="dashboard-panel">
      <header className="dashboard-panel-heading"><h2>{pick("Ward capacity", "ความจุหอผู้ป่วย")}</h2>
        <button type="button" onClick={reload} disabled={loading}>{pick("Refresh", "รีเฟรช")}</button></header>
      {loading && !data ? <Loading /> : error ? <Failure error={error} onRetry={reload} /> : !data?.length ?
        <Empty>{pick("No wards have been recorded.", "ยังไม่มีข้อมูลหอผู้ป่วย")}</Empty> :
        <Table head={[pick("Ward", "หอผู้ป่วย"), pick("Type", "ประเภท"), pick("Total beds", "เตียงทั้งหมด"),
          pick("Occupied", "กำลังใช้งาน"), pick("Available", "เตียงว่าง"), ...(admin ? [""] : [])]}>
          {data.map((row) => <tr key={row.id}><td>{row.name}</td><td>{row.is_icu ? "ICU" : pick("General", "ทั่วไป")}</td>
            <td>{row.total}</td><td>{row.occupied}</td><td>{row.total - row.occupied}</td>
            {admin && <td><Button small variant="secondary" onClick={() => setWard(row)}>{t("edit")}</Button></td>}</tr>)}
        </Table>}
    </section>
    {ward !== undefined && <BedWardForm ward={ward} onClose={() => setWard(undefined)} onSave={() => { setWard(undefined); reload(); }} />}
  </div>;
}
