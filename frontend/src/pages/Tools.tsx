import { useMemo, useState } from "react";
import { Search, Wrench, AlertCircle, RefreshCw } from "lucide-react";
import { PageContainer } from "@/layouts/PageContainer";
import { useToolCategories, useTools } from "@/hooks/useTools";

export default function Tools() {
  const [query, setQuery] = useState("");
  const [selectedCategory, setSelectedCategory] = useState("all");
  const [selectedTool, setSelectedTool] = useState<string | null>(null);

  const toolsQuery = useTools();
  const categoriesQuery = useToolCategories();

  const tools = toolsQuery.data?.tools ?? [];
  const categories = categoriesQuery.data?.categories ?? [];

  const filteredTools = useMemo(() => {
    const search = query.trim().toLowerCase();

    return tools.filter((tool) => {
      const matchesCategory =
        selectedCategory === "all" || tool.category === selectedCategory;

      const searchableText = [
        tool.name,
        tool.description,
        tool.category,
        ...tool.capabilities,
      ]
        .join(" ")
        .toLowerCase();

      return matchesCategory && (!search || searchableText.includes(search));
    });
  }, [tools, query, selectedCategory]);

  const activeTool =
    tools.find((tool) => tool.name === selectedTool) ?? null;

  if (toolsQuery.isLoading || categoriesQuery.isLoading) {
    return (
      <PageContainer className="flex flex-col gap-6">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-foreground">
            Tools
          </h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Loading registered tools from the backend...
          </p>
        </div>
        <div className="flex items-center gap-2 text-sm text-muted-foreground">
          <RefreshCw className="size-4 animate-spin" />
          Fetching tool registry
        </div>
      </PageContainer>
    );
  }

  if (toolsQuery.isError || categoriesQuery.isError) {
    const error = toolsQuery.error ?? categoriesQuery.error;

    return (
      <PageContainer className="flex flex-col gap-6">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-foreground">
            Tools
          </h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Registered execution capabilities.
          </p>
        </div>

        <div className="rounded-lg border border-destructive/30 bg-destructive/5 p-5">
          <div className="flex items-center gap-2 font-medium text-foreground">
            <AlertCircle className="size-4 text-destructive" />
            Unable to load tools
          </div>
          <p className="mt-2 text-sm text-muted-foreground">
            {error instanceof Error ? error.message : "An unexpected error occurred."}
          </p>
          <button
            type="button"
            onClick={() => {
              void toolsQuery.refetch();
              void categoriesQuery.refetch();
            }}
            className="mt-4 rounded-md border border-border px-3 py-2 text-sm hover:bg-surface-2"
          >
            Retry
          </button>
        </div>
      </PageContainer>
    );
  }

  return (
    <PageContainer className="flex flex-col gap-7">
      <div className="border-b border-border pb-6">
        <div className="flex items-center gap-2">
          <Wrench className="size-5 text-muted-foreground" />
          <h1 className="text-2xl font-semibold tracking-tight text-foreground">
            Tools
          </h1>
        </div>
        <p className="mt-1.5 text-sm text-muted-foreground">
          Browse the tools currently registered and enabled in the AgentForge runtime.
        </p>

        <div className="mt-5 flex flex-wrap gap-6">
          <div>
            <p className="text-2xl font-semibold text-foreground">{tools.length}</p>
            <p className="text-xs text-muted-foreground">Registered tools</p>
          </div>
          <div>
            <p className="text-2xl font-semibold text-foreground">{categories.length}</p>
            <p className="text-xs text-muted-foreground">Categories</p>
          </div>
        </div>
      </div>

      <div className="flex flex-col gap-3 sm:flex-row">
        <div className="relative flex-1">
          <Search className="absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" />
          <input
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="Search tools, descriptions or capabilities..."
            aria-label="Search tools"
            className="h-10 w-full rounded-md border border-border bg-background pl-9 pr-3 text-sm outline-none focus-visible:ring-2 focus-visible:ring-primary"
          />
        </div>

        <select
          value={selectedCategory}
          onChange={(event) => setSelectedCategory(event.target.value)}
          aria-label="Filter by category"
          className="h-10 rounded-md border border-border bg-background px-3 text-sm outline-none focus-visible:ring-2 focus-visible:ring-primary"
        >
          <option value="all">All categories</option>
          {categories.map((category) => (
            <option key={category} value={category}>
              {category}
            </option>
          ))}
        </select>
      </div>

      {filteredTools.length === 0 ? (
        <div className="rounded-lg border border-dashed border-border py-14 text-center">
          <Wrench className="mx-auto size-6 text-muted-foreground" />
          <p className="mt-3 text-sm font-medium text-foreground">
            No registered tools found
          </p>
          <p className="mt-1 text-xs text-muted-foreground">
            Try changing your search or category filter.
          </p>
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-3">
          {filteredTools.map((tool) => (
            <button
              key={tool.name}
              type="button"
              onClick={() => setSelectedTool(tool.name)}
              className="flex flex-col gap-4 rounded-lg border border-border bg-card p-4 text-left transition-colors hover:border-primary/50 hover:bg-surface-2 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
            >
              <div className="flex items-start justify-between gap-3">
                <div className="flex min-w-0 items-center gap-3">
                  <div className="flex size-9 shrink-0 items-center justify-center rounded-md bg-surface-2">
                    <Wrench className="size-4 text-muted-foreground" />
                  </div>
                  <div className="min-w-0">
                    <p className="truncate text-sm font-semibold text-foreground">
                      {tool.name}
                    </p>
                    <p className="text-xs capitalize text-muted-foreground">
                      {tool.category}
                    </p>
                  </div>
                </div>
                <span className="rounded-full border border-border px-2 py-1 text-[10px] text-muted-foreground">
                  Registered
                </span>
              </div>

              <p className="line-clamp-3 text-sm leading-relaxed text-muted-foreground">
                {tool.description}
              </p>

              <div className="mt-auto border-t border-border pt-3">
                <p className="mb-2 text-xs font-medium text-foreground">
                  Capabilities
                </p>
                <div className="flex flex-wrap gap-1.5">
                  {tool.capabilities.length > 0 ? (
                    tool.capabilities.map((capability) => (
                      <span
                        key={capability}
                        className="rounded-md bg-surface-2 px-2 py-1 text-[11px] text-muted-foreground"
                      >
                        {capability}
                      </span>
                    ))
                  ) : (
                    <span className="text-xs text-muted-foreground">
                      No capabilities declared
                    </span>
                  )}
                </div>
              </div>
            </button>
          ))}
        </div>
      )}

      {activeTool && (
        <div
          className="fixed inset-0 z-50 flex justify-end bg-black/40"
          onMouseDown={(event) => {
            if (event.target === event.currentTarget) setSelectedTool(null);
          }}
        >
          <section
            role="dialog"
            aria-modal="true"
            aria-labelledby="tool-detail-title"
            className="h-full w-full max-w-lg overflow-y-auto border-l border-border bg-background p-5 shadow-xl"
          >
            <div className="mb-6 flex items-center justify-between gap-3">
              <h2
                id="tool-detail-title"
                className="text-lg font-semibold text-foreground"
              >
                {activeTool.name}
              </h2>
              <button
                type="button"
                onClick={() => setSelectedTool(null)}
                className="rounded-md border border-border px-3 py-1.5 text-sm hover:bg-surface-2"
              >
                Close
              </button>
            </div>

            <div className="flex flex-col gap-5">
              <div>
                <p className="mb-1 text-xs font-medium text-muted-foreground">
                  Category
                </p>
                <p className="text-sm capitalize text-foreground">
                  {activeTool.category}
                </p>
              </div>

              <div>
                <p className="mb-1 text-xs font-medium text-muted-foreground">
                  Description
                </p>
                <p className="text-sm leading-relaxed text-foreground">
                  {activeTool.description}
                </p>
              </div>

              <div>
                <p className="mb-2 text-xs font-medium text-muted-foreground">
                  Capabilities
                </p>
                <div className="flex flex-wrap gap-2">
                  {activeTool.capabilities.length > 0 ? (
                    activeTool.capabilities.map((capability) => (
                      <span
                        key={capability}
                        className="rounded-md border border-border px-2.5 py-1 text-xs text-foreground"
                      >
                        {capability}
                      </span>
                    ))
                  ) : (
                    <p className="text-sm text-muted-foreground">
                      No capabilities declared.
                    </p>
                  )}
                </div>
              </div>

              <div>
                <p className="mb-2 text-xs font-medium text-muted-foreground">
                  Input schema
                </p>
                <pre className="overflow-x-auto rounded-md border border-border bg-surface-2 p-3 text-xs leading-relaxed text-foreground">
                  {JSON.stringify(activeTool.input_schema, null, 2)}
                </pre>
              </div>
            </div>
          </section>
        </div>
      )}
    </PageContainer>
  );
}
