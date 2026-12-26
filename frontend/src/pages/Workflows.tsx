import { useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { executeAgentTask } from "@/api/runtime";
import { asInput } from "@/api/workspace";
import { ItemForm } from "@/components/workspace/ItemForm";
import { useItems } from "@/components/workspace/useItems";
import { Page, QueryStatus, cardClass, ghostButton, primaryButton } from "@/components/workspace/shared";

interface StepRun { status: "running" | "completed" | "failed"; output: string }
interface Run { id: string; steps: StepRun[] }

export default function Workflows() {
  const { list, editing, open, save, remove, confirmRemove } = useItems("workflow");
  const client = useQueryClient();
  const [run, setRun] = useState<Run | null>(null);
  const running = run?.steps.at(-1)?.status === "running";
  const all = list.data ?? [];
  const current = all.find((item) => item.id === editing);

  /** Runs steps one by one, handing each result to the next; stops at the first failure. */
  async function start(id: string, steps: string[]) {
    const done: StepRun[] = [];
    let previous = "";
    for (const step of steps) {
      setRun({ id, steps: [...done, { status: "running", output: "" }] });
      const goal = previous ? `${step}\n\nPrevious step result:\n${previous.slice(0, 1500)}` : step;
      let result: StepRun;
      try {
        const response = await executeAgentTask(goal.slice(0, 4000));
        previous = JSON.stringify((response.data as { result?: unknown })?.result ?? response.data);
        result = response.success
          ? { status: "completed", output: JSON.stringify(response.data, null, 2) }
          : { status: "failed", output: response.error ?? "Step failed." };
      } catch (error) {
        result = { status: "failed", output: error instanceof Error ? error.message : "Step failed." };
      }
      done.push(result);
      setRun({ id, steps: [...done] });
      if (result.status === "failed") break;
    }
    await client.invalidateQueries({ queryKey: ["workspace"] });
  }

  return (
    <Page title="Workflows" description="Save multi-step objectives and run them in order. Keep this page open while a workflow runs." action={<button type="button" className={primaryButton} onClick={() => open("new")}>New workflow</button>}>
      {editing && <ItemForm key={editing} withSteps initial={asInput(current?.value) ?? undefined} saving={save.isPending} error={save.error?.message} onSave={(data) => save.mutate(data)} onCancel={() => open(null)} />}
      {remove.error && <p role="alert" className="text-sm text-destructive">{remove.error.message}</p>}
      <QueryStatus loading={list.isPending} error={list.error} empty={!all.length} emptyText="No workflows yet. Create one to chain several objectives." onRetry={() => void list.refetch()} />
      {all.map((item) => {
        const flow = asInput(item.value);
        if (!flow) return null;
        const state = run?.id === item.id ? run.steps : [];
        return (
          <article key={item.id} className={`${cardClass} flex flex-col gap-3`}>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h2 className="break-words font-semibold">{flow.title}</h2>
              <span className="flex gap-2">
                <button type="button" className={primaryButton} disabled={running} onClick={() => void start(item.id, flow.steps)}>{running && run?.id === item.id ? "Running…" : "Run"}</button>
                <button type="button" className={ghostButton} disabled={running} onClick={() => open(item.id)}>Edit</button>
                <button type="button" className={ghostButton} disabled={running} onClick={() => confirmRemove(item.id, flow.title)}>Delete</button>
              </span>
            </div>
            {flow.content && <p className="text-sm text-muted-foreground">{flow.content}</p>}
            <ol className="flex flex-col gap-2">
              {flow.steps.map((step, i) => (
                <li key={i} className="rounded-lg border border-border p-3 text-sm">
                  <div className="flex items-start justify-between gap-3">
                    <span className="whitespace-pre-wrap break-words">{i + 1}. {step}</span>
                    {state[i] && <span className={`text-xs capitalize ${state[i].status === "failed" ? "text-destructive" : "text-muted-foreground"}`}>{state[i].status}</span>}
                  </div>
                  {state[i]?.output && <details className="mt-2"><summary className="cursor-pointer text-xs">Output</summary><pre className="mt-2 max-h-72 overflow-auto whitespace-pre-wrap break-words text-xs">{state[i].output}</pre></details>}
                </li>
              ))}
            </ol>
          </article>
        );
      })}
    </Page>
  );
}
