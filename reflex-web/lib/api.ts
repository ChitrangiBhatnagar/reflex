import { demoGet, demoPost, isDemoMode } from "@/lib/demo";

const DEFAULT_API = "http://localhost:8080";

export function apiBase(): string {
  if (typeof window !== "undefined") {
    return process.env.NEXT_PUBLIC_API_URL || DEFAULT_API;
  }
  return process.env.NEXT_PUBLIC_API_URL || DEFAULT_API;
}

export function wsUrl(): string {
  const base = apiBase().replace(/^http/, "ws");
  return `${base.replace(/\/$/, "")}/ws/events`;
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
