import { CalendarDays, ChevronLeft, CircleHelp, HeartPulse, Hospital, Info, MessageCircleMore, Stethoscope, UserRound } from "lucide-react";
import { useState } from "react";
import { useLang } from "../contexts/LangContext";
import { useApi } from "../hooks/useApi";
import { api } from "../services/api";
import type { Appointment, Department, Doctor, Patient, Slot } from "../types";
import { SlotGrid } from "./ChatCards";
import { Button, Empty, Failure, Loading } from "./ui";

export type GuidedAction = "book" | "doctors" | "appointments" | "hospital" | "health" | "register" | "support";

const initial = (name: string) => name.replace(/^(Dr\.?|พญ\.?|นพ\.?)\s*/i, "").trim().slice(0, 1).toUpperCase() || "M";

export function QuickActions({ onChoose }: { onChoose: (action: GuidedAction) => void }) {
  const { t } = useLang();
  const actions: Array<{ action: GuidedAction; icon: typeof CalendarDays; label: string }> = [
    { action: "book", icon: CalendarDays, label: t("quickBook") }, { action: "doctors", icon: Stethoscope, label: t("quickDoctors") },
    { action: "appointments", icon: CalendarDays, label: t("quickAppointments") }, { action: "hospital", icon: Hospital, label: t("quickHospital") },
    { action: "health", icon: HeartPulse, label: t("quickHealth") }, { action: "register", icon: UserRound, label: t("quickRegister") },
    { action: "support", icon: MessageCircleMore, label: t("quickSupport") },
  ];
  return <div className="quick-action-grid">{actions.map(({ action, icon: Icon, label }) => <button key={action} type="button" className="quick-action" onClick={() => onChoose(action)}><Icon className="h-4 w-4" aria-hidden />{label}</button>)}</div>;
}

interface Props {
  action: GuidedAction;
  patient: Patient | null | undefined;
  onClose: () => void;
  onSlot: (slot: Slot) => void;
  onAsk: (message: string) => void;
}

