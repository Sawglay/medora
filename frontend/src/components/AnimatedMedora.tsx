import robot from "../assets/medora-robot.png";

export type MedoraState = "idle" | "greeting" | "listening" | "thinking" | "speaking" | "success" | "error";

export function AnimatedMedora({ state = "idle", compact = false }: { state?: MedoraState; compact?: boolean }) {
  return <div className={`medora-mascot ${compact ? "medora-mascot-small" : ""}`} data-state={state} aria-hidden="true">
    <span className="medora-orbit" />
    <span className="medora-robot">
      <img src={robot} alt="" width={121} height={122} draggable={false} />
      <span className="medora-eyes" />
      <span className="medora-mouth" />
    </span>
  </div>;
}
