"use client";

import { motion } from "framer-motion";
import { useEffect, useMemo, useState } from "react";
import { Card, CardContent } from "@/components/ui/card";
import { apiGet } from "@/lib/api";
import { formatClock } from "@/lib/labels";
import { useReflexEvents } from "@/lib/useReflexEvents";

type Point = { t: number; v: number; mark?: string };

function healthToScore(state?: string, ok?: boolean): number {
  if (state === "critical" || ok === false) return 0.15;
  if (state === "degraded") return 0.45;
  return 0.82;
}

export function VitalsLine() {
  const [points, setPoints] = useState<Point[]>([]);
  const [medicAt, setMedicAt] = useState<number | null>(null);

  const refresh = async () => {
    try {
      const data = await apiGet<{
        health: Record<string, { state?: string; ok?: boolean }>;
      }>("/api/system/graph");
      const values = Object.values(data.health || {}).map((h) =>
        healthToScore(h.state, h.ok),
      );
      const avg = values.length ? values.reduce((a, b) => a + b, 0) / values.length : 0.8;
      setPoints((prev) => [...prev, { t: Date.now(), v: avg }].slice(-60));
    } catch {
      setPoints((prev) => [...prev, { t: Date.now(), v: prev.at(-1)?.v ?? 0.75 }].slice(-60));
    }
  };

  useReflexEvents((ev) => {
    if (ev.type === "agent_event" && ev.payload?.agent_name === "medic") {
      setMedicAt(Date.now());
      setPoints((prev) => {
        const last = prev.at(-1)?.v ?? 0.5;
        return [...prev, { t: Date.now(), v: Math.min(1, last + 0.25), mark: "medic" }].slice(-60);
      });
    }
    if (ev.type === "agent_event" && ev.payload?.agent_name === "sentinel") {
      setPoints((prev) => {
        const last = prev.at(-1)?.v ?? 0.8;
        return [...prev, { t: Date.now(), v: Math.max(0.1, last - 0.35) }].slice(-60);
      });
    }
    if (ev.type === "agent_event" && ev.payload?.agent_name === "auditor") {
      void refresh();
    }
    if (ev.type === "incident_status" || ev.type === "chaos_injected") {
      void refresh();
    }
  });

  useEffect(() => {
    void refresh();
    const id = setInterval(() => void refresh(), 4000);
    return () => clearInterval(id);
  }, []);

  const path = useMemo(() => {
    if (points.length < 2) return "";
    const w = 800;
    const h = 56;
    return points
      .map((p, i) => {
        const x = (i / (points.length - 1)) * w;
        const y = h - p.v * (h - 8) - 4;
        return `${i === 0 ? "M" : "L"}${x.toFixed(1)},${y.toFixed(1)}`;
      })
      .join(" ");
  }, [points]);

  const medicIndex = points.findIndex((p) => p.mark === "medic");
  const medicX =
    medicIndex >= 0 && points.length > 1 ? (medicIndex / (points.length - 1)) * 800 : null;
  const latest = points.at(-1)?.v ?? 0.8;
  const headline = latest >= 0.7 ? "Healthy" : latest >= 0.4 ? "Degraded" : "Critical";

  return (
    <Card size="sm">
      <CardContent>
        <div className="mb-2 flex items-center justify-between text-xs">
          <span className="font-heading text-foreground">Mesh health</span>
          <span className="text-muted-foreground">{headline}</span>
        </div>
        <svg viewBox="0 0 800 56" className="h-12 w-full overflow-visible" aria-hidden="true">
          <motion.path
            d={path || "M0,28 L800,28"}
            fill="none"
            stroke="var(--healthy)"
            strokeWidth="2"
            initial={false}
            animate={{ d: path || "M0,28 L800,28" }}
            transition={{ duration: 0.35 }}
          />
          {medicX !== null && (
            <g>
              <line
                x1={medicX}
                x2={medicX}
                y1={0}
                y2={56}
                stroke="var(--anomaly)"
                strokeDasharray="3 3"
              />
              <text x={medicX + 4} y={12} fill="var(--anomaly)" fontSize="10">
                Fix applied
              </text>
            </g>
          )}
        </svg>
        {medicAt && (
          <p className="mt-1 text-[11px] text-anomaly">
            Last fix {formatClock(new Date(medicAt).toISOString())}
          </p>
        )}
      </CardContent>
    </Card>
  );
}
