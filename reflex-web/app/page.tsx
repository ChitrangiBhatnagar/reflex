"use client";

import { useEffect, useMemo, useState } from "react";
import { apiGet } from "@/lib/api";
import type { IncidentSummary } from "@/lib/types";
import { useReflexEvents } from "@/lib/useReflexEvents";
import { IncidentFeed } from "@/components/IncidentFeed";
import { SystemGraph } from "@/components/SystemGraph";
import { VitalsLine } from "@/components/VitalsLine";

export default function HomePage() {
  const [incidents, setIncidents] = useState<IncidentSummary[]>([]);

  const load = async () => {
    try {
      const data = await apiGet<{ incidents: IncidentSummary[] }>("/api/incidents");
      setIncidents(data.incidents || []);
    } catch {
      // ignore
    }
  };

  useReflexEvents((ev) => {
    if (ev.type === "incident_status") void load();
  });

  useEffect(() => {
    void load();
  }, []);

  const stats = useMemo(() => {
    const total = incidents.length;
    const open = incidents.filter(
      (i) => !["resolved", "failed", "escalated"].includes(i.status),
    ).length;
    const resolved = incidents.filter((i) => i.status === "resolved");
    const auto = resolved.filter((i) => i.status === "resolved").length;
    // Rough autonomous rate: resolved without awaiting_approval in signature path — use resolved/total
    const rate = total ? Math.round((resolved.length / total) * 100) : 0;
    return { open, total, rate, resolved: resolved.length, auto };
  }, [incidents]);

  return (
    <div className="space-y-4">
      <div>
        <h1 className="font-display text-3xl text-mist">Ops Console</h1>
        <p className="text-sm text-mute">
          Observe the sandboxed mesh, follow agent reasoning, approve risky actions.
        </p>
      </div>

      <div className="grid gap-3 sm:grid-cols-3">
        <Stat label="Open incidents" value={String(stats.open)} />
        <Stat label="Resolved" value={String(stats.resolved)} />
        <Stat label="Resolution rate" value={`${stats.rate}%`} />
      </div>

      <VitalsLine />

      <div className="grid gap-4 lg:grid-cols-[1.6fr_1fr]">
        <SystemGraph />
        <IncidentFeed />
      </div>
    </div>
  );
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-lg border border-white/5 bg-panel px-4 py-3">
      <div className="text-xs uppercase tracking-wide text-mute">{label}</div>
      <div className="font-display text-2xl text-healthy">{value}</div>
    </div>
  );
}
