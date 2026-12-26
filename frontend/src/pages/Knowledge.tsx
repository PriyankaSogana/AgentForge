import { useState } from "react";
import { asInput } from "@/api/workspace";
import { ItemForm } from "@/components/workspace/ItemForm";
import { useItems } from "@/components/workspace/useItems";
import { Page, QueryStatus, cardClass, ghostButton, inputClass, primaryButton } from "@/components/workspace/shared";

export default function Knowledge() {
  const { list, editing, open, save, remove, confirmRemove } = useItems("knowledge");
  const [search, setSearch] = useState("");
  const all = list.data ?? [];
  const term = search.trim().toLowerCase();
  const docs = all.filter((item) => JSON.stringify(item.value).toLowerCase().includes(term));
  const current = all.find((item) => item.id === editing);

  return (
    <Page title="Knowledge" description="Your reference documents and notes, searchable in one place." action={<button type="button" className={primaryButton} onClick={() => open("new")}>Add document</button>}>
      {editing && <ItemForm key={editing} initial={asInput(current?.value) ?? undefined} saving={save.isPending} error={save.error?.message} onSave={(data) => save.mutate(data)} onCancel={() => open(null)} />}
      <input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Search knowledge…" aria-label="Search knowledge" className={inputClass} />
      {remove.error && <p role="alert" className="text-sm text-destructive">{remove.error.message}</p>}
      <QueryStatus loading={list.isPending} error={list.error} empty={!docs.length} emptyText={term ? "No documents match your search." : "No documents yet. Add your first one."} onRetry={() => void list.refetch()} />
      <div className="grid gap-4 md:grid-cols-2">
        {docs.map((item) => {
          const doc = asInput(item.value);
          if (!doc) return null;
          return (
            <article key={item.id} className={`${cardClass} flex flex-col gap-3`}>
              <h2 className="break-words font-semibold">{doc.title}</h2>
              <details className="text-sm text-muted-foreground">
                <summary className="cursor-pointer">View content</summary>
                <p className="mt-2 max-h-80 overflow-auto whitespace-pre-wrap break-words">{doc.content || "Empty document."}</p>
              </details>
              <div className="flex flex-wrap gap-1.5">{doc.tags.map((tag, i) => <span key={i} className="rounded-full border border-border px-2 py-0.5 text-xs">{tag}</span>)}</div>
              <div className="mt-auto flex items-center justify-between gap-2">
                <span className="text-xs text-muted-foreground">Updated {new Date(item.updated_at).toLocaleString()}</span>
                <span className="flex gap-2">
                  <button type="button" className={ghostButton} onClick={() => open(item.id)}>Edit</button>
                  <button type="button" className={ghostButton} onClick={() => confirmRemove(item.id, doc.title)}>Delete</button>
                </span>
              </div>
            </article>
          );
        })}
      </div>
    </Page>
  );
}
