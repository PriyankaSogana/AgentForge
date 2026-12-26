import { request } from "@/api/client";
import type {
  CustomAgent,
  CustomAgentCreate,
  CustomAgentUpdate,
} from "@/types/customAgent";

export async function getCustomAgents(): Promise<CustomAgent[]> {
  return request<CustomAgent[]>("/agents");
}

export async function createCustomAgent(
  data: CustomAgentCreate,
): Promise<CustomAgent> {
  return request<CustomAgent>("/agents", {
    method: "POST",
    body: data,
  });
}

export async function updateCustomAgent(
  id: string,
  data: CustomAgentUpdate,
): Promise<CustomAgent> {
  return request<CustomAgent>(`/agents/${encodeURIComponent(id)}`, {
    method: "PUT",
    body: data,
  });
}

export async function deleteCustomAgent(id: string): Promise<void> {
  return request<void>(`/agents/${encodeURIComponent(id)}`, {
    method: "DELETE",
  });
}
