/** Paths the Ops Console may forward to reflex-api (no open proxy). */

const ALLOWED_EXACT = new Set([
  "api/incidents",
  "api/events/recent",
  "api/events/ws-token",
  "api/system/graph",
  "api/chaos/scenarios",
  "api/chaos/inject",
  "api/approvals/pending",
  "api/learning/effectiveness",
  "api/memory/map",
]);

export function normalizeProxyPath(segments: string[]): string {
  return segments.map((s) => s.replace(/\/+$/, "")).filter(Boolean).join("/");
}

export function isAllowedProxyPath(path: string): boolean {
  const p = path.replace(/^\/+/, "").split("?")[0];
  if (ALLOWED_EXACT.has(p)) {
    return true;
  }
  if (p.startsWith("api/incidents/")) {
    return true;
  }
  if (p.startsWith("api/approvals/") && p.endsWith("/decide")) {
    return true;
  }
  return false;
}

const HOP_BY_HOP = new Set([
  "connection",
  "keep-alive",
  "proxy-authenticate",
  "proxy-authorization",
  "te",
  "trailers",
  "transfer-encoding",
  "upgrade",
]);

/** Strip hop-by-hop headers before returning an upstream response to the browser. */
export function filterUpstreamResponseHeaders(headers: Headers): Headers {
  const out = new Headers();
  headers.forEach((value, key) => {
    if (HOP_BY_HOP.has(key.toLowerCase())) {
      return;
    }
    out.append(key, value);
  });
  return out;
}