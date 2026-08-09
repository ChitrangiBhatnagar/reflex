"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { apiGet, apiPost } from "@/lib/api";
import { useReflexEvents } from "@/lib/useReflexEvents";

type PendingItem = {
  incident_id: string;
  severity: string;
  affected_services: string[];
  root_cause_signature?: string;
  root_cause_summary?: string;
  actions: Array<{
    id: string;
    action_type: string;
    target_service: string;
    risk_tier: number;
    predicted_effectiveness?: number;
    status: string;
  }>;
};

export default function ApprovalsPage() {
  const [pending, setPending] = useState<PendingItem[]>([]);
  const [busy, setBusy] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  const load = async () => {
    try {
      const data = await apiGet<{ pending: PendingItem[] }>("/api/approvals/pending");
      setPending(data.pending || []);
    } catch (e) {
      setMessage(e instanceof Error ? e.message : "failed to load");
    }
  };

  useReflexEvents((ev) => {
    if (ev.type === "incident_status") void load();
  });

  useEffect(() => {
    void load();
    const id = setInterval(() => void load(), 4000);
    return () => clearInterval(id);
  }, []);

  const decide = async (actionId: string, decision: "approved" | "rejected") => {
    setBusy(actionId);
    setMessage(null);
    try {
      await apiPost(`/api/approvals/${actionId}/decide`, { decision });
      setMessage(`Decision ${decision} sent — graph resumed.`);
      await load();
    } catch (e) {
      setMessage(e instanceof Error ? e.message : "decide failed");
    } finally {
      setBusy(null);
    }
  };

  return (
    <div className="space-y-4">
      <div>
        <h1 className="font-display text-3xl text-mist">Approvals</h1>
        <p className="text-sm text-mute">
          Tier 2/3 actions pause via LangGraph interrupt until you Approve or Reject.
        </p>
      </div>
      {message && <p className="font-mono text-xs text-anomaly">{message}</p>}
      {pending.length === 0 ? (
        <p className="text-sm text-mute">
          No pending approvals — inject{" "}
          <Link href="/chaos" className="text-healthy underline">
            bad_deploy
          </Link>{" "}
          to see a Tier-2 pause.
        </p>
      ) : (
        <ul className="space-y-3">
          {pending.map((item) => (
            <li key={item.incident_id} className="rounded-lg border border-anomaly/30 bg-panel p-4">
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div>
                  <Link
                    href={`/incidents/${item.incident_id}`}
                    className="font-display text-lg text-mist underline-offset-2 hover:underline"
                  >
                    {item.root_cause_signature || item.incident_id.slice(0, 8)}
                  </Link>
                  <p className="mt-1 text-sm text-mute">{item.root_cause_summary}</p>
                  <p className="mt-1 font-mono text-[11px] text-mute">
                    {(item.affected_services || []).join(", ")} · {item.severity}
                  </p>
                </div>
              </div>
              <div className="mt-3 space-y-2">
                {item.actions.map((a) => (
                  <div
                    key={a.id}
                    className="flex flex-wrap items-center justify-between gap-3 rounded border border-white/5 bg-ink/50 px-3 py-2"
                  >
                    <div>
                      <div className="font-display text-sm text-mist">{a.action_type}</div>
                      <div className="font-mono text-[11px] text-mute">
                        {a.target_service} · tier {a.risk_tier} · score{" "}
                        {(a.predicted_effectiveness ?? 0).toFixed(2)}
                      </div>
                    </div>
                    <div className="flex gap-2">
                      <button
                        type="button"
                        disabled={busy === a.id}
                        onClick={() => void decide(a.id, "approved")}
                        className="rounded bg-healthy/20 px-3 py-1.5 text-sm text-healthy"
                      >
                        Approve
                      </button>
                      <button
                        type="button"
                        disabled={busy === a.id}
                        onClick={() => void decide(a.id, "rejected")}
                        className="rounded bg-critical/20 px-3 py-1.5 text-sm text-critical"
                      >
                        Reject
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
