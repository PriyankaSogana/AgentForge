import { useState } from "react";
import { useHistory } from "@/components/workspace/useHistory";
import { Page, QueryStatus, cardClass, inputClass } from "@/components/workspace/shared";

export default function ExecutionHistory() {
  const history = useHistory();
  const [search, setSearch] = useState("");
  const runs = (history.data ?? []).filter((run) => run.goal.toLowerCase().includes(search.trim().toLowerCase()));

  return (
    <Page title="Execution History" description="Your most recent 100 task runs.">
      <input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Search goals…" aria-label="Search goals" className={inputClass} />
      <QueryStatus loading={history.isPending} error={history.error} empty={!runs.length} emptyText="No runs found. Start a task in Mission Control." onRetry={() => void history.refetch()} />
      {runs.map((run, i) => (
        <article key={`${run.timestamp}-${i}`} className={cardClass}>
          <div className="flex items-start justify-between gap-3">
            <p className="whitespace-pre-wrap break-words text-sm font-medium">{run.goal}</p>
            <span className={`text-xs ${run.reflection?.success ? "text-muted-foreground" : "text-destructive"}`}>{run.reflection?.success ? "Completed" : "Failed"}</span>
          </div>
          {run.timestamp && <p className="mt-1 text-xs text-muted-foreground">{new Date(run.timestamp).toLocaleString()}</p>}
          <details className="mt-2"><summary className="cursor-pointer text-xs">Details</summary><pre className="mt-2 max-h-80 overflow-auto whitespace-pre-wrap break-words text-xs">{JSON.stringify({ result: run.result, reflection: run.reflection }, null, 2)}</pre></details>
        </article>
      ))}
    </Page>
  );
}
