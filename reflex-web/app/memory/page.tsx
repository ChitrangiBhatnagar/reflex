"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { MemoryMap } from "@/components/MemoryMap";
import { apiGet } from "@/lib/api";
import type { IncidentSummary } from "@/lib/types";

export default function MemoryPage() {
  const [incidents, setIncidents] = useState<IncidentSummary[]>([]);
  const [service, setService] = useState("");
  const [status, setStatus] = useState("");

  useEffect(() => {
    void (async () => {
      try {
        const data = await apiGet<{ incidents: IncidentSummary[] }>("/api/incidents");
        setIncidents(data.incidents || []);
      } catch {
        // ignore
      }
    })();
  }, []);

  const filtered = useMemo(() => {
    return incidents.filter((i) => {
      if (status && i.status !== status) return false;
      if (service && !(i.affected_services || []).includes(service)) return false;
      return true;
    });
  }, [incidents, service, status]);

  const services = useMemo(() => {
    const s = new Set<string>();
    incidents.forEach((i) => (i.affected_services || []).forEach((x) => s.add(x)));
    return [...s].sort();
  }, [incidents]);

  return (
    <div className="space-y-4">
      <div>
        <h1 className="font-display text-3xl text-mist">Memory</h1>
        <p className="text-sm text-mute">
          Institutional memory from Qdrant plus recoverable incident history.
        </p>
      </div>

      <MemoryMap />

      <section className="rounded-lg border border-white/5 bg-panel p-4">
        <h2 className="font-display text-lg text-mist">Recovery History</h2>
        <div className="mt-3 flex flex-wrap gap-3">
          <select
            className="rounded bg-ink px-2 py-1.5 text-sm text-mist"
            value={service}
            onChange={(e) => setService(e.target.value)}
          >
            <option value="">All services</option>
            {services.map((s) => (
              <option key={s} value={s}>
                {s}
              </option>
            ))}
          </select>
          <select
            className="rounded bg-ink px-2 py-1.5 text-sm text-mist"
            value={status}
            onChange={(e) => setStatus(e.target.value)}
          >
            <option value="">All statuses</option>
            {[
              "detected",
              "correlating",
              "diagnosing",
              "planning",
              "awaiting_approval",
              "executing",
              "verifying",
              "resolved",
              "escalated",
              "failed",
            ].map((s) => (
              <option key={s} value={s}>
                {s}
              </option>
            ))}
          </select>
        </div>
        <div className="mt-3 overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="text-mute">
              <tr>
                <th className="py-1">Incident</th>
                <th>Status</th>
                <th>Root cause</th>
                <th>Services</th>
                <th>Scenario</th>
              </tr>
            </thead>
            <tbody>
              {filtered.map((i) => (
                <tr key={i.id} className="border-t border-white/5">
                  <td className="py-1">
                    <Link className="font-mono text-xs text-healthy underline" href={`/incidents/${i.id}`}>
                      {i.id.slice(0, 8)}
                    </Link>
                  </td>
                  <td>{i.status}</td>
                  <td className="font-mono text-xs">{i.root_cause_signature || "—"}</td>
                  <td className="font-mono text-xs">{(i.affected_services || []).join(", ")}</td>
                  <td className="font-mono text-xs">{i.scenario_id || "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
          {!filtered.length && (
            <p className="mt-2 text-sm text-mute">
              No history yet — run a Game Day scenario from Chaos.
            </p>
          )}
        </div>
      </section>
    </div>
  );
}
