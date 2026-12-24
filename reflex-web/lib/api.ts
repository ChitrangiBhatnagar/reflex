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

function withEventsPath(raw: string): string {
  const trimmed = raw.replace(/\/$/, "");
  return trimmed.endsWith("/ws/events") ? trimmed : `${trimmed}/ws/events`;
}

export function wsUrl(): string {
  if (isDemoMode()) {
    return "ws://127.0.0.1/ws/events";
  }
  const explicit = process.env.NEXT_PUBLIC_WS_URL;
  if (explicit) {
    return withEventsPath(explicit);
  }
  if (useApiProxy()) {
    return withEventsPath("ws://127.0.0.1:8080");
  }
  const base = (process.env.NEXT_PUBLIC_API_URL || DEFAULT_API).replace(/^http/, "ws");
  return withEventsPath(base);
}

export async function resolveWsUrl(): Promise<string> {
  if (isDemoMode()) {
    return "ws://127.0.0.1/ws/events";
  }
  try {
    const res = await fetch("/api/config", { cache: "no-store" });
    if (res.ok) {
      const body = (await res.json()) as { wsUrl?: string };
      if (body.wsUrl) return body.wsUrl;
    }
  } catch {
    // Fall back to build-time defaults when the runtime config route is unavailable.
  }
  return wsUrl();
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
