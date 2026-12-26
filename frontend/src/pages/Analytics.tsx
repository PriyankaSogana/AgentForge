import { useHistory } from "@/components/workspace/useHistory";
import { useItems } from "@/components/workspace/useItems";
import { Page, QueryStatus, cardClass } from "@/components/workspace/shared";

export default function Analytics() {
  const history = useHistory();
  const workflows = useItems("workflow").list;
  const knowledge = useItems("knowledge").list;
  const memory = useItems("memory").list;
  const queries = [history, workflows, knowledge, memory];
  const error = queries.find((q) => q.error)?.error ?? null;
  const loading = queries.some((q) => q.isPending);

  const runs = history.data ?? [];
  const succeeded = runs.filter((r) => r.reflection?.success).length;
  const stats = [
    ["Recent runs", runs.length],
    ["Successful", succeeded],
    ["Failed", runs.length - succeeded],
    ["Success rate", runs.length ? `${Math.round((succeeded / runs.length) * 100)}%` : "—"],
    ["Workflows", workflows.data?.length ?? 0],
    ["Knowledge documents", knowledge.data?.length ?? 0],
    ["Memory entries", memory.data?.length ?? 0],
  ];

  const perDay = new Map<string, number>();
  for (const run of runs) {
    if (!run.timestamp) continue;
    const day = new Date(run.timestamp).toLocaleDateString();
    perDay.set(day, (perDay.get(day) ?? 0) + 1);
  }
  const days = [...perDay].slice(0, 14).reverse();
  const max = Math.max(1, ...days.map(([, count]) => count));

  return (
    <Page title="Analytics" description="Live numbers from your own account. Run figures cover the latest 100 runs.">
      <QueryStatus loading={loading} error={error} empty={false} emptyText="" onRetry={() => queries.forEach((q) => void q.refetch())} />
      {!loading && !error && <>
        <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
          {stats.map(([label, value]) => <div key={label} className={cardClass}><p className="text-xs text-muted-foreground">{label}</p><p className="mt-1 text-2xl font-semibold">{value}</p></div>)}
        </div>
        <section className={cardClass}>
          <h2 className="text-sm font-semibold">Runs per day</h2>
          {!days.length && <p className="mt-2 text-sm text-muted-foreground">No runs yet.</p>}
          <ul className="mt-3 flex flex-col gap-2">
            {days.map(([day, count]) => (
              <li key={day} className="flex items-center gap-3 text-xs">
                <span className="w-24 shrink-0 text-muted-foreground">{day}</span>
                <span className="h-2 flex-1"><span className="block h-2 rounded bg-primary" style={{ width: `${(count / max) * 100}%` }} /></span>
                <span className="w-8 text-right">{count}</span>
              </li>
            ))}
          </ul>
        </section>
      </>}
    </Page>
  );
}
