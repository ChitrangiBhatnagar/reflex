export type MeshBox = { x: number; y: number; w: number; h: number };

/** Layered canvas: edge → services → workers → data. Every node sits on a lane. */
export const MESH_VIEW = { w: 920, h: 560 };

export const MESH_LAYOUT: Record<string, MeshBox> = {
  gateway: { x: 370, y: 24, w: 180, h: 68 },
  "auth-svc": { x: 48, y: 168, w: 176, h: 68 },
  "catalog-svc": { x: 372, y: 168, w: 176, h: 68 },
  "orders-svc": { x: 696, y: 168, w: 176, h: 68 },
  "payments-svc": { x: 528, y: 312, w: 176, h: 68 },
  "inventory-svc": { x: 720, y: 312, w: 176, h: 68 },
  postgres: { x: 232, y: 456, w: 176, h: 68 },
  redis: { x: 560, y: 456, w: 176, h: 68 },
};

export function meshCurve(fromId: string, toId: string): string | null {
  const a = MESH_LAYOUT[fromId];
  const b = MESH_LAYOUT[toId];
  if (!a || !b) return null;
  const x1 = a.x + a.w / 2;
  const y1 = a.y + a.h;
  const x2 = b.x + b.w / 2;
  const y2 = b.y;
  const dy = Math.max(48, Math.abs(y2 - y1) * 0.45);
  return `M ${x1} ${y1} C ${x1} ${y1 + dy}, ${x2} ${y2 - dy}, ${x2} ${y2}`;
}

export function toneFromHealth(
  id: string,
  health: Record<string, { ok?: boolean; state?: string }> | undefined,
  edges: Array<{ from: string; to: string }>,
): "green" | "red" | "amber" {
  const h = health?.[id];
  if (h?.ok === false || h?.state === "critical") return "red";
  const failing = new Set(
    Object.entries(health || {})
      .filter(([, v]) => v.ok === false || v.state === "critical")
      .map(([k]) => k),
  );
  if (h?.state === "degraded" || edges.some((e) => e.from === id && failing.has(e.to))) {
    return "amber";
  }
  return "green";
}

export function toneCss(tone: "green" | "red" | "amber"): string {
  if (tone === "red") return "var(--critical)";
  if (tone === "amber") return "var(--anomaly)";
  return "var(--healthy)";
}
