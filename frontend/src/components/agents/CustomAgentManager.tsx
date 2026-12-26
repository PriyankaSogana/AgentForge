import { useState } from "react";
import { Pencil, Plus, RefreshCw, Trash2, X } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Badge } from "@/components/ui/badge";
import { useEffect } from "react";
import {
  useCreateCustomAgent,
  useCustomAgents,
  useDeleteCustomAgent,
  useUpdateCustomAgent,
} from "@/hooks/useCustomAgents";

import type {
  CustomAgent,
  CustomAgentCreate,
} from "@/types/customAgent";

const emptyForm = {
  name: "",
  role: "",
  description: "",
  capabilities: "[]",
  allowed_tools: "",
  input_contract: "{}",
  output_contract: "{}",
  metadata: "{}",
};

function formatError(error: unknown): string {
  return error instanceof Error ? error.message : "Something went wrong.";
}

interface CustomAgentManagerProps {
  open?: boolean;
  onOpenHandled?: () => void;
}

export function CustomAgentManager({
  open = false,
  onOpenHandled,
}: CustomAgentManagerProps) {
  const agentsQuery = useCustomAgents();
  const createMutation = useCreateCustomAgent();
  const updateMutation = useUpdateCustomAgent();
  const deleteMutation = useDeleteCustomAgent();

  const [form, setForm] = useState(emptyForm);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [formOpen, setFormOpen] = useState(false);
  const [formError, setFormError] = useState("");

  const agents = agentsQuery.data ?? [];
  const saving = createMutation.isPending || updateMutation.isPending;

  useEffect(() => {
    if (open) {
      openCreate();
      onOpenHandled?.();
    }
  }, [open]);

  function openCreate() {
    setForm(emptyForm);
    setEditingId(null);
    setFormError("");
    setFormOpen(true);
  }

  function openEdit(agent: CustomAgent) {
    setForm({
      name: agent.name,
      role: agent.role,
      description: agent.description,
      capabilities: JSON.stringify(agent.capabilities, null, 2),
      allowed_tools: agent.allowed_tools.join(", "),
      input_contract: JSON.stringify(agent.input_contract, null, 2),
      output_contract: JSON.stringify(agent.output_contract, null, 2),
      metadata: JSON.stringify(agent.metadata, null, 2),
    });
    setEditingId(agent.id);
    setFormError("");
    setFormOpen(true);
  }

  function closeForm() {
    setFormOpen(false);
    setEditingId(null);
    setForm(emptyForm);
    setFormError("");
  }

  function updateField(
    field: keyof typeof emptyForm,
    value: string,
  ) {
    setForm((current) => ({ ...current, [field]: value }));
  }

  function parseObject(value: string, field: string): Record<string, unknown> {
    const parsed: unknown = JSON.parse(value);
    if (
      parsed === null ||
      typeof parsed !== "object" ||
      Array.isArray(parsed)
    ) {
      throw new Error(`${field} must be a JSON object.`);
    }
    return parsed as Record<string, unknown>;
  }

  async function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setFormError("");

    try {
      const payload: CustomAgentCreate = {
        name: form.name.trim(),
        role: form.role.trim(),
        description: form.description.trim(),
        capabilities: JSON.parse(form.capabilities),
        allowed_tools: form.allowed_tools
          .split(",")
          .map((tool) => tool.trim())
          .filter(Boolean),
        input_contract: parseObject(form.input_contract, "Input contract"),
        output_contract: parseObject(form.output_contract, "Output contract"),
        metadata: parseObject(form.metadata, "Metadata"),
      };

      if (!Array.isArray(payload.capabilities)) {
        throw new Error("Capabilities must be a JSON array.");
      }

      if (editingId) {
        await updateMutation.mutateAsync({
          id: editingId,
          data: payload,
        });
      } else {
        await createMutation.mutateAsync(payload);
      }

      closeForm();
    } catch (error) {
      setFormError(formatError(error));
    }
  }

  async function handleDelete(agent: CustomAgent) {
    if (!window.confirm(`Delete "${agent.name}"? This cannot be undone.`)) {
      return;
    }

    try {
      await deleteMutation.mutateAsync(agent.id);
    } catch (error) {
      setFormError(formatError(error));
    }
  }

  return (
    <section className="flex flex-col gap-5 border-t border-border pt-7">
      <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
        <div>
          <h2 className="text-lg font-semibold text-foreground">
            My Custom Agents
          </h2>
          <p className="mt-1 text-sm text-muted-foreground">
            Create and manage your own persistent agent configurations.
          </p>
        </div>

        <div className="flex gap-2">
          <Button
            variant="outline"
            size="sm"
            onClick={() => void agentsQuery.refetch()}
            disabled={agentsQuery.isFetching}
          >
            <RefreshCw className="size-3.5" />
            Refresh
          </Button>
          <Button size="sm" onClick={openCreate}>
            <Plus className="size-4" />
            Create Custom Agent
          </Button>
        </div>
      </div>

      {agentsQuery.isPending && (
        <p className="text-sm text-muted-foreground">
          Loading your custom agents...
        </p>
      )}

      {agentsQuery.isError && (
        <div className="rounded-lg border border-destructive/30 p-4">
          <p className="text-sm text-destructive">
            Could not load custom agents: {formatError(agentsQuery.error)}
          </p>
          <Button
            className="mt-3"
            variant="outline"
            size="sm"
            onClick={() => void agentsQuery.refetch()}
          >
            Retry
          </Button>
        </div>
      )}

      {formError && !formOpen && (
        <p className="text-sm text-destructive">{formError}</p>
      )}

      {!agentsQuery.isPending &&
        !agentsQuery.isError &&
        agents.length === 0 && (
          <div className="rounded-lg border border-dashed border-border p-8 text-center">
            <p className="text-sm font-medium text-foreground">
              No custom agents yet
            </p>
            <p className="mt-1 text-sm text-muted-foreground">
              Create your first agent configuration to get started.
            </p>
          </div>
        )}

      {agents.length > 0 && (
        <div className="grid gap-3 md:grid-cols-2">
          {agents.map((agent) => (
            <article
              key={agent.id}
              className="flex flex-col gap-3 rounded-lg border border-border bg-surface p-4"
            >
              <div className="flex items-start justify-between gap-3">
                <div className="min-w-0">
                  <h3 className="truncate text-sm font-semibold text-foreground">
                    {agent.name}
                  </h3>
                  <Badge className="mt-2">{agent.role}</Badge>
                </div>
                <div className="flex shrink-0 gap-1">
                  <Button
                    variant="ghost"
                    size="icon"
                    aria-label={`Edit ${agent.name}`}
                    onClick={() => openEdit(agent)}
                  >
                    <Pencil />
                  </Button>
                  <Button
                    variant="ghost"
                    size="icon"
                    aria-label={`Delete ${agent.name}`}
                    disabled={deleteMutation.isPending}
                    onClick={() => void handleDelete(agent)}
                  >
                    <Trash2 className="text-destructive" />
                  </Button>
                </div>
              </div>

              <p className="line-clamp-3 text-sm text-muted-foreground">
                {agent.description}
              </p>

              <div className="flex flex-wrap gap-1.5">
                {agent.allowed_tools.map((tool) => (
                  <Badge key={tool} variant="outline">
                    {tool}
                  </Badge>
                ))}
              </div>

              <p className="text-xs text-subtle-foreground">
                Updated {new Date(agent.updated_at).toLocaleString()}
              </p>
            </article>
          ))}
        </div>
      )}

      {formOpen && (
        <div className="rounded-lg border border-border bg-surface p-5">
          <div className="mb-5 flex items-center justify-between">
            <h3 className="text-base font-semibold text-foreground">
              {editingId ? "Edit Custom Agent" : "Create Custom Agent"}
            </h3>
            <Button
              variant="ghost"
              size="icon"
              aria-label="Close form"
              onClick={closeForm}
            >
              <X />
            </Button>
          </div>

          <form onSubmit={(event) => void handleSubmit(event)}>
            <div className="grid gap-4 sm:grid-cols-2">
              <div className="flex flex-col gap-2">
                <Label htmlFor="custom-agent-name">Name</Label>
                <Input
                  id="custom-agent-name"
                  required
                  maxLength={100}
                  value={form.name}
                  onChange={(event) => updateField("name", event.target.value)}
                  placeholder="Research Assistant"
                />
              </div>

              <div className="flex flex-col gap-2">
                <Label htmlFor="custom-agent-role">Role</Label>
                <Input
                  id="custom-agent-role"
                  required
                  maxLength={80}
                  value={form.role}
                  onChange={(event) => updateField("role", event.target.value)}
                  placeholder="researcher"
                />
              </div>
            </div>

            <div className="mt-4 flex flex-col gap-2">
              <Label htmlFor="custom-agent-description">Description</Label>
              <textarea
                id="custom-agent-description"
                required
                maxLength={5000}
                rows={3}
                value={form.description}
                onChange={(event) =>
                  updateField("description", event.target.value)
                }
                className="w-full rounded-md border border-border bg-surface-2 px-3 py-2 text-sm text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
                placeholder="Describe what this agent is responsible for..."
              />
            </div>

            <div className="mt-4 flex flex-col gap-2">
              <Label htmlFor="custom-agent-tools">
                Allowed tools (comma-separated)
              </Label>
              <Input
                id="custom-agent-tools"
                value={form.allowed_tools}
                onChange={(event) =>
                  updateField("allowed_tools", event.target.value)
                }
                placeholder="web_search, calculator"
              />
            </div>

            {(
              [
                ["capabilities", "Capabilities (JSON array)"],
                ["input_contract", "Input contract (JSON object)"],
                ["output_contract", "Output contract (JSON object)"],
                ["metadata", "Metadata (JSON object)"],
              ] as const
            ).map(([field, label]) => (
              <div key={field} className="mt-4 flex flex-col gap-2">
                <Label htmlFor={`custom-agent-${field}`}>{label}</Label>
                <textarea
                  id={`custom-agent-${field}`}
                  rows={field === "capabilities" ? 4 : 3}
                  value={form[field]}
                  onChange={(event) => updateField(field, event.target.value)}
                  spellCheck={false}
                  className="w-full rounded-md border border-border bg-surface-2 px-3 py-2 font-mono text-xs text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
                />
              </div>
            ))}

            {formError && (
              <p className="mt-4 text-sm text-destructive">{formError}</p>
            )}

            <div className="mt-5 flex justify-end gap-2">
              <Button type="button" variant="outline" onClick={closeForm}>
                Cancel
              </Button>
              <Button type="submit" disabled={saving}>
                {saving
                  ? "Saving..."
                  : editingId
                    ? "Save Changes"
                    : "Create Agent"}
              </Button>
            </div>
          </form>
        </div>
      )}
    </section>
  );
}
