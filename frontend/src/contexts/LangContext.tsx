import { createContext, ReactNode, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { strings, StringKey } from "./strings";
import type { Lang } from "../types";

interface LangValue {
  lang: Lang;
  setLang: (l: Lang) => void;
  t: (key: StringKey) => string;
  pick: (en: string | null | undefined, th: string | null | undefined) => string;
  err: (e: unknown) => string;
  date: (iso: string, opts?: Intl.DateTimeFormatOptions) => string;
}
const Ctx = createContext<LangValue>(null as unknown as LangValue);

function initial(): Lang {
  try { return localStorage.getItem("medora.lang") === "th" ? "th" : "en"; } catch { return "en"; }
}

export function LangProvider({ children }: { children: ReactNode }) {
  const [lang, set] = useState<Lang>(initial);
  useEffect(() => {
    document.documentElement.lang = lang;
    try { localStorage.setItem("medora.lang", lang); } catch { /* only a convenience */ }
  }, [lang]);
  const t = useCallback((key: StringKey) => strings[key][lang === "th" ? 1 : 0], [lang]);
  const pick = useCallback((en: string | null | undefined, th: string | null | undefined) => (lang === "th" ? th || en : en || th) ?? "", [lang]);
  const err = useCallback((e: unknown) => {
    const x = e as { message?: string; messageTh?: string };
    return (lang === "th" ? x.messageTh : x.message) ?? x.message ?? "";
  }, [lang]);
  const date = useCallback((iso: string, opts: Intl.DateTimeFormatOptions = { weekday: "short", day: "numeric", month: "short", year: "numeric" }) => {
    const [y, m, d] = iso.slice(0, 10).split("-").map(Number);
    return new Intl.DateTimeFormat(lang === "th" ? "th-TH" : "en-GB", opts).format(new Date(y, m - 1, d));
  }, [lang]);
  const value = useMemo(() => ({ lang, setLang: set, t, pick, err, date }), [lang, t, pick, err, date]);
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}
export const useLang = () => useContext(Ctx);
