"use client";

import { useEffect, useMemo, useState } from "react";
import { apiGet } from "@/lib/api";
import { labelService, labelStatus } from "@/lib/labels";
import type { SystemGraphResponse } from "@/lib/types";
import { useReflexEvents } from "@/lib/useReflexEvents";

const LAYOUT: Record<string, { x: number; y: number; w: number; h: number }> = {
  gateway: { x: 260, y: 16, w: 200, h: 56 },
  "auth-svc": { x: 24, y: 120, w: 160, h: 56 },
  "catalog-svc": { x: 220, y: 120, w: 160, h: 56 },
  "orders-svc": { x: 416, y: 120, w: 160, h: 56 },
  "payments-svc": { x: 320, y: 230, w: 160, h: 56 },
  "inventory-svc": { x: 520, y: 230, w: 160, h: 56 },
  postgres: { x: 24, y: 320, w: 160, h: 56 },
  redis: { x: 220, y: 320, w: 160, h: 56 },
};

type Tone = "green" | "red" | "amber";

function toneColor(tone: Tone): string {
  if (tone === "red") return "var(--critical)";
  if (tone === "amber") return "var(--anomaly)";
  return "var(--healthy)";
}

function failingIds(health: SystemGraphResponse["health"] | undefined): Set<string> {
  const out = new Set<string>();
  for (const [id, h] of Object.entries(health || {})) {
    if (h.ok === false || h.state === "critical") out.add(id);
  }
  return out;
}

function nodeTone(
  id: string,
  health: SystemGraphResponse["health"] | undefined,
  edges: Array<{ from: string; to: string }>,
): Tone {
  const h = health?.[id];
  if (h?.ok === false || h?.state === "critical") return "red";
  const failing = failingIds(health);
  const depends = edges.some((e) => e.from === id && failing.has(e.to));
  if (depends || h?.state === "degraded") return "amber";
  return "green";
}

type Detail = {
  id: string;
  purpose: string;
  health: SystemGraphResponse["health"][string];
  logs: string;
};

export function ArchitectureMap({
  highlight,
  compact = false,
}: {
  highlight?: string | null;
  compact?: boolean;
}) {
  const [data, setData] = useState<SystemGraphResponse | null>(null);
  const [selected, setSelected] = useState<string | null>(null);
  const [detail, setDetail] = useState<Detail | null>(null);

  const load = async () => {
    try {
      setData(await apiGet<SystemGraphResponse>("/api/system/graph"));
    } catch {
      // keep last
    }
  };

  useReflexEvents((ev) => {
    if (ev.type === "chaos_injected" || ev.type === "incident_status" || ev.type === "agent_event") {
      void load();
    }
  });

  useEffect(() => {
    void load();
    const id = setInterval(() => void load(), 4000);
    return () => clearInterval(id);
  }, []);

  useEffect(() => {
    const id = selected || highlight || null;
    if (!id) {
      setDetail(null);
      return;
    }
    let cancelled = false;
    void apiGet<Detail>(`/api/system/services/${id}`)
      .then((d) => {
        if (!cancelled) setDetail(d);
      })
      .catch(() => {
        if (!cancelled) setDetail(null);
      });
    return () => {
      cancelled = true;
    };
  }, [selected, highlight]);

  const nodes = data?.topology.nodes || [];
  const edges = data?.topology.edges || [];
  const active = selected || highlight || null;

  const lines = useMemo(
    () =>
      edges
        .map((e) => {
          const a = LAYOUT[e.from];
          const b = LAYOUT[e.to];
          if (!a || !b) return null;
          return {
            key: `${e.from}-${e.to}`,
            x1: a.x + a.w / 2,
            y1: a.y + a.h / 2,
            x2: b.x + b.w / 2,
            y2: b.y + b.h / 2,
          };
        })
        .filter(Boolean) as Array<{ key: string; x1: number; y1: number; x2: number; y2: number }>,
    [edges],
  );

  return (
    <div className={compact ? "space-y-3" : "grid gap-6 lg:grid-cols-[1fr_18rem]"}>
      <div className="space-y-3">
      <svg viewBox="0 0 720 400" className="w-full" role="img" aria-label="Live architecture">
        {lines.map((e) => (
          <line
            key={e.key}
            x1={e.x1}
            y1={e.y1}
            x2={e.x2}
            y2={e.y2}
            stroke="currentColor"
            className="text-muted-foreground"
            strokeOpacity="0.4"
            strokeWidth="1.5"
            markerEnd="url(#arrow)"
          />
        ))}
        <defs>
          <marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
            <path d="M 0 0 L 10 5 L 0 10 z" fill="currentColor" className="text-muted-foreground" />
          </marker>
        </defs>
        {nodes.map((n) => {
          const box = LAYOUT[n.id] || { x: 8, y: 8, w: 140, h: 52 };
          const tone = nodeTone(n.id, data?.health, edges);
          const color = toneColor(tone);
          const on = active === n.id;
          return (
            <g key={n.id}>
              <rect
                x={box.x}
                y={box.y}
                width={box.w}
                height={box.h}
                rx="6"
                fill="var(--card)"
                stroke={color}
                strokeWidth={on ? 3 : 2}
                className="cursor-pointer"
                onClick={() => setSelected(n.id)}
              />
              <text x={box.x + 12} y={box.y + 24} fill="currentColor" fontSize="14" fontFamily="var(--font-heading), ui-monospace">
                {labelService(n.id)}
              </text>
              <text x={box.x + 12} y={box.y + 42} fill={color} fontSize="11">
                {tone === "red" ? "Failing" : tone === "amber" ? "Affected" : "Healthy"}
              </text>
            </g>
          );
        })}
      </svg>
      <div className="flex flex-wrap gap-2">
        {nodes.map((n) => (
          <button
            key={`pick-${n.id}`}
            type="button"
            className="border border-border px-2 py-1 text-xs"
            onClick={() => setSelected(n.id)}
          >
            {labelService(n.id)}
          </button>
        ))}
      </div>
      </div>
      <aside className="border border-border bg-card p-4 text-sm">
        {detail ? (
          <>
            <p className="font-heading text-lg">{labelService(detail.id)}</p>
            <p className="mt-1 text-xs uppercase tracking-wide" style={{ color: toneColor(nodeTone(detail.id, data?.health, edges)) }}>
              {labelStatus(detail.health?.state || (detail.health?.ok === false ? "critical" : "healthy"))}
            </p>
            <p className="mt-3 text-muted-foreground">{detail.purpose}</p>
            {detail.health?.error ? (
              <p className="mt-3 font-mono text-xs text-destructive">{detail.health.error}</p>
            ) : null}
            {(detail.health?.active_faults || []).length > 0 ? (
              <p className="mt-3 font-mono text-xs">
                Faults: {(detail.health.active_faults || []).map((f) => f.fault_type).join(", ")}
              </p>
            ) : null}
            <pre className="mt-4 max-h-56 overflow-auto font-mono text-[11px] leading-relaxed text-muted-foreground">
              {detail.logs || "No logs for this node."}
            </pre>
          </>
        ) : (
          <p className="text-muted-foreground">Click a box for purpose, errors, and recent logs.</p>
        )}
      </aside>
    </div>
  );
}
