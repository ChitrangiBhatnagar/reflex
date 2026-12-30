"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { toast } from "sonner";
import { ShieldCheckIcon } from "@phosphor-icons/react";
import { PageHeader } from "@/components/PageHeader";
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
import { ProposedFix } from "@/components/ProposedFix";
import { StatusBadge } from "@/components/status";
import { apiGet, apiPost } from "@/lib/api";
import {
  firstSentence,
  incidentTitle,
  labelAction,
  labelService,
  labelServices,
} from "@/lib/labels";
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
    params?: {
      diff?: string;
      patch_ok?: boolean;
      summary?: string;
      error?: string;
      pr_title?: string;
      pr_body?: string;
      test?: { ok?: boolean; stdout?: string; stderr?: string };
    };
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
    <Badge variant="outline" className="tabular-nums text-anomaly">
      Auto-rejects in {mins}:{secs.toString().padStart(2, "0")}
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
      setMessage(e instanceof Error ? e.message : "Could not load approvals.");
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
      const text = decision === "approved" ? "Approved — fix is running." : "Rejected.";
      setMessage(text);
      toast.success(text);
      await load();
    } catch (e) {
      const text = e instanceof Error ? e.message : "Could not send decision.";
      setMessage(text);
      toast.error(text);
    } finally {
      setBusy(null);
    }
  };

  return (
    <div className="space-y-4">
      <PageHeader title="Approvals">
        Read the proposed pull request first. Approve runs Medic (opens a GitHub PR for code
        fixes). Nothing is merged automatically.
      </PageHeader>
      {message && (
        <Alert>
          <AlertDescription>{message}</AlertDescription>
        </Alert>
      )}
      {pending.length === 0 ? (
        <Empty className="border border-dashed">
          <EmptyHeader>
            <EmptyMedia variant="icon">
              <ShieldCheckIcon />
            </EmptyMedia>
            <EmptyTitle>Nothing waiting</EmptyTitle>
            <EmptyDescription>
              Try{" "}
              <Link href="/chaos" className="text-primary underline-offset-4 hover:underline">
                Bad catalog deploy
              </Link>{" "}
              to pause for a decision.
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
                        {incidentTitle(item)}
                      </Link>
                    </CardTitle>
                    {item.max_risk_tier === 2 ? (
                      <ApprovalTimeoutCountdown
                        deadline={item.approval_deadline}
                        initialRemaining={item.approval_seconds_remaining}
                      />
                    ) : (
                      <Badge variant="outline" className="text-critical">
                        Needs an explicit decision
                      </Badge>
                    )}
                  </div>
                  <CardDescription>
                    {firstSentence(item.root_cause_summary, 180) ||
                      labelServices(item.affected_services)}
                  </CardDescription>
                </CardHeader>
                <CardContent className="space-y-4">
                  {item.actions.map((a) => (
                    <div key={a.id} className="space-y-3">
                      <ProposedFix
                        incidentId={item.incident_id}
                        service={a.target_service}
                        actionType={a.action_type}
                        params={a.params}
                        incidentSummary={item.root_cause_summary}
                      />
                      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl bg-background/50 px-3 py-2 ring-1 ring-foreground/10">
                        <div>
                          <div className="text-sm font-medium">{labelAction(a.action_type)}</div>
                          <div className="text-xs text-muted-foreground">
                            {labelService(a.target_service)}
                            {a.params?.patch_ok === true
                              ? " · tests passed"
                              : a.params?.patch_ok === false
                                ? " · tests failed"
                                : a.predicted_effectiveness != null
                                  ? ` · ${Math.round(a.predicted_effectiveness * 100)}% likely`
                                  : ""}
                          </div>
                        </div>
                        <div className="flex items-center gap-2">
                          <StatusBadge>{a.status}</StatusBadge>
                          <Button
                            size="sm"
                            title={
                              a.action_type === "apply_code_patch" &&
                              (!a.params?.diff || a.params.patch_ok !== true)
                                ? "Blocked: no passing patch"
                                : undefined
                            }
                            disabled={
                              busy === a.id ||
                              (a.action_type === "apply_code_patch" &&
                                (!a.params?.diff || a.params.patch_ok !== true))
                            }
                            onClick={() => void decide(a.id, "approved")}
                          >
                            Approve PR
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
