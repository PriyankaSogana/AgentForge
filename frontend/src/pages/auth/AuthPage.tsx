import { useState } from "react";
import type { FormEvent } from "react";
import { Link, Navigate, useNavigate } from "react-router-dom";
import { useAuth } from "@/auth/AuthProvider";

export default function AuthPage({ mode }: { mode: "login" | "register" }) {
  const isRegister = mode === "register";
  const { user, login, register } = useAuth();
  const navigate = useNavigate();
  const [email, setEmail] = useState("");
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  if (user) return <Navigate to="/mission-control" replace />;

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setError(""); setBusy(true);
    try {
      if (isRegister) await register({ email, username, password });
      else await login({ email, password });
      navigate("/mission-control", { replace: true });
    } catch (err) { setError(err instanceof Error ? err.message : "Unable to authenticate."); }
    finally { setBusy(false); }
  }

  return (
    <main className="flex min-h-screen items-center justify-center bg-background px-4 py-10 text-foreground">
      <section className="w-full max-w-md rounded-2xl border border-border bg-card p-8 shadow-xl">
        <div className="mb-8"><p className="text-xs font-semibold uppercase tracking-[0.25em] text-primary">AgentForge AI</p><h1 className="mt-3 text-2xl font-semibold">{isRegister ? "Create your workspace" : "Welcome back"}</h1><p className="mt-2 text-sm text-muted-foreground">{isRegister ? "Start working with your AI agents." : "Sign in to continue to your AI workspace."}</p></div>
        <form className="space-y-4" onSubmit={submit}>
          {isRegister && <label className="block text-sm">Username<input required minLength={3} maxLength={80} autoComplete="username" value={username} onChange={e => setUsername(e.target.value)} className="mt-1.5 w-full rounded-lg border border-input bg-background px-3 py-2.5" /></label>}
          <label className="block text-sm">Email<input required type="email" autoComplete="email" value={email} onChange={e => setEmail(e.target.value)} className="mt-1.5 w-full rounded-lg border border-input bg-background px-3 py-2.5" /></label>
          <label className="block text-sm">Password<input required type="password" minLength={isRegister ? 12 : 1} maxLength={128} autoComplete={isRegister ? "new-password" : "current-password"} value={password} onChange={e => setPassword(e.target.value)} className="mt-1.5 w-full rounded-lg border border-input bg-background px-3 py-2.5" />{isRegister && <span className="mt-1 block text-xs text-muted-foreground">At least 12 characters, including a letter and a number.</span>}</label>
          {error && <p role="alert" className="rounded-lg border border-destructive/30 bg-destructive/10 p-3 text-sm text-destructive">{error}</p>}
          <button disabled={busy} className="w-full rounded-lg bg-primary px-4 py-3 text-sm font-semibold text-primary-foreground disabled:opacity-60">{busy ? "Please wait…" : isRegister ? "Create account" : "Sign in"}</button>
        </form>
        <p className="mt-6 text-center text-sm text-muted-foreground">{isRegister ? "Already have an account? " : "New to AgentForge? "}<Link className="font-medium text-primary hover:underline" to={isRegister ? "/login" : "/register"}>{isRegister ? "Sign in" : "Create an account"}</Link></p>
      </section>
    </main>
  );
}
