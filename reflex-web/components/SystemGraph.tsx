"use client";

import { motion } from "framer-motion";
import { useEffect, useMemo, useState } from "react";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { apiGet } from "@/lib/api";
import type { SystemGraphResponse } from "@/lib/types";
import { useReflexEvents } from "@/lib/useReflexEvents";

const LAYOUT: Record<string, { x: number; y: number }> = {
  gateway: { x: 220, y: 40 },
  "auth-svc": { x: 80, y: 150 },
  "catalog-svc": { x: 220, y: 150 },
  "orders-svc": { x: 360, y: 150 },
  "payments-svc": { x: 300, y: 280 },
  "inventory-svc": { x: 420, y: 280 },
  postgres: { x: 120, y: 320 },
  redis: { x: 520, y: 200 },
};

function stateColor(state?: string, ok?: boolean): string {
  if (state === "critical" || ok === false) return "var(--critical)";
  if (state === "degraded") return "var(--anomaly)";
  return "var(--healthy)";
}

export function SystemGraph({ compact = false }: { compact?: boolean }) {
  const [data, setData] = useState<SystemGraphResponse | null>(null);
  const [pulseIds, setPulseIds] = useState<string[]>([]);

  const load = async () => {
    try {
      const g = await apiGet<SystemGraphResponse>("/api/system/graph");
      setData(g);
      const degraded = Object.entries(g.health || {})
        .filter(([, h]) => h.state === "degraded" || h.state === "critical" || h.ok === false)
        .map(([id]) => id);
      setPulseIds(degraded);
    } catch {
      // keep last
    }
  };

  useReflexEvents((ev) => {
    if (
      ev.type === "chaos_injected" ||
      ev.type === "incident_status" ||
      ev.type === "agent_event"
    ) {
      void load();
    }
  });

  useEffect(() => {
    void load();
    const id = setInterval(() => void load(), 5000);
    return () => clearInterval(id);
  }, []);

  const nodes = data?.topology.nodes || [];
  const edges = data?.topology.edges || [];

  const edgePaths = useMemo(
    () =>
      edges
        .map((e) => {
          const a = LAYOUT[e.from];
          const b = LAYOUT[e.to];
          if (!a || !b) return null;
          return { key: `${e.from}-${e.to}`, x1: a.x, y1: a.y, x2: b.x, y2: b.y };
        })
        .filter(Boolean) as Array<{ key: string; x1: number; y1: number; x2: number; y2: number }>,
    [edges],
  );

  const svg = (
    <svg viewBox="0 0 600 360" className={compact ? "h-56 w-full" : "h-[360px] w-full"}>
      {edgePaths.map((e) => (
        <line
          key={e.key}
          x1={e.x1}
          y1={e.y1}
          x2={e.x2}
          y2={e.y2}
          stroke="currentColor"
          className="text-muted-foreground"
          strokeOpacity="0.35"
          strokeWidth="1.5"
        />
      ))}
      {nodes.map((n) => {
        const pos = LAYOUT[n.id] || { x: 40, y: 40 };
        const health = data?.health?.[n.id];
        const color = stateColor(health?.state, health?.ok);
        const pulsing = pulseIds.includes(n.id);
        return (
          <g key={n.id} transform={`translate(${pos.x}, ${pos.y})`}>
            {pulsing && (
              <motion.circle
                r={22}
                fill="none"
                stroke={color}
                strokeWidth="2"
                initial={{ scale: 0.8, opacity: 0.8 }}
                animate={{ scale: 1.6, opacity: 0 }}
                transition={{ repeat: Infinity, duration: 1.4, ease: "easeOut" }}
              />
            )}
            <circle r={14} fill="var(--card)" stroke={color} strokeWidth="2.5" />
            <text
              y={32}
              textAnchor="middle"
              fill="currentColor"
              className="fill-foreground"
              fontSize="10"
              fontFamily="var(--font-heading), ui-monospace, monospace"
            >
              {n.id}
            </text>
          </g>
        );
      })}
    </svg>
  );

  if (compact) {
    return (
      <Card size="sm">
        <CardContent>{svg}</CardContent>
      </Card>
    );
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>Live System Graph</CardTitle>
        <CardDescription>Mesh health from /api/system/graph</CardDescription>
      </CardHeader>
      <CardContent>{svg}</CardContent>
    </Card>
  );
}
