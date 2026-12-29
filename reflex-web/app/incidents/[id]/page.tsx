"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { DecisionGraph } from "@/components/DecisionGraph";
import { PageHeader } from "@/components/PageHeader";
import { InvestigationTimeline } from "@/components/InvestigationTimeline";
import { ReasoningViewer } from "@/components/ReasoningViewer";
import { StatusBadge } from "@/components/status";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { apiGet } from "@/lib/api";
import { formatSeconds, incidentTitle, labelService, labelServices } from "@/lib/labels";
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
      setError(e instanceof Error ? e.message : "Could not load this incident.");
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

  if (error) {
    return (
      <Alert variant="destructive">
        <AlertDescription>{error}</AlertDescription>
      </Alert>
    );
  }
  if (!incident) {
    return (
      <div className="space-y-3">
        <Skeleton className="h-8 w-64" />
        <Skeleton className="h-4 w-96" />
        <Skeleton className="h-48 w-full" />
      </div>
    );
  }

  const mttr = formatSeconds(incident.time_to_resolve_ms);

  return (
    <div className="space-y-5">
      <div>
        <Link href="/" className="text-xs text-primary underline-offset-4 hover:underline">
          ← Overview
        </Link>
        <PageHeader title={incidentTitle(incident)}>
          {labelServices(incident.affected_services)
            ? `${labelServices(incident.affected_services)}${mttr ? ` · recovered in ${mttr}` : ""}`
            : "Agents are still gathering evidence."}
        </PageHeader>
        <div className="mt-3 flex flex-wrap items-center gap-2">
          <StatusBadge>{incident.status}</StatusBadge>
          {incident.severity ? (
            <Badge variant="outline">{incident.severity}</Badge>
          ) : null}
          {(incident.affected_services || []).map((svc) => (
            <Badge key={svc} variant="outline">
              {labelService(svc)}
            </Badge>
          ))}
          {mttr ? <Badge variant="outline">Resolved in {mttr}</Badge> : null}
        </div>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>What happened</CardTitle>
        </CardHeader>
        <CardContent className="space-y-6">
          <InvestigationTimeline events={incident.agent_events || []} />
          <details>
            <summary className="cursor-pointer text-sm text-muted-foreground">Raw reasoning</summary>
            <div className="mt-3">
              <ReasoningViewer events={incident.agent_events || []} />
            </div>
          </details>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Chosen fix</CardTitle>
        </CardHeader>
        <CardContent>
          <DecisionGraph actions={incident.actions || []} />
        </CardContent>
      </Card>

      {(incident.signals || []).length > 0 ? (
        <details className="rounded-2xl bg-card p-4 ring-1 ring-foreground/10">
          <summary className="cursor-pointer font-heading text-base">Signals</summary>
          <Table className="mt-3">
            <TableHeader>
              <TableRow>
                <TableHead>Service</TableHead>
                <TableHead>Metric</TableHead>
                <TableHead>Value</TableHead>
                <TableHead>z</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody className="text-xs">
              {incident.signals.map((s) => (
                <TableRow key={s.id}>
                  <TableCell>{labelService(s.service)}</TableCell>
                  <TableCell>{s.metric}</TableCell>
                  <TableCell className="tabular-nums">{s.value.toFixed?.(2) ?? s.value}</TableCell>
                  <TableCell className="tabular-nums">{s.z_score?.toFixed?.(2) ?? "—"}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </details>
      ) : null}

      <p className="text-[11px] text-muted-foreground">
        {labelServices(incident.affected_services)}
      </p>
    </div>
  );
}