export function GuidedChat({ action, patient, onClose, onSlot, onAsk }: Props) {
  const { t, pick, date } = useLang();
  const [department, setDepartment] = useState<Department | null>(null);
  const [doctor, setDoctor] = useState<Doctor | null>(null);
  const [chosenDate, setChosenDate] = useState("");
  const { data: departments, error: departmentsError, loading: departmentsLoading, reload: reloadDepartments } = useApi(() => api<Department[]>("/departments"), []);
  const { data: doctors, error: doctorsError, loading: doctorsLoading, reload: reloadDoctors } = useApi(
    () => department ? api<Doctor[]>("/doctors", { query: { department_id: department.id } }) : Promise.resolve([]), [department?.id],
  );
  const { data: slots, error: slotsError, loading: slotsLoading, reload: reloadSlots } = useApi(
    () => doctor ? api<Slot[]>("/slots", { query: { doctor_id: doctor.id, date_from: chosenDate || undefined, date_to: chosenDate || undefined, limit: 40 } }) : Promise.resolve([]), [doctor?.id, chosenDate],
  );
  const { data: appointments, error: appointmentsError, loading: appointmentsLoading, reload: reloadAppointments } = useApi(
    () => action === "appointments" && patient ? api<Appointment[]>("/appointments/me", { query: { scope: "upcoming" } }) : Promise.resolve([]), [action, patient?.id],
  );

  const title = { book: t("quickBook"), doctors: t("quickDoctors"), appointments: t("quickAppointments"), hospital: t("quickHospital"), health: t("quickHealth"), register: t("quickRegister"), support: t("quickSupport") }[action];
  const departmentPicker = (onPick: (item: Department) => void) => <>
    <p className="guided-copy">{t("guidedDepartmentPrompt")}</p>
    {departmentsLoading && !departments ? <Loading /> : departmentsError ? <Failure error={departmentsError} onRetry={reloadDepartments} /> : <div className="department-grid">{departments?.map((item) => <button key={item.id} type="button" className="department-card" onClick={() => onPick(item)}><span className="department-icon"><Hospital className="h-5 w-5" aria-hidden /></span><span><strong>{pick(item.name_en, item.name_th)}</strong><small>{pick(item.description_en, item.description_th)}</small></span></button>)}</div>}
  </>;

  const doctorPicker = () => <>
    <button type="button" className="guided-back" onClick={() => { setDepartment(null); setDoctor(null); }}><ChevronLeft className="h-4 w-4" aria-hidden />{t("guidedChangeDepartment")}</button>
    <p className="guided-copy">{t("guidedDoctorPrompt", )} <strong>{department && pick(department.name_en, department.name_th)}</strong>.</p>
    {doctorsLoading ? <Loading /> : doctorsError ? <Failure error={doctorsError} onRetry={reloadDoctors} /> : !doctors?.length ? <Empty>{t("noDoctors")}</Empty> : <div className="guided-doctors">{doctors.map((item) => <button key={item.id} type="button" className="guided-doctor" onClick={() => setDoctor(item)}><span className="doctor-avatar">{initial(pick(item.full_name, item.full_name_th))}</span><span><strong>{pick(item.full_name, item.full_name_th)}</strong><small>{item.specializations.map((s) => pick(s.name_en, s.name_th)).join(", ") || pick(item.department.name_en, item.department.name_th)}</small>{item.next_available_dates?.length ? <em>{t("nextOpen")}: {item.next_available_dates.slice(0, 2).map((d) => date(d, { day: "numeric", month: "short" })).join(", ")}</em> : null}</span></button>)}</div>}
  </>;

  const slotsPicker = () => <>
    <button type="button" className="guided-back" onClick={() => setDoctor(null)}><ChevronLeft className="h-4 w-4" aria-hidden />{t("guidedChangeDoctor")}</button>
    <div className="guided-doctor-selected"><span className="doctor-avatar">{doctor && initial(pick(doctor.full_name, doctor.full_name_th))}</span><span><strong>{doctor && pick(doctor.full_name, doctor.full_name_th)}</strong><small>{department && pick(department.name_en, department.name_th)}</small></span></div>
    <label className="guided-date-label">{t("guidedDatePrompt")}<input type="date" value={chosenDate} onChange={(event) => setChosenDate(event.target.value)} className="field" /></label>
    <p className="guided-copy">{t("guidedTimePrompt")}</p>
    {slotsLoading ? <Loading /> : slotsError ? <Failure error={slotsError} onRetry={reloadSlots} /> : !slots?.length ? <Empty>{t("noSlots")}</Empty> : <SlotGrid slots={slots} onPick={onSlot} />}
    <p className="guided-footnote"><Info className="h-4 w-4" aria-hidden />{t("guidedConfirmNote")}</p>
  </>;

  const booking = !patient ? <div className="guided-empty"><UserRound className="h-7 w-7 text-teal" aria-hidden /><p>{t("guidedRegisterFirst")}</p><Button small onClick={() => onAsk(t("chatStartRegister"))}>{t("finishChat")}</Button></div>
    : !department ? departmentPicker(setDepartment) : !doctor ? doctorPicker() : slotsPicker();

  const content = action === "book" ? booking
    : action === "doctors" ? (!department ? departmentPicker(setDepartment) : doctorPicker())
    : action === "appointments" ? (appointmentsLoading ? <Loading /> : appointmentsError ? <Failure error={appointmentsError} onRetry={reloadAppointments} /> : !appointments?.length ? <div className="guided-empty"><CalendarDays className="h-7 w-7 text-teal" aria-hidden /><p>{t("noUpcoming")}</p><Button small onClick={() => { onClose(); onAsk(t("s1")); }}>{t("bookOne")}</Button></div> : <ul className="guided-appointments">{appointments.map((item) => <li key={item.id}><span><strong>{date(item.date)} · {item.time}</strong><small>{pick(item.doctor_name, item.doctor_name_th)} · {pick(item.department_en, item.department_th)}</small></span><Button small variant="secondary" onClick={() => onAsk(`Tell me about appointment ${item.appointment_code}.`)}>{t("details")}</Button></li>)}</ul>)
    : action === "register" ? (patient ? <div className="guided-empty"><CircleHelp className="h-7 w-7 text-teal" aria-hidden /><p>{t("guidedAlreadyRegistered")}</p></div> : <div className="guided-empty"><UserRound className="h-7 w-7 text-teal" aria-hidden /><p>{t("guidedRegistrationText")}</p><Button small onClick={() => onAsk(t("chatStartRegister"))}>{t("finishChat")}</Button></div>)
    : action === "health" ? <div className="guided-empty"><HeartPulse className="h-7 w-7 text-teal" aria-hidden /><p>{t("guidedHealthText")}</p><div className="flex flex-wrap justify-center gap-2"><Button small onClick={() => onAsk(t("s2"))}>{t("quickDoctors")}</Button><Button small variant="secondary" onClick={() => onAsk(t("guidedEmergencyAsk"))}>{t("guidedEmergency")}</Button></div></div>
    : action === "hospital" ? <div className="guided-empty"><Hospital className="h-7 w-7 text-teal" aria-hidden /><p>{t("guidedHospitalText")}</p><Button small onClick={() => onAsk(t("guidedHospitalAsk"))}>{t("guidedAskMedora")}</Button></div>
    : <div className="guided-empty"><MessageCircleMore className="h-7 w-7 text-teal" aria-hidden /><p>{t("guidedSupportText")}</p><Button small onClick={() => onAsk(t("guidedSupportAsk"))}>{t("guidedAskMedora")}</Button></div>;

  return <section className="guided-panel" aria-label={title}><header><span className="assistant-avatar">M</span><div><strong>{title}</strong><p>{t("guidedLiveData")}</p></div><button type="button" onClick={onClose} aria-label={t("cancel")}>×</button></header><div className="guided-body">{content}</div></section>;
}
