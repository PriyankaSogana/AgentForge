import { request } from "@/api/client";

export interface RegisteredTool {
  name: string;
  description: string;
  category: string;
  capabilities: string[];
  input_schema: Record<string, unknown>;
}

export interface ToolListResponse {
  total: number;
  tools: RegisteredTool[];
}

export interface ToolCategoriesResponse {
  total: number;
  categories: string[];
}

export function getTools(signal?: AbortSignal): Promise<ToolListResponse> {
  return request<ToolListResponse>("/tools", { signal });
}

export function getToolCategories(
  signal?: AbortSignal,
): Promise<ToolCategoriesResponse> {
  return request<ToolCategoriesResponse>("/tools/categories", { signal });
}

export function getToolDetails(
  name: string,
  signal?: AbortSignal,
): Promise<RegisteredTool> {
  return request<RegisteredTool>(`/tools/${encodeURIComponent(name)}`, {
    signal,
  });
}
