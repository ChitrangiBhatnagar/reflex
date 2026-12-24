import { demoGet, demoPost, isDemoMode } from "@/lib/demo";

const DEFAULT_API = "http://127.0.0.1:8080";

function useApiProxy(): boolean {
  const flag = process.env.NEXT_PUBLIC_REFLEX_API_PROXY;
  if (flag === "1" || flag === "true") return true;
  if (flag === "0" || flag === "false") return false;
  return !process.env.NEXT_PUBLIC_API_URL;
}

export function apiBase(): string {
  if (isDemoMode()) return DEFAULT_API;
  if (useApiProxy()) {
    return "/api/reflex";
  }
  return process.env.NEXT_PUBLIC_API_URL || DEFAULT_API;
}

export function wsUrl(): string {
  if (isDemoMode()) {
    return "ws://127.0.0.1/ws/events";
  }
  const explicit = process.env.NEXT_PUBLIC_WS_URL;
  if (explicit) {
    return explicit.replace(/\/$/, "").endsWith("/ws/events")
      ? explicit
      : `${explicit.replace(/\/$/, "")}/ws/events`;
  }
  if (useApiProxy()) {
    const wsBase = process.env.NEXT_PUBLIC_WS_URL || "ws://127.0.0.1:8080";
    return `${wsBase.replace(/\/$/, "")}/ws/events`;
  }
  const base = (process.env.NEXT_PUBLIC_API_URL || DEFAULT_API).replace(/^http/, "ws");
  return `${base.replace(/\/$/, "")}/ws/events`;
}

export function usesReflexProxy(): boolean {
  return !isDemoMode() && useApiProxy();
}

export async function apiGet<T>(path: string): Promise<T> {
  if (isDemoMode()) return demoGet<T>(path);
  const res = await fetch(`${apiBase()}${path}`, { cache: "no-store" });
  if (!res.ok) {
    throw new Error(`${path} failed: ${res.status}`);
  }
  return res.json() as Promise<T>;
}

export async function apiPost<T>(path: string, body?: unknown): Promise<T> {
  if (isDemoMode()) return demoPost<T>(path, body);
  const res = await fetch(`${apiBase()}${path}`, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(`${path} failed: ${res.status} ${text}`);
  }
  return res.json() as Promise<T>;
}
