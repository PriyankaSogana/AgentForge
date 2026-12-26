import { request } from "@/api/client";

export type ItemKind = "knowledge" | "memory" | "workflow";

export interface ItemInput { title: string; content: string; tags: string[]; steps: string[] }

export interface Item {
  id: string;
  key: string;
  type: string;
  value: unknown;
  created_at: string;
  updated_at: string;
}

export interface HistoryEntry {
  goal: string;
  timestamp?: string;
  result: unknown;
  reflection: { success?: boolean; reason?: string } | null;
}

export const listItems = (kind: ItemKind) => request<Item[]>(`/workspace/${kind}`);
export const saveItem = (kind: ItemKind, data: ItemInput, id?: string) =>
  request<Item>(`/workspace/${kind}${id ? `/${id}` : ""}`, { method: id ? "PUT" : "POST", body: data });
export const deleteItem = (kind: ItemKind, id: string) =>
  request<void>(`/workspace/${kind}/${id}`, { method: "DELETE" });
export const getHistory = () => request<HistoryEntry[]>("/workspace/history");

/** Items created by the user carry a title; agent-written memory does not. */
export function asInput(value: unknown): ItemInput | null {
  if (!value || typeof value !== "object" || !("title" in value)) return null;
  const v = value as Partial<ItemInput>;
  return { title: String(v.title), content: v.content ?? "", tags: v.tags ?? [], steps: v.steps ?? [] };
}
