import { AlertCircle, CheckCircle2, CircleSlash, Clock3, Loader2, UserX, X } from "lucide-react";
import { ButtonHTMLAttributes, ReactNode, useEffect, useId, useRef } from "react";
import { useLang } from "../contexts/LangContext";
import type { AppointmentStatus } from "../types";

type Variant = "primary" | "secondary" | "ghost" | "danger";
const variants: Record<Variant, string> = {
  primary: "bg-teal text-white hover:bg-teal-deep",
  secondary: "bg-white text-ink border border-line hover:bg-wash",
  ghost: "text-blue hover:bg-blue-soft",
  danger: "bg-white text-danger border border-danger/40 hover:bg-danger-soft",
};
export const buttonClass = (variant: Variant = "primary", small = false) =>
  `inline-flex items-center justify-center gap-2 rounded-lg font-medium transition-colors disabled:opacity-50 disabled:cursor-not-allowed ${small ? "px-3 py-1.5 text-sm min-h-[36px]" : "px-4 py-2 min-h-[44px]"} ${variants[variant]}`;

export function Button({ variant = "primary", small, busy, children, ...rest }: ButtonHTMLAttributes<HTMLButtonElement> & { variant?: Variant; small?: boolean; busy?: boolean }) {
  return <button type="button" {...rest} disabled={rest.disabled || busy} className={`${buttonClass(variant, small)} ${rest.className ?? ""}`}>
    {busy && <Loader2 className="h-4 w-4 animate-spin" aria-hidden />}{children}
  </button>;
}

export function Field({ label, hint, error, children }: { label: string; hint?: string; error?: string; children: (props: { id: string; "aria-invalid"?: boolean; "aria-describedby"?: string }) => ReactNode }) {
  const id = useId();
  return <div>
    <label htmlFor={id} className="mb-1 block text-sm font-medium text-ink">{label}</label>
    {children({ id, "aria-invalid": error ? true : undefined, "aria-describedby": hint || error ? `${id}-note` : undefined })}
    {(error || hint) && <p id={`${id}-note`} className={`mt-1 text-sm ${error ? "text-danger" : "text-quiet"}`}>{error || hint}</p>}
  </div>;
}

export function Note({ kind = "error", children }: { kind?: "error" | "success" | "info"; children: ReactNode }) {
  const style = { error: "bg-danger-soft text-danger", success: "bg-teal-soft text-teal-deep", info: "bg-blue-soft text-blue-deep" }[kind];
  const Icon = kind === "success" ? CheckCircle2 : AlertCircle;
  return <div role={kind === "error" ? "alert" : "status"} className={`flex items-start gap-2 rounded-lg px-3 py-2 text-sm ${style}`}><Icon className="mt-0.5 h-4 w-4 shrink-0" aria-hidden /><div>{children}</div></div>;
}

export function Loading() {
  const { t } = useLang();
  return <div className="flex items-center gap-2 py-8 text-quiet" role="status"><Loader2 className="h-5 w-5 animate-spin" aria-hidden />{t("loading")}</div>;
}

export function Failure({ error, onRetry }: { error: unknown; onRetry?: () => void }) {
  const { err, t } = useLang();
  return <div className="space-y-2 py-4"><Note>{err(error)}</Note>{onRetry && <Button variant="secondary" small onClick={onRetry}>{t("retry")}</Button>}</div>;
}

export function Empty({ children }: { children: ReactNode }) {
  return <div className="rounded-card border border-dashed border-line px-4 py-8 text-center text-quiet">{children}</div>;
}

const statusLook: Record<AppointmentStatus, { cls: string; key: "stPending" | "stConfirmed" | "stCompleted" | "stCancelled" | "stNoShow"; Icon: typeof Clock3 }> = {
  pending: { cls: "bg-amber-soft text-amber", key: "stPending", Icon: Clock3 },
  confirmed: { cls: "bg-blue-soft text-blue-deep", key: "stConfirmed", Icon: CheckCircle2 },
  completed: { cls: "bg-teal-soft text-teal-deep", key: "stCompleted", Icon: CheckCircle2 },
  cancelled: { cls: "bg-danger-soft text-danger", key: "stCancelled", Icon: CircleSlash },
  no_show: { cls: "bg-wash text-body border border-line", key: "stNoShow", Icon: UserX },
};
export function StatusBadge({ status }: { status: AppointmentStatus }) {
  const { t } = useLang();
  const { cls, key, Icon } = statusLook[status];
  return <span className={`inline-flex items-center gap-1 whitespace-nowrap rounded-full px-2 py-0.5 text-xs font-medium ${cls}`}><Icon className="h-3 w-3" aria-hidden />{t(key)}</span>;
}
export const statusStyle = (s: AppointmentStatus) => statusLook[s].cls;
export const statusKey = (s: AppointmentStatus) => statusLook[s].key;
export const ALL_STATUSES: AppointmentStatus[] = ["pending", "confirmed", "completed", "cancelled", "no_show"];

