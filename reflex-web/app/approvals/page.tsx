"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { toast } from "sonner";
import { ShieldCheckIcon } from "@phosphor-icons/react";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import {
  Empty,
  EmptyContent,
  EmptyDescription,
  EmptyHeader,
  EmptyMedia,
  EmptyTitle,
} from "@/components/ui/empty";
import { StatusBadge } from "@/components/status";
import { apiGet, apiPost } from "@/lib/api";
import { useReflexEvents } from "@/lib/useReflexEvents";

type PendingItem = {
  incident_id: string;
  severity: string;
  affected_services: string[];
  root_cause_signature?: string;
  root_cause_summary?: string;
  max_risk_tier?: number;
  approval_deadline?: string | null;
  approval_seconds_remaining?: number | null;
  tier2_approval_timeout_seconds?: number | null;
  actions: Array<{
    id: string;
    action_type: string;
    target_service: string;
    risk_tier: number;
    predicted_effectiveness?: number;
    status: string;
  }>;
};

function ApprovalTimeoutCountdown({
  deadline,
  initialRemaining,
}: {
  deadline?: string | null;
  initialRemaining?: number | null;
}) {
  const [remaining, setRemaining] = useState<number | null>(initialRemaining ?? null);

  useEffect(() => {
    if (!deadline) {
      setRemaining(null);
      return;
    }
    const tick = () => {
      const ends = new Date(deadline).getTime();
      const secs = Math.max(0, Math.floor((ends - Date.now()) / 1000));
      setRemaining(secs);
    };
    tick();
    const id = setInterval(tick, 1000);
    return () => clearInterval(id);
  }, [deadline]);

  if (remaining == null) return null;
  const mins = Math.floor(remaining / 60);
  const secs = remaining % 60;
  return (
    <Badge variant="outline" className="font-mono text-[10px] text-anomaly">
      Rejects if no decision in {mins}:{secs.toString().padStart(2, "0")}
    </Badge>
  );
}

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
    if (ev.type === "incident_status" || ev.type === "approval_pending") void load();
  });

  useEffect(() => {
    void load();
  }, []);

  const decide = async (actionId: string, decision: "approved" | "rejected") => {
    setBusy(actionId);
    setMessage(null);
    try {
      await apiPost(`/api/approvals/${actionId}/decide`, { decision });
      const text = `Decision ${decision} sent — graph resumed.`;
      setMessage(text);
      toast.success(text);
      await load();
    } catch (e) {
      const text = e instanceof Error ? e.message : "decide failed";
      setMessage(text);
      toast.error(text);
    } finally {
      setBusy(null);
    }
  };

  return (
    <div className="space-y-4">
      <div>
        <h1 className="font-heading text-3xl tracking-tight">Approvals</h1>
        <p className="text-sm text-muted-foreground">
          Tier 2 and Tier 3 require an explicit Approve or Reject. Unresolved Tier 2 requests reject after the timeout.
        </p>
      </div>
      {message && (
        <Alert>
          <AlertDescription className="font-mono text-xs">{message}</AlertDescription>
        </Alert>
      )}
      {pending.length === 0 ? (
        <Empty className="border border-dashed">
          <EmptyHeader>
            <EmptyMedia variant="icon">
              <ShieldCheckIcon />
            </EmptyMedia>
            <EmptyTitle>No pending approvals</EmptyTitle>
            <EmptyDescription>
              Inject{" "}
              <Link href="/chaos" className="text-primary underline-offset-4 hover:underline">
                bad_deploy
              </Link>{" "}
              to see a Tier-2 pause.
            </EmptyDescription>
          </EmptyHeader>
          <EmptyContent />
        </Empty>
      ) : (
        <ul className="space-y-3">
          {pending.map((item) => (
            <li key={item.incident_id}>
              <Card className="ring-anomaly/30">
                <CardHeader>
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <CardTitle>
                      <Link
                        href={`/incidents/${item.incident_id}`}
                        className="underline-offset-2 hover:underline"
                      >
                        {item.root_cause_signature || item.incident_id.slice(0, 8)}
                      </Link>
                    </CardTitle>
                    {item.max_risk_tier === 2 ? (
                      <ApprovalTimeoutCountdown
                        deadline={item.approval_deadline}
                        initialRemaining={item.approval_seconds_remaining}
                      />
                    ) : (
                      <Badge variant="outline" className="font-mono text-[10px] text-critical">
                        Tier 3 — explicit approval required
                      </Badge>
                    )}
                  </div>
                  <CardDescription>{item.root_cause_summary}</CardDescription>
                  <p className="font-mono text-[11px] text-muted-foreground">
                    {(item.affected_services || []).join(", ")} · {item.severity}
                  </p>
                </CardHeader>
                <CardContent className="space-y-2">
                  {item.actions.map((a) => (
                    <div
                      key={a.id}
                      className="flex flex-wrap items-center justify-between gap-3 rounded-xl bg-background/50 px-3 py-2 ring-1 ring-foreground/10"
                    >
                      <div>
                        <div className="font-heading text-sm">{a.action_type}</div>
                        <div className="font-mono text-[11px] text-muted-foreground">
                          {a.target_service} · tier {a.risk_tier} · score{" "}
                          {(a.predicted_effectiveness ?? 0).toFixed(2)}
                        </div>
                      </div>
                      <div className="flex items-center gap-2">
                        <StatusBadge>{a.status}</StatusBadge>
                        <Button
                          size="sm"
                          disabled={busy === a.id}
                          onClick={() => void decide(a.id, "approved")}
                        >
                          Approve
                        </Button>
                        <Button
                          size="sm"
                          variant="destructive"
                          disabled={busy === a.id}
                          onClick={() => void decide(a.id, "rejected")}
                        >
                          Reject
                        </Button>
                      </div>
                    </div>
                  ))}
                </CardContent>
              </Card>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
