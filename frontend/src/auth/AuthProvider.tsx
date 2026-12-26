import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { Navigate } from "react-router-dom";
import { getCurrentUser, login as loginRequest, logout as logoutRequest, refreshSession, register as registerRequest, type AuthUser } from "@/api/auth";
import { tokenStore } from "@/api/client";

type Credentials = { email: string; password: string };
type Registration = Credentials & { username: string };
type AuthContextValue = {
  user: AuthUser | null; loading: boolean;
  login: (value: Credentials) => Promise<void>;
  register: (value: Registration) => Promise<void>;
  logout: () => Promise<void>;
};
const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [loading, setLoading] = useState(true);

  const accept = useCallback((tokens: { access_token: string; refresh_token: string; user: AuthUser }) => {
    tokenStore.set(tokens.access_token, tokens.refresh_token);
    setUser(tokens.user);
  }, []);

  useEffect(() => {
    let active = true;
    const restore = async () => {
      const refresh = tokenStore.getRefresh();
      if (!refresh) { if (active) setLoading(false); return; }
      try {
        const access = tokenStore.getAccess();
        if (access) {
          const current = await getCurrentUser();
          if (active) setUser(current);
        } else {
          const tokens = await refreshSession(refresh);
          if (active) accept(tokens);
        }
      } catch { tokenStore.clear(); }
      finally { if (active) setLoading(false); }
    };
    void restore();
    return () => { active = false; };
  }, [accept]);

  const login = useCallback(async (value: Credentials) => accept(await loginRequest(value)), [accept]);
  const register = useCallback(async (value: Registration) => accept(await registerRequest(value)), [accept]);
  const logout = useCallback(async () => {
    const refresh = tokenStore.getRefresh();
    try { if (refresh) await logoutRequest(refresh); }
    finally { tokenStore.clear(); setUser(null); }
  }, []);

  const value = useMemo(() => ({ user, loading, login, register, logout }), [user, loading, login, register, logout]);
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const value = useContext(AuthContext);
  if (!value) throw new Error("useAuth must be used inside AuthProvider");
  return value;
}

export function RequireAuth({ children }: { children: React.ReactNode }) {
  const { user, loading } = useAuth();
  if (loading) return <div className="grid min-h-screen place-items-center text-sm text-muted-foreground">Restoring your AgentForge session…</div>;
  if (!user) return <Navigate to="/login" replace />;
  return <>{children}</>;
}
