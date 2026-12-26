import { useState } from "react";
import type { FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { getMyPermissions, setInternetAccess } from "@/api/auth";
import { executeAgentTask, getRuntimeHealth } from "@/api/runtime";
import { tokenStore } from "@/api/client";
import { useAuth } from "@/auth/AuthProvider";

interface RuntimeEnvelope {
  success: boolean; timestamp: string; data: Record<string, unknown>; error: string | null;
  metadata: Record<string, unknown>;
}

export default function MissionControl() {
  const { user, logout } = useAuth();
  const queryClient = useQueryClient();
  const [goal, setGoal] = useState("");
  const [result, setResult] = useState<RuntimeEnvelope | null>(null);
  const [runError, setRunError] = useState("");
  const health = useQuery({ queryKey: ["runtime", "health"], queryFn: ({ signal }) => getRuntimeHealth(signal), refetchInterval: 30000 });
  const permissions = useQuery({ queryKey: ["auth", "permissions"], queryFn: ({ signal }) => getMyPermissions(signal) });
  const permissionMutation = useMutation({
    mutationFn: (enabled: boolean) => setInternetAccess(enabled),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["auth", "permissions"] }),
  });
  const execute = useMutation({
    mutationFn: (value: string) => executeAgentTask(value),
    onSuccess: (value) => { setResult(value as RuntimeEnvelope); setRunError(""); },
    onError: (error: Error) => { setResult(null); setRunError(error.message); },
  });

  async function signOut() {
    try { await logout(); } finally { tokenStore.clear(); window.location.assign("/login"); }
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setResult(null); setRunError(""); execute.mutate(goal.trim());
  }

  const executionData = result?.data;
  const displayResult = executionData ? JSON.stringify(executionData, null, 2) : "";

  return (
    <main className="mx-auto flex w-full max-w-6xl flex-col gap-8 p-5 sm:p-8">
      <header className="flex flex-wrap items-start justify-between gap-4 border-b border-border pb-6">
        <div><p className="text-xs font-semibold uppercase tracking-[0.22em] text-primary">AgentForge AI</p><h1 className="mt-2 text-3xl font-semibold tracking-tight">Mission Control</h1><p className="mt-2 text-sm text-muted-foreground">Turn an objective into an executed AI workflow.</p></div>
        <div className="flex items-center gap-3"><span className="text-sm text-muted-foreground">{user?.username}</span><button onClick={signOut} className="rounded-lg border border-border px-3 py-2 text-sm hover:bg-muted">Sign out</button></div>
      </header>

      <section className="grid gap-4 sm:grid-cols-3">
        <div className="rounded-xl border border-border bg-card p-4"><p className="text-sm text-muted-foreground">Runtime</p><p className="mt-2 text-lg font-semibold">{health.isPending ? "Checking…" : health.data?.healthy ? "Available" : "Degraded"}</p></div>
        <div className="rounded-xl border border-border bg-card p-4"><p className="text-sm text-muted-foreground">AI provider</p><p className="mt-2 text-lg font-semibold">{health.isPending ? "Checking…" : health.data?.provider ? "Connected" : "Unavailable"}</p></div>
        <div className="rounded-xl border border-border bg-card p-4"><p className="text-sm text-muted-foreground">Planner</p><p className="mt-2 text-lg font-semibold">{health.data?.healthy ? "Ready" : "Check system health"}</p></div>
      </section>

      <section className="rounded-2xl border border-border bg-card p-5 sm:p-7">
        <div className="mb-5"><h2 className="text-xl font-semibold">Start a task</h2><p className="mt-1 text-sm text-muted-foreground">Describe the outcome you want AgentForge to deliver.</p></div>
        <form onSubmit={submit} className="space-y-4">
          <textarea value={goal} onChange={e => setGoal(e.target.value)} maxLength={4000} required rows={5} placeholder="Example: Research recent developments in agentic AI, compare the leading approaches, and prepare a concise report with sources." className="w-full resize-y rounded-xl border border-input bg-background p-4 text-sm outline-none focus:ring-2 focus:ring-ring" />
          <div className="flex flex-wrap items-center justify-between gap-3"><span className="text-xs text-muted-foreground">{goal.length}/4000 characters · Calculator is available by default.</span><button disabled={!goal.trim() || execute.isPending || !health.data?.provider} className="rounded-lg bg-primary px-5 py-2.5 text-sm font-semibold text-primary-foreground disabled:cursor-not-allowed disabled:opacity-50">{execute.isPending ? "AgentForge is working…" : "Run objective"}</button></div>
        </form>
        <div className="mt-5 rounded-xl border border-border bg-muted/30 p-4">
          <div className="flex flex-wrap items-center justify-between gap-3"><div><p className="text-sm font-medium">Web research access</p><p className="mt-1 max-w-2xl text-xs text-muted-foreground">Optional. When enabled, the Research tool can use the configured Tavily search service. This requires a Tavily API key on the server. It does not enable arbitrary internet access or code execution.</p></div><label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={permissions.data?.internet_access ?? false} disabled={permissions.isPending || permissionMutation.isPending} onChange={e => permissionMutation.mutate(e.target.checked)} /> Enable</label></div>
          {permissionMutation.isError && <p className="mt-2 text-xs text-destructive">Could not update research permission. Please retry.</p>}
        </div>
      </section>

      {(execute.isPending || result || runError) && <section className="rounded-2xl border border-border bg-card p-5 sm:p-7" aria-live="polite">
        <div className="flex items-center justify-between gap-3"><h2 className="text-lg font-semibold">Execution result</h2><span className={`rounded-full px-2.5 py-1 text-xs ${execute.isPending ? "bg-amber-500/10 text-amber-600" : result?.success ? "bg-emerald-500/10 text-emerald-600" : "bg-destructive/10 text-destructive"}`}>{execute.isPending ? "Running" : result?.success ? "Completed" : "Failed"}</span></div>
        {execute.isPending && <p className="mt-4 text-sm text-muted-foreground">Your objective is being planned and executed. This request remains open until the backend returns.</p>}
        {runError && <p className="mt-4 whitespace-pre-wrap text-sm text-destructive">{runError}</p>}
        {result && <><p className="mt-3 text-sm text-muted-foreground">{result.error ?? (result.success ? "The runtime returned a result." : "The task did not complete successfully.")}</p><pre className="mt-4 max-h-[560px] overflow-auto rounded-xl bg-muted p-4 text-xs leading-6">{displayResult}</pre></>}
      </section>}

      <footer className="text-xs text-muted-foreground">AgentForge MVP · File uploads and code execution are not enabled in this release.</footer>
    </main>
  );
}
