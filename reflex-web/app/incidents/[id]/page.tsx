"use client";

import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { DecisionGraph } from "@/components/DecisionGraph";
import { ReasoningViewer } from "@/components/ReasoningViewer";
import { StatusBadge } from "@/components/status";
import { Alert, AlertDescription } from "@/components/ui/alert";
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

  return (
    <div className="space-y-4">
      <div>
        <p className="font-mono text-xs text-muted-foreground">{incident.id}</p>
        <h1 className="font-heading text-3xl tracking-tight">
          {incident.root_cause_signature || "Incident"}
        </h1>
        <p className="text-sm text-muted-foreground">
          {incident.root_cause_summary || "No summary yet."}
        </p>
        <div className="mt-2 flex flex-wrap gap-2">
          <StatusBadge>{incident.status}</StatusBadge>
          <StatusBadge>{incident.severity}</StatusBadge>
          {(incident.affected_services || []).map((svc) => (
            <StatusBadge key={svc}>{svc}</StatusBadge>
          ))}
          {incident.time_to_resolve_ms != null && (
            <StatusBadge>MTTR {Math.round(incident.time_to_resolve_ms / 1000)}s</StatusBadge>
          )}
        </div>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Decision Graph</CardTitle>
        </CardHeader>
        <CardContent>
          <DecisionGraph actions={incident.actions || []} />
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Reasoning Viewer</CardTitle>
        </CardHeader>
        <CardContent>
          <ReasoningViewer events={incident.agent_events || []} />
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Evidence / Signals</CardTitle>
        </CardHeader>
        <CardContent>
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Service</TableHead>
                <TableHead>Metric</TableHead>
                <TableHead>Value</TableHead>
                <TableHead>z</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody className="font-mono text-xs">
              {(incident.signals || []).map((s) => (
                <TableRow key={s.id}>
                  <TableCell>{s.service}</TableCell>
                  <TableCell>{s.metric}</TableCell>
                  <TableCell>{s.value.toFixed?.(2) ?? s.value}</TableCell>
                  <TableCell>{s.z_score?.toFixed?.(2) ?? "—"}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
          {!incident.signals?.length && (
            <p className="mt-2 text-sm text-muted-foreground">
              No stored signals for this incident.
            </p>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
