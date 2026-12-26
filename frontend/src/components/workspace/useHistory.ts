import { useQuery } from "@tanstack/react-query";
import { getHistory } from "@/api/workspace";
import { useAuth } from "@/auth/AuthProvider";

export function useHistory() {
  const { user } = useAuth();
  return useQuery({ queryKey: ["workspace", user?.email, "history"], queryFn: getHistory, refetchOnMount: "always" });
}
