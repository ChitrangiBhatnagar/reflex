"use client";

import { useCallback, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { ArchitectureMap } from "@/components/ArchitectureMap";
import { InvestigationTimeline } from "@/components/InvestigationTimeline";
import { ProposedFix } from "@/components/ProposedFix";
import { Button } from "@/components/ui/button";
import { apiGet, apiPost } from "@/lib/api";
import { highlightFromEvents } from "@/lib/agentStory";
import type { AgentEvent } from "@/lib/types";

type PendingAction = {
  id: string;
  action_type: string;
  target_service: string;
  params?: {
    diff?: string;
    patch_ok?: boolean;
    summary?: string;
    error?: string;
    pr_title?: string;
    pr_body?: string;
    test?: { ok?: boolean; stdout?: string; stderr?: string };
  };
};

export default function DemoPage() {
  const router = useRouter();
  const [events, setEvents] = useState<AgentEvent[]>([]);
  const [pending, setPending] = useState<{ incident_id: string; actions: PendingAction[] } | null>(
    null,
  );
  const [message, setMessage] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      const data = await apiGet<{ events: AgentEvent[] }>("/api/events/recent?limit=40");
      setEvents(data.events || []);
    } catch {
      // keep last
    }
    try {
      const data = await apiGet<{
        pending: Array<{ incident_id: string; actions: PendingAction[] }>;
      }>("/api/approvals/pending");
      setPending(data.pending?.[0] || null);
    } catch {
      // keep last
    }
  }, []);

  useEffect(() => {
    void load();
    const id = setInterval(() => void load(), 3000);
    return () => clearInterval(id);
  }, [load]);

  const focus = highlightFromEvents(events);

  async function breakShop() {
    setBusy("break");
    setMessage(null);
    try {
      await apiPost("/api/chaos/inject", { scenario_id: "bad_deploy" });
      setMessage("Catalog deploy fault injected. Watch the shop grid and the map.");
    } catch (err) {
      setMessage(err instanceof Error ? err.message : "Break failed");
    } finally {
      setBusy(null);
    }
  }

  async function approveFix() {
    setBusy("approve");
    setMessage(null);
    try {
      const data = await apiGet<{
        pending: Array<{ incident_id: string; actions: PendingAction[] }>;
      }>("/api/approvals/pending");
      const item = data.pending?.[0];
      const action = item?.actions?.[0];
      if (!action) {
        setMessage("Nothing waiting for approval yet.");
        return;
      }
      if (action.action_type === "apply_code_patch") {
        setPending(item);
        router.push("/approvals");
        setMessage("Open Approvals to read the proposed PR, then approve.");
        return;
      }
      await apiPost(`/api/approvals/${action.id}/decide`, { decision: "approved" });
      setMessage("Approved. Medic is applying the plan.");
    } catch (err) {
      setMessage(err instanceof Error ? err.message : "Approve failed");
    } finally {
      setBusy(null);
    }
  }

  async function resetDemo() {
    setBusy("reset");
    setMessage(null);
    try {
      await apiPost("/api/chaos/clear", {});
      setMessage("Chaos cleared on mesh services. Reload the shop if it still looks empty.");
    } catch (err) {
      setMessage(err instanceof Error ? err.message : "Reset failed");
    } finally {
      setBusy(null);
    }
  }

  return (
    <div className="mx-auto max-w-6xl space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="font-heading text-xs tracking-[0.25em] text-primary uppercase">Stage</p>
          <h1 className="font-heading text-4xl tracking-tight">Demo</h1>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button disabled={busy !== null} onClick={() => void breakShop()}>
            {busy === "break" ? "Breaking…" : "Break"}
          </Button>
          <Button variant="secondary" disabled={busy !== null} onClick={() => void approveFix()}>
            {busy === "approve" ? "Approving…" : "Approve"}
          </Button>
          <Button variant="outline" disabled={busy !== null} onClick={() => void resetDemo()}>
            {busy === "reset" ? "Resetting…" : "Reset"}
          </Button>
        </div>
      </div>
      {message ? <p className="text-sm text-muted-foreground">{message}</p> : null}
      {pending?.actions?.some((a) => a.action_type === "apply_code_patch") ? (
        <div className="space-y-2">
          {pending.actions.map((a) => (
            <ProposedFix
              key={a.id}
              incidentId={pending.incident_id}
              service={a.target_service}
              actionType={a.action_type}
              params={a.params}
            />
          ))}
          <Button variant="secondary" onClick={() => router.push("/approvals")}>
            Review on Approvals
          </Button>
        </div>
      ) : null}
      <div className="grid gap-6 xl:grid-cols-[minmax(0,1.1fr)_minmax(0,0.9fr)]">
        <div className="space-y-4">
          <iframe title="Shop" src="/shop?embed=1" className="h-[420px] w-full border border-border bg-background" />
          <ArchitectureMap compact highlight={focus} />
        </div>
        <InvestigationTimeline events={events} />
      </div>
    </div>
  );
}
