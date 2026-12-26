import { useState } from "react";
import { asInput } from "@/api/workspace";
import { ItemForm } from "@/components/workspace/ItemForm";
import { useItems } from "@/components/workspace/useItems";
import { Page, QueryStatus, cardClass, ghostButton, inputClass, primaryButton } from "@/components/workspace/shared";

const LABELS: Record<string, string> = { session: "Session", knowledge: "Learned", long_term: "Long term" };

export default function Memory() {
  const { list, editing, open, save, remove, confirmRemove } = useItems("memory");
  const [search, setSearch] = useState("");
  const [type, setType] = useState("all");
  const all = list.data ?? [];
  const term = search.trim().toLowerCase();
  const entries = all.filter((item) => (type === "all" || item.type === type) && `${item.key} ${JSON.stringify(item.value)}`.toLowerCase().includes(term));
  const current = all.find((item) => item.id === editing);

  return (
    <Page title="Memory" description="What your agents have remembered from past runs, plus your own notes." action={<button type="button" className={primaryButton} onClick={() => open("new")}>Add note</button>}>
      {editing && <ItemForm key={editing} initial={asInput(current?.value) ?? undefined} saving={save.isPending} error={save.error?.message} onSave={(data) => save.mutate(data)} onCancel={() => open(null)} />}
      <div className="flex flex-col gap-3 sm:flex-row">
        <input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Search memory…" aria-label="Search memory" className={inputClass} />
        <select value={type} onChange={(e) => setType(e.target.value)} aria-label="Filter by type" className={`${inputClass} sm:w-48`}>
          <option value="all">All types</option>
          {Object.entries(LABELS).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
        </select>
      </div>
      {remove.error && <p role="alert" className="text-sm text-destructive">{remove.error.message}</p>}
      <QueryStatus loading={list.isPending} error={list.error} empty={!entries.length} emptyText="No memory entries. Run a task in Mission Control or add a note." onRetry={() => void list.refetch()} />
      {entries.map((item) => {
        const note = asInput(item.value);
        const name = note?.title ?? item.key.replaceAll("_", " ");
        return (
          <article key={item.id} className={`${cardClass} flex flex-col gap-2`}>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h2 className="break-words font-semibold">{name}</h2>
              <span className="rounded-full border border-border px-2 py-0.5 text-xs">{LABELS[item.type] ?? item.type}</span>
            </div>
            <details className="text-sm text-muted-foreground">
              <summary className="cursor-pointer">View value</summary>
              <pre className="mt-2 max-h-80 overflow-auto whitespace-pre-wrap break-words text-xs">{note ? note.content : JSON.stringify(item.value, null, 2)}</pre>
            </details>
            <div className="flex items-center justify-between gap-2">
              <span className="text-xs text-muted-foreground">Updated {new Date(item.updated_at).toLocaleString()}</span>
              <span className="flex gap-2">
                {note && <button type="button" className={ghostButton} onClick={() => open(item.id)}>Edit</button>}
                <button type="button" className={ghostButton} onClick={() => confirmRemove(item.id, name)}>Delete</button>
              </span>
            </div>
          </article>
        );
      })}
    </Page>
  );
}
