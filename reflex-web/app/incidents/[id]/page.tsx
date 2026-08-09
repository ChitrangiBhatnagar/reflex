"use client";

import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { DecisionGraph } from "@/components/DecisionGraph";
import { ReasoningViewer } from "@/components/ReasoningViewer";
import { apiGet } from "@/lib/api";
import type { IncidentDetail } from "@/lib/types";
import { useReflexEvents } from "@/lib/useReflexEvents";

export default function IncidentPage() {
  const params = useParams<{ id: string }>();
  const id = params.id;
  const [incident, setIncident] = useState<IncidentDetail | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    try {
      const data = await apiGet<IncidentDetail>(`/api/incidents/${id}`);
      setIncident(data);
      setError(null);
    } catch (e) {
      setError(e instanceof Error ? e.message : "failed to load");
    }
  };

  useReflexEvents((ev) => {
    if (
      (ev.type === "agent_event" || ev.type === "incident_status") &&
      String(ev.payload?.incident_id || "") === id
    ) {
      void load();
    }
  });

  useEffect(() => {
    void load();
  }, [id]);

  if (error) return <p className="text-critical">{error}</p>;
  if (!incident) return <p className="text-mute">Loading incident…</p>;

  return (
    <div className="space-y-4">
      <div>
        <p className="font-mono text-xs text-mute">{incident.id}</p>
        <h1 className="font-display text-3xl text-mist">
          {incident.root_cause_signature || "Incident"}
        </h1>
        <p className="text-sm text-mute">{incident.root_cause_summary || "No summary yet."}</p>
        <div className="mt-2 flex flex-wrap gap-3 text-xs">
          <Badge>{incident.status}</Badge>
          <Badge>{incident.severity}</Badge>
          <Badge>{(incident.affected_services || []).join(", ")}</Badge>
          {incident.time_to_resolve_ms != null && (
            <Badge>MTTR {Math.round(incident.time_to_resolve_ms / 1000)}s</Badge>
          )}
        </div>
      </div>

      <section className="rounded-lg border border-white/5 bg-panel p-4">
        <h2 className="mb-3 font-display text-lg text-mist">Decision Graph</h2>
        <DecisionGraph actions={incident.actions || []} />
      </section>

      <section className="rounded-lg border border-white/5 bg-panel p-4">
        <h2 className="mb-3 font-display text-lg text-mist">Reasoning Viewer</h2>
        <ReasoningViewer events={incident.agent_events || []} />
      </section>

      <section className="rounded-lg border border-white/5 bg-panel p-4">
        <h2 className="mb-3 font-display text-lg text-mist">Evidence / Signals</h2>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="text-mute">
              <tr>
                <th className="py-1">Service</th>
                <th>Metric</th>
                <th>Value</th>
                <th>z</th>
              </tr>
            </thead>
            <tbody className="font-mono text-xs">
              {(incident.signals || []).map((s) => (
                <tr key={s.id} className="border-t border-white/5">
                  <td className="py-1">{s.service}</td>
                  <td>{s.metric}</td>
                  <td>{s.value.toFixed?.(2) ?? s.value}</td>
                  <td>{s.z_score?.toFixed?.(2) ?? "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
          {!incident.signals?.length && (
            <p className="text-sm text-mute">No stored signals for this incident.</p>
          )}
        </div>
      </section>
    </div>
  );
}

function Badge({ children }: { children: React.ReactNode }) {
  return (
    <span className="rounded bg-ink px-2 py-1 font-mono text-[11px] text-healthy">{children}</span>
  );
}
