import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { getMyPermissions, setInternetAccess } from "@/api/auth";
import { API_BASE_URL } from "@/api/client";
import { getRuntimeHealth } from "@/api/runtime";
import { useAuth } from "@/auth/AuthProvider";
import { Page, cardClass, ghostButton } from "@/components/workspace/shared";

export default function Settings() {
  const { user, logout } = useAuth();
  const client = useQueryClient();
  const permissions = useQuery({ queryKey: ["auth", "permissions"], queryFn: ({ signal }) => getMyPermissions(signal) });
  const update = useMutation({
    mutationFn: (enabled: boolean) => setInternetAccess(enabled),
    onSuccess: () => client.invalidateQueries({ queryKey: ["auth", "permissions"] }),
  });
  const health = useQuery({ queryKey: ["runtime", "health"], queryFn: ({ signal }) => getRuntimeHealth(signal) });
  const state = (ok?: boolean) => (health.isPending ? "Checking…" : ok ? "Available" : "Unavailable");

  return (
    <Page title="Settings" description="Your account, permissions and system status.">
      <section className={cardClass}>
        <h2 className="text-sm font-semibold">Account</h2>
        <p className="mt-2 text-sm">{user?.username}</p>
        <p className="text-sm text-muted-foreground">{user?.email}</p>
        <button type="button" className={`mt-3 ${ghostButton}`} onClick={() => void logout()}>Sign out</button>
      </section>
      <section className={cardClass}>
        <h2 className="text-sm font-semibold">Permissions</h2>
        <label className="mt-2 flex items-center gap-2 text-sm">
          <input type="checkbox" checked={permissions.data?.internet_access ?? false} disabled={permissions.isPending || update.isPending} onChange={(e) => update.mutate(e.target.checked)} />
          Allow web research access
        </label>
        {(permissions.error || update.error) && <p role="alert" className="mt-2 text-xs text-destructive">{(update.error ?? permissions.error)?.message}</p>}
      </section>
      <section className={cardClass}>
        <h2 className="text-sm font-semibold">System</h2>
        <dl className="mt-2 grid grid-cols-2 gap-1 text-sm">
          <dt className="text-muted-foreground">Runtime</dt><dd>{state(health.data?.runtime)}</dd>
          <dt className="text-muted-foreground">AI provider</dt><dd>{state(health.data?.provider)}</dd>
          <dt className="text-muted-foreground">Memory</dt><dd>{state(health.data?.memory)}</dd>
          <dt className="text-muted-foreground">API address</dt><dd className="break-all">{API_BASE_URL}</dd>
        </dl>
      </section>
    </Page>
  );
}
