import { createContext, ReactNode, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { api, ApiError, getToken, setToken } from "../services/api";
import type { User } from "../types";

interface AuthValue {
  user: User | null; ready: boolean; expired: boolean;
  login: (email: string, password: string, portal: "patient" | "staff") => Promise<User>;
  signUp: (email: string, password: string, consent: boolean) => Promise<User>;
  logout: () => Promise<void>;
  refresh: () => Promise<void>;
}
const Ctx = createContext<AuthValue>(null as unknown as AuthValue);
interface TokenResponse { access_token: string; user: User }

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [ready, setReady] = useState(false);
  const [expired, setExpired] = useState(false);

  const refresh = useCallback(async () => { setUser(await api<User>("/auth/me")); }, []);

  useEffect(() => {
    if (!getToken()) { setReady(true); return; }
    refresh().catch((e: ApiError) => { if (e.status === 401) setToken(null); }).finally(() => setReady(true));
  }, [refresh]);

  useEffect(() => {
    const onExpired = () => { setToken(null); setUser(null); setExpired(true); };
    window.addEventListener("medora:session-expired", onExpired);
    return () => window.removeEventListener("medora:session-expired", onExpired);
  }, []);

  const accept = useCallback((r: TokenResponse) => { setToken(r.access_token); setUser(r.user); setExpired(false); return r.user; }, []);
  const login = useCallback(async (email: string, password: string, portal: "patient" | "staff") =>
    accept(await api<TokenResponse>("/auth/login", { body: { email, password, portal } })), [accept]);
  const signUp = useCallback(async (email: string, password: string, consent: boolean) =>
    accept(await api<TokenResponse>("/auth/register", { body: { email, password, consent, consent_version: "1.0" } })), [accept]);
  const logout = useCallback(async () => {
    await api("/auth/logout", { method: "POST" }).catch(() => undefined);
    setToken(null); setUser(null);
  }, []);

  const value = useMemo(() => ({ user, ready, expired, login, signUp, logout, refresh }), [user, ready, expired, login, signUp, logout, refresh]);
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}
export const useAuth = () => useContext(Ctx);
