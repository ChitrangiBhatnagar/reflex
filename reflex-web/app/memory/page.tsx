"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { MemoryMap } from "@/components/MemoryMap";
import { PageHeader } from "@/components/PageHeader";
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
import { incidentTitle, labelScenario, labelService, labelServices, labelStatus } from "@/lib/labels";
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
      <PageHeader title="Memory">Past incidents Reflex can recall when something similar happens.</PageHeader>

      <MemoryMap />

      <Card>
        <CardHeader>
          <CardTitle>History</CardTitle>
        </CardHeader>
        <CardContent className="space-y-3">
          <div className="flex flex-wrap gap-3">
            <Select value={service} onValueChange={(value) => value && setService(value)}>
              <SelectTrigger aria-label="Filter by service">
                <SelectValue>
                  {service === "all" ? "All services" : labelService(service)}
                </SelectValue>
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="all">All services</SelectItem>
                {services.map((s) => (
                  <SelectItem key={s} value={s}>
                    {labelService(s)}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
            <Select value={status} onValueChange={(value) => value && setStatus(value)}>
              <SelectTrigger aria-label="Filter by status">
                <SelectValue>
                  {status === "all" ? "All statuses" : labelStatus(status)}
                </SelectValue>
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="all">All statuses</SelectItem>
                {STATUSES.map((s) => (
                  <SelectItem key={s} value={s}>
                    {labelStatus(s)}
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
                <TableHead>Services</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {filtered.map((i) => (
                <TableRow key={i.id}>
                  <TableCell>
                    <Link
                      className="text-sm text-primary underline-offset-4 hover:underline"
                      href={`/incidents/${i.id}`}
                    >
                      {incidentTitle(i)}
                    </Link>
                    {i.scenario_id ? (
                      <p className="text-xs text-muted-foreground">{labelScenario(i.scenario_id)}</p>
                    ) : null}
                  </TableCell>
                  <TableCell>
                    <StatusBadge>{i.status}</StatusBadge>
                  </TableCell>
                  <TableCell className="text-xs text-muted-foreground">
                    {labelServices(i.affected_services)}
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
          {!filtered.length && (
            <p className="text-sm text-muted-foreground">No history yet — run a scenario from Chaos.</p>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
