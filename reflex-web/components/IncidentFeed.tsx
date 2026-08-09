"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { apiGet } from "@/lib/api";
import type { IncidentSummary } from "@/lib/types";
import { useReflexEvents } from "@/lib/useReflexEvents";

export function IncidentFeed() {
  const [incidents, setIncidents] = useState<IncidentSummary[]>([]);

  const load = async () => {
    try {
      const data = await apiGet<{ incidents: IncidentSummary[] }>("/api/incidents");
      setIncidents(data.incidents || []);
    } catch {
      // keep
    }
  };

  useReflexEvents((ev) => {
    if (ev.type === "incident_status" || ev.type === "agent_event") void load();
  });

  useEffect(() => {
    void load();
    const id = setInterval(() => void load(), 5000);
    return () => clearInterval(id);
  }, []);

  const open = incidents.filter((i) => !["resolved", "failed", "escalated"].includes(i.status));

  return (
    <div className="rounded-lg border border-white/5 bg-panel p-4">
      <h2 className="font-display text-lg text-mist">Incidents</h2>
      <p className="mb-3 text-sm text-mute">{open.length} open / {incidents.length} total</p>
      {incidents.length === 0 ? (
        <p className="text-sm text-mute">
          No open incidents — try the{" "}
          <Link href="/chaos" className="text-healthy underline">
            Chaos Console
          </Link>
        </p>
      ) : (
        <ul className="space-y-2">
          {incidents.slice(0, 12).map((inc) => (
            <li key={inc.id}>
              <Link
                href={`/incidents/${inc.id}`}
                className="block rounded border border-white/5 bg-ink/40 px-3 py-2 hover:border-healthy/40"
              >
                <div className="flex items-center justify-between gap-2 text-sm">
                  <span className="font-mono text-xs text-mute">{inc.id.slice(0, 8)}</span>
                  <span
                    className={`text-xs ${
                      inc.status === "awaiting_approval"
                        ? "text-anomaly"
                        : inc.status === "resolved"
                          ? "text-healthy"
                          : "text-mist"
                    }`}
                  >
                    {inc.status}
                  </span>
                </div>
                <div className="mt-1 text-sm text-mist">
                  {inc.root_cause_signature || inc.scenario_id || "investigating…"}
                </div>
                <div className="mt-1 font-mono text-[11px] text-mute">
                  {(inc.affected_services || []).join(", ")}
                </div>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
