import { Printer } from "lucide-react";
import { useLang } from "../contexts/LangContext";
import type { Appointment } from "../types";
import { Logo, StatusBadge } from "./ui";

interface SlipData { code?: string; date: string; time: string; doctor: string; department: string; patient: string; patientCode: string; status?: Appointment["status"] }

export function fromAppointment(a: Appointment, pick: (en: string, th: string) => string): SlipData {
  return { code: a.appointment_code, date: a.date, time: a.time, doctor: pick(a.doctor_name, a.doctor_name_th), department: pick(a.department_en, a.department_th),
    patient: a.patient_name, patientCode: a.patient_code, status: a.status };
}

/** The appointment slip, based on the paper บัตรนัด patients carry at Thai hospitals. */
export function Slip({ data, arrive, printable }: { data: SlipData; arrive?: boolean; printable?: boolean }) {
  const { t, date, lang } = useLang();
  const day = date(data.date, { day: "numeric" });
  return <div className={`slip max-w-md ${arrive ? "slip-arrive" : ""}`} data-testid="appointment-slip">
    <div className="slip-stub flex items-center justify-between px-4 py-2.5">
      <Logo light /><span className="font-display font-semibold">{t("slipTitle")}</span>
    </div>
    <div className="grid grid-cols-[auto_1fr] items-center gap-4 px-4 pt-4 pb-3">
      <div className="min-w-[82px] rounded-xl bg-teal-soft px-3 py-2 text-center text-teal-deep">
        <div className="font-display text-4xl font-bold leading-none tnum">{day}</div>
        <div className="mt-1 text-sm font-medium">{date(data.date, { month: "short", year: lang === "th" ? "2-digit" : "numeric" })}</div>
      </div>
      <div className="min-w-0">
        <div className="text-sm text-quiet">{date(data.date, { weekday: "long" })}</div>
        <div className="font-display text-3xl font-bold text-ink tnum">{data.time}</div>
      </div>
    </div>
    <dl className="grid grid-cols-2 gap-x-4 gap-y-2 px-4 pb-4 text-sm">
      <div className="col-span-2"><dt className="text-quiet">{t("doctor")}</dt><dd className="font-semibold text-ink">{data.doctor}</dd></div>
      <div className="col-span-2"><dt className="text-quiet">{t("department")}</dt><dd className="font-semibold text-ink">{data.department}</dd></div>
    </dl>
    <div className="slip-tear" aria-hidden />
    <dl className="grid grid-cols-2 gap-x-4 px-4 py-3 text-sm">
      <div className="min-w-0"><dt className="text-quiet">{t("patient")}</dt><dd className="truncate font-semibold text-ink">{data.patient}</dd><dd className="text-quiet tnum">{data.patientCode}</dd></div>
      {data.code && <div><dt className="text-quiet">{t("appointmentId")}</dt><dd className="font-display font-semibold text-ink tnum">{data.code}</dd>{data.status && <dd className="mt-1"><StatusBadge status={data.status} /></dd>}</div>}
    </dl>
    <div className="flex items-center justify-between gap-2 bg-wash px-4 py-2 text-sm">
      <span>{t("slipNote")}</span>
      {printable && <button type="button" onClick={() => window.print()} className="inline-flex shrink-0 items-center gap-1 rounded-lg px-2 py-1 font-medium text-blue hover:bg-blue-soft print:hidden"><Printer className="h-4 w-4" aria-hidden />{t("printSlip")}</button>}
    </div>
  </div>;
}
