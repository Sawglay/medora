import { ArrowRight, CalendarDays, Hospital, Stethoscope, UserRoundPlus } from "lucide-react";
import { useAuth } from "../contexts/AuthContext";
import { useLang } from "../contexts/LangContext";
import { AnimatedMedora, type MedoraState } from "./AnimatedMedora";
import type { GuidedAction } from "./GuidedChat";

export function QuickActionCards({ onChoose }: { onChoose: (action: GuidedAction) => void }) {
  const { lang } = useLang();
  const th = lang === "th";
  const actions = [
    ["book", CalendarDays, th ? "จองนัดหมาย" : "Book an Appointment", th ? "เลือกวันและเวลาที่สะดวก" : "Choose a date and time"],
    ["doctors", Stethoscope, th ? "ค้นหาแพทย์" : "Find a Doctor", th ? "ค้นหาตามความเชี่ยวชาญ" : "Browse by specialty"],
    ["register", UserRoundPlus, th ? "ลงทะเบียนผู้ป่วย" : "Patient Registration", th ? "สร้างประวัติผู้ป่วย" : "Set up your patient record"],
    ["hospital", Hospital, th ? "ข้อมูลโรงพยาบาล" : "Hospital Information", th ? "แผนกและบริการ" : "Departments and services"],
  ] as const;
  return <div className="medora-actions">{actions.map(([action, Icon, label, detail]) =>
    <button key={action} type="button" onClick={() => onChoose(action)}>
      <span className="medora-action-icon"><Icon size={20} aria-hidden /></span>
      <ArrowRight size={15} className="medora-action-arrow" aria-hidden />
      <strong>{label}</strong><small>{detail}</small>
    </button>
  )}</div>;
}

export function MedoraHome({ state, composer, onChoose, status }: {
  state: MedoraState;
  composer: React.ReactNode;
  onChoose: (action: GuidedAction) => void;
  status?: React.ReactNode;
}) {
  const { user } = useAuth();
  const { lang } = useLang();
  const th = lang === "th";
  const name = user?.patient?.full_name;
  return <section className="medora-home">
    <div className="medora-home-inner">
      <AnimatedMedora state={state} />
      <header className="medora-greeting">
        <p>{th ? (name ? `สวัสดี คุณ${name}!` : "สวัสดีค่ะ!") : (name ? `Hello, ${name}!` : "Hello!")}</p>
        <h1>{th ? "วันนี้ให้เมโดร่าช่วยอะไรดีคะ?" : "How can I assist you today?"}</h1>
        <p>{th ? "ผู้ช่วยโรงพยาบาล AI ส่วนตัวของคุณ" : "Your personal AI hospital assistant."}</p>
      </header>
      {status}
      {composer}
      <QuickActionCards onChoose={onChoose} />
    </div>
  </section>;
}
