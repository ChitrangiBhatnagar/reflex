"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { MemoryMap } from "@/components/MemoryMap";
import { StatusBadge } from "@/components/status";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { apiGet } from "@/lib/api";
import type { IncidentSummary } from "@/lib/types";

const STATUSES = [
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
];

export default function MemoryPage() {
  const [incidents, setIncidents] = useState<IncidentSummary[]>([]);
  const [service, setService] = useState("all");
  const [status, setStatus] = useState("all");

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
      if (status !== "all" && i.status !== status) return false;
      if (service !== "all" && !(i.affected_services || []).includes(service)) return false;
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
        <h1 className="font-heading text-3xl tracking-tight">Memory</h1>
        <p className="text-sm text-muted-foreground">
          Institutional memory from Qdrant plus recoverable incident history.
        </p>
      </div>

      <MemoryMap />

      <Card>
        <CardHeader>
          <CardTitle>Recovery History</CardTitle>
        </CardHeader>
        <CardContent className="space-y-3">
          <div className="flex flex-wrap gap-3">
            <Select value={service} onValueChange={(value) => value && setService(value)}>
              <SelectTrigger>
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="all">All services</SelectItem>
                {services.map((s) => (
                  <SelectItem key={s} value={s}>
                    {s}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
            <Select value={status} onValueChange={(value) => value && setStatus(value)}>
              <SelectTrigger>
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="all">All statuses</SelectItem>
                {STATUSES.map((s) => (
                  <SelectItem key={s} value={s}>
                    {s}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Incident</TableHead>
                <TableHead>Status</TableHead>
                <TableHead>Root cause</TableHead>
                <TableHead>Services</TableHead>
                <TableHead>Scenario</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {filtered.map((i) => (
                <TableRow key={i.id}>
                  <TableCell>
                    <Link
                      className="font-mono text-xs text-primary underline-offset-4 hover:underline"
                      href={`/incidents/${i.id}`}
                    >
                      {i.id.slice(0, 8)}
                    </Link>
                  </TableCell>
                  <TableCell>
                    <StatusBadge>{i.status}</StatusBadge>
                  </TableCell>
                  <TableCell className="font-mono text-xs">
                    {i.root_cause_signature || "—"}
                  </TableCell>
                  <TableCell className="font-mono text-xs">
                    {(i.affected_services || []).join(", ")}
                  </TableCell>
                  <TableCell className="font-mono text-xs">{i.scenario_id || "—"}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
          {!filtered.length && (
            <p className="text-sm text-muted-foreground">
              No history yet — run a Game Day scenario from Chaos.
            </p>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
