/** Shared HTTP client for the AgentForge API. */
export const API_BASE_URL: string =
  (import.meta.env.VITE_API_BASE_URL as string | undefined) ?? "http://localhost:8000";

const DEFAULT_TIMEOUT_MS = 30_000;
const ACCESS_KEY = "agentforge.access_token";
const REFRESH_KEY = "agentforge.refresh_token";

export type ApiErrorKind = "network" | "timeout" | "http" | "parse";
export class ApiError extends Error {
  readonly kind: ApiErrorKind;
  readonly status?: number;
  constructor(kind: ApiErrorKind, message: string, status?: number) {
    super(message); this.name = "ApiError"; this.kind = kind; this.status = status;
  }
}

export interface ApiEnvelope<T> {
  success: boolean; timestamp: string; data: T; error: string | null; metadata: Record<string, unknown>;
}

interface RequestOptions {
  method?: "GET" | "POST" | "PUT" | "PATCH" | "DELETE";
  body?: unknown;
  query?: Record<string, string | number | boolean | undefined>;
  timeoutMs?: number;
  signal?: AbortSignal;
  skipAuth?: boolean;
  skipRefresh?: boolean;
}

export const tokenStore = {
  getAccess: () => sessionStorage.getItem(ACCESS_KEY),
  getRefresh: () => sessionStorage.getItem(REFRESH_KEY),
  set: (access: string, refresh: string) => {
    sessionStorage.setItem(ACCESS_KEY, access); sessionStorage.setItem(REFRESH_KEY, refresh);
  },
  clear: () => { sessionStorage.removeItem(ACCESS_KEY); sessionStorage.removeItem(REFRESH_KEY); },
};

function buildUrl(path: string, query?: RequestOptions["query"]): string {
  const url = new URL(path.replace(/^\//, ""), `${API_BASE_URL}/`);
  if (query) for (const [key, value] of Object.entries(query)) if (value !== undefined) url.searchParams.set(key, String(value));
  return url.toString();
}

let refreshInFlight: Promise<string | null> | null = null;
async function refreshAccessToken(): Promise<string | null> {
  if (refreshInFlight) return refreshInFlight;
  refreshInFlight = (async () => {
  const refresh = tokenStore.getRefresh();
  if (!refresh) return null;
  try {
    const response = await fetch(buildUrl("/auth/refresh"), {
      method: "POST", headers: { "Content-Type": "application/json", Accept: "application/json" },
      body: JSON.stringify({ refresh_token: refresh }),
    });
    if (!response.ok) { tokenStore.clear(); return null; }
    const tokens = await response.json() as { access_token: string; refresh_token: string };
    tokenStore.set(tokens.access_token, tokens.refresh_token);
    return tokens.access_token;
  } catch { tokenStore.clear(); return null; }
  })();
  try { return await refreshInFlight; } finally { refreshInFlight = null; }
}

async function fetchResponse(path: string, options: RequestOptions, accessToken?: string | null): Promise<Response> {
  const { method = "GET", body, query, timeoutMs = DEFAULT_TIMEOUT_MS, signal } = options;
  const controller = new AbortController();
  const timeoutId = setTimeout(() => controller.abort(), timeoutMs);
  const onAbort = () => controller.abort();
  signal?.addEventListener("abort", onAbort);
  try {
    return await fetch(buildUrl(path, query), {
      method,
      headers: {
        "Content-Type": "application/json", Accept: "application/json",
        ...(accessToken ? { Authorization: `Bearer ${accessToken}` } : {}),
      },
      body: body !== undefined ? JSON.stringify(body) : undefined,
      signal: controller.signal,
    });
  } catch (err) {
    if (controller.signal.aborted) throw new ApiError(signal?.aborted ? "network" : "timeout", signal?.aborted ? "Request cancelled." : `Request timed out after ${timeoutMs}ms.`);
    throw new ApiError("network", err instanceof Error ? err.message : "Network request failed — is the backend running?");
  } finally {
    clearTimeout(timeoutId); signal?.removeEventListener("abort", onAbort);
  }
}

export async function request<T>(path: string, options: RequestOptions = {}): Promise<T> {
  let access = options.skipAuth ? null : tokenStore.getAccess();
  let response = await fetchResponse(path, options, access);
  if (response.status === 401 && !options.skipAuth && !options.skipRefresh && !(["/auth/login", "/auth/register", "/auth/refresh", "/auth/logout"].includes(path))) {
    access = await refreshAccessToken();
    if (access) response = await fetchResponse(path, options, access);
    else tokenStore.clear();
  }
  if (!response.ok) {
    let detail = response.statusText;
    try { const payload = await response.json() as { error?: string; detail?: string }; detail = payload.error ?? payload.detail ?? detail; } catch { /* non-JSON response */ }
    throw new ApiError("http", detail || `Request failed with status ${response.status}`, response.status);
  }
  if (response.status === 204 || response.headers.get("content-length") === "0") return undefined as T;
  const raw = await response.text();
  if (!raw) return undefined as T;
  try { return JSON.parse(raw) as T; }
  catch (err) { throw new ApiError("parse", err instanceof Error ? err.message : "Failed to parse response body."); }
}
