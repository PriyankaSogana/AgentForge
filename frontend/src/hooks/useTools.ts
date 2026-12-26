import { useQuery } from "@tanstack/react-query";
import {
  getToolCategories,
  getTools,
} from "@/api/tools";

export const toolsKeys = {
  all: ["tools"] as const,
  categories: ["tools", "categories"] as const,
};

export function useTools() {
  return useQuery({
    queryKey: toolsKeys.all,
    queryFn: ({ signal }) => getTools(signal),
  });
}

export function useToolCategories() {
  return useQuery({
    queryKey: toolsKeys.categories,
    queryFn: ({ signal }) => getToolCategories(signal),
  });
}
