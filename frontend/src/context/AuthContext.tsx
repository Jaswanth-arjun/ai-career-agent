import { createContext, useCallback, useContext, useEffect, useState, ReactNode } from "react";
import { get, post, tokenStore } from "../lib/api";
import type { MeResponse, User } from "../lib/types";

interface AuthCtx {
  user: User | null;
  aiMode: "llm" | "heuristic";
  unread: number;
  loading: boolean;
  login: (email: string, password: string) => Promise<User>;
  register: (email: string, password: string, fullName: string) => Promise<User>;
  logout: () => Promise<void>;
  refresh: () => Promise<void>;
  setUnread: (value: number) => void;
}

const AuthContext = createContext<AuthCtx | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [aiMode, setAiMode] = useState<"llm" | "heuristic">("heuristic");
  const [unread, setUnread] = useState(0);
  const [loading, setLoading] = useState(true);

  const applyMe = useCallback((me: MeResponse) => {
    setUser(me.user);
    setAiMode(me.ai_mode);
    setUnread(me.unread_notifications || 0);
  }, []);

  const refresh = useCallback(async () => {
    if (!tokenStore.get()) {
      setUser(null);
      setLoading(false);
      return;
    }
    try {
      const me = await get<MeResponse>("/auth/me");
      applyMe(me);
    } catch {
      setUser(null);
      tokenStore.clear();
    } finally {
      setLoading(false);
    }
  }, [applyMe]);

  useEffect(() => {
    void refresh();
    const onLogout = () => {
      setUser(null);
      setUnread(0);
    };
    window.addEventListener("auth:logout", onLogout);
    return () => window.removeEventListener("auth:logout", onLogout);
  }, [refresh]);

  const login = useCallback(
    async (email: string, password: string) => {
      const res = await post<{ access_token: string; user: User }>("/auth/login", { email, password });
      tokenStore.set(res.access_token);
      const me = await get<MeResponse>("/auth/me");
      applyMe(me);
      return me.user;
    },
    [applyMe],
  );

  const register = useCallback(
    async (email: string, password: string, fullName: string) => {
      const res = await post<{ access_token: string; user: User }>("/auth/register", {
        email,
        password,
        full_name: fullName,
      });
      tokenStore.set(res.access_token);
      const me = await get<MeResponse>("/auth/me");
      applyMe(me);
      return me.user;
    },
    [applyMe],
  );

  const logout = useCallback(async () => {
    try {
      await post("/auth/logout");
    } catch {
      /* token may already be invalid */
    }
    tokenStore.clear();
    setUser(null);
    setUnread(0);
  }, []);

  return (
    <AuthContext.Provider
      value={{ user, aiMode, unread, loading, login, register, logout, refresh, setUnread }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}
