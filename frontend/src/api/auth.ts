import { request } from "@/api/client";

export interface AuthUser {
  id: string;
  email: string;
  username: string;
  is_active: boolean;
  is_verified: boolean;
  created_at: string;
}

export interface TokenResponse {
  access_token: string;
  refresh_token: string;
  token_type: "bearer";
  expires_in: number;
  user: AuthUser;
}

export interface PermissionState {
  internet_access: boolean;
}

export function register(input: { email: string; username: string; password: string }) {
  return request<TokenResponse>("/auth/register", { method: "POST", body: input, skipAuth: true, skipRefresh: true });
}

export function login(input: { email: string; password: string }) {
  return request<TokenResponse>("/auth/login", { method: "POST", body: input, skipAuth: true, skipRefresh: true });
}

export function refreshSession(refresh_token: string) {
  return request<TokenResponse>("/auth/refresh", { method: "POST", body: { refresh_token }, skipAuth: true, skipRefresh: true });
}

export function logout(refresh_token: string) {
  return request<{ message: string }>("/auth/logout", { method: "POST", body: { refresh_token } });
}

export function getCurrentUser(signal?: AbortSignal) {
  return request<AuthUser>("/auth/me", { signal });
}

export function getMyPermissions(signal?: AbortSignal) {
  return request<PermissionState>("/auth/permissions", { signal });
}

export function setInternetAccess(enabled: boolean) {
  return request<PermissionState>("/auth/permissions/internet-access", { method: "PUT", body: { enabled } });
}