export function Modal({ title, onClose, children, wide }: { title: string; onClose: () => void; children: ReactNode; wide?: boolean }) {
  const { t } = useLang();
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => { const d = ref.current; if (d && !d.open) d.showModal(); }, []);
  return <dialog ref={ref} onClose={onClose} aria-label={title} className={`m-auto w-[calc(100%-32px)] rounded-card p-0 shadow-card backdrop:bg-ink/40 ${wide ? "max-w-2xl" : "max-w-lg"}`}>
    <div className="flex items-center justify-between border-b border-line px-5 py-3">
      <h2 className="text-lg font-semibold">{title}</h2>
      <button type="button" aria-label={t("cancel")} onClick={onClose} className="rounded-lg p-2 text-quiet hover:bg-wash"><X className="h-5 w-5" aria-hidden /></button>
    </div>
    <div className="max-h-[75vh] overflow-y-auto px-5 py-4">{children}</div>
  </dialog>;
}

export function Pagination({ page, pageSize, total, onPage }: { page: number; pageSize: number; total: number; onPage: (p: number) => void }) {
  const { t } = useLang();
  const pages = Math.max(1, Math.ceil(total / pageSize));
  return <div className="flex items-center justify-between gap-2 pt-3 text-sm text-quiet">
    <span className="tnum">{total} {t("total").toLowerCase()}</span>
    <div className="flex items-center gap-2">
      <Button small variant="secondary" disabled={page <= 1} onClick={() => onPage(page - 1)}>{t("previous")}</Button>
      <span className="tnum">{page} {t("of")} {pages}</span>
      <Button small variant="secondary" disabled={page >= pages} onClick={() => onPage(page + 1)}>{t("next")}</Button>
    </div>
  </div>;
}

export function Table({ head, children }: { head: ReactNode[]; children: ReactNode }) {
  return <div className="overflow-x-auto rounded-card border border-line">
    <table className="w-full min-w-[640px] text-left text-sm">
      <thead className="bg-wash text-ink"><tr>{head.map((h, i) => <th key={i} scope="col" className="px-3 py-2 font-semibold">{h}</th>)}</tr></thead>
      <tbody className="divide-y divide-line">{children}</tbody>
    </table>
  </div>;
}

export function LangSwitch({ tone = "light" }: { tone?: "light" | "dark" }) {
  const { lang, setLang, t } = useLang();
  const base = tone === "dark" ? "border-white/30" : "border-line";
  const on = tone === "dark" ? "bg-white text-ink" : "bg-blue-soft text-blue-deep";
  const off = tone === "dark" ? "text-white" : "text-quiet";
  return <div role="group" aria-label={t("language")} className={`inline-flex overflow-hidden rounded-lg border text-sm ${base}`}>
    {(["en", "th"] as const).map((l) => <button key={l} type="button" aria-pressed={lang === l} onClick={() => setLang(l)} className={`min-h-[36px] px-2.5 font-medium ${lang === l ? on : off}`}>{l === "en" ? "EN" : "ไทย"}</button>)}
  </div>;
}

export function Logo({ light }: { light?: boolean }) {
  return <span className={`inline-flex items-center gap-2 font-display text-xl font-bold ${light ? "text-white" : "text-ink"}`}>
    <svg width="26" height="26" viewBox="0 0 26 26" aria-hidden><rect width="26" height="26" rx="7" fill={light ? "#fff" : "#0A7A7B"} /><path d="M6 19V8l7 7 7-7v11" fill="none" stroke={light ? "#0A7A7B" : "#fff"} strokeWidth="2.6" strokeLinecap="round" strokeLinejoin="round" /></svg>
    Medora
  </span>;
}
