import type { ReactNode } from "react";
import { PageContainer } from "@/layouts/PageContainer";

export const inputClass = "w-full rounded-lg border border-input bg-background px-3 py-2 text-sm outline-none focus:ring-2 focus:ring-ring";
export const cardClass = "rounded-xl border border-border bg-card p-4";
export const primaryButton = "rounded-lg bg-primary px-4 py-2 text-sm font-semibold text-primary-foreground disabled:opacity-50";
export const ghostButton = "rounded-lg border border-border px-3 py-1.5 text-xs hover:bg-muted disabled:opacity-50";

export function Page({ title, description, action, children }: { title: string; description: string; action?: ReactNode; children: ReactNode }) {
  return (
    <PageContainer className="flex flex-col gap-6">
      <header className="flex flex-wrap items-end justify-between gap-3 border-b border-border pb-5">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">{title}</h1>
          <p className="mt-1 text-sm text-muted-foreground">{description}</p>
        </div>
        {action}
      </header>
      {children}
    </PageContainer>
  );
}

export function QueryStatus({ loading, error, empty, emptyText, onRetry }: { loading: boolean; error: Error | null; empty: boolean; emptyText: string; onRetry: () => void }) {
  if (loading) return <p className="text-sm text-muted-foreground">Loading…</p>;
  if (error) return (
    <div className={cardClass} role="alert">
      <p className="text-sm text-destructive">{error.message}</p>
      <button type="button" className={`mt-3 ${ghostButton}`} onClick={onRetry}>Retry</button>
    </div>
  );
  if (empty) return <p className="rounded-xl border border-dashed border-border py-12 text-center text-sm text-muted-foreground">{emptyText}</p>;
  return null;
}
