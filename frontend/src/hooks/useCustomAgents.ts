import {
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";

import {
  createCustomAgent,
  deleteCustomAgent,
  getCustomAgents,
  updateCustomAgent,
} from "@/api/customAgents";

import type {
  CustomAgentCreate,
  CustomAgentUpdate,
} from "@/types/customAgent";

export const customAgentsKeys = {
  all: ["custom-agents"] as const,
};

export function useCustomAgents() {
  return useQuery({
    queryKey: customAgentsKeys.all,
    queryFn: getCustomAgents,
  });
}

export function useCreateCustomAgent() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (data: CustomAgentCreate) => createCustomAgent(data),
    onSuccess: () =>
      queryClient.invalidateQueries({ queryKey: customAgentsKeys.all }),
  });
}

export function useUpdateCustomAgent() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: ({ id, data }: { id: string; data: CustomAgentUpdate }) =>
      updateCustomAgent(id, data),
    onSuccess: () =>
      queryClient.invalidateQueries({ queryKey: customAgentsKeys.all }),
  });
}

export function useDeleteCustomAgent() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (id: string) => deleteCustomAgent(id),
    onSuccess: () =>
      queryClient.invalidateQueries({ queryKey: customAgentsKeys.all }),
  });
}
