"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { LightningIcon } from "@phosphor-icons/react";
import {
  Empty,
  EmptyContent,
  EmptyDescription,
  EmptyHeader,
  EmptyMedia,
  EmptyTitle,
} from "@/components/ui/empty";
import { StatusBadge } from "@/components/status";
import { apiGet } from "@/lib/api";
import type { IncidentSummary } from "@/lib/types";
import { useReflexEvents } from "@/lib/useReflexEvents";

export function IncidentFeed() {
  const [incidents, setIncidents] = useState<IncidentSummary[]>([]);

  const load = async () => {
    try {
      const data = await apiGet<{ incidents: IncidentSummary[] }>("/api/incidents");
      setIncidents(data.incidents || []);
    } catch {
      // keep
    }
  };

  useReflexEvents((ev) => {
    if (ev.type === "incident_status" || ev.type === "agent_event") void load();
  });

  useEffect(() => {
    void load();
    const id = setInterval(() => void load(), 5000);
    return () => clearInterval(id);
  }, []);

  const open = incidents.filter((i) => !["resolved", "failed", "escalated"].includes(i.status));

  return (
    <div className="rounded-2xl bg-card p-4 ring-1 ring-foreground/10">
      <h2 className="font-heading text-lg">Incidents</h2>
      <p className="mb-3 text-sm text-muted-foreground">
        {open.length} open / {incidents.length} total
      </p>
      {incidents.length === 0 ? (
        <Empty className="border border-dashed py-8">
          <EmptyHeader>
            <EmptyMedia variant="icon">
              <LightningIcon />
            </EmptyMedia>
            <EmptyTitle>No open incidents</EmptyTitle>
            <EmptyDescription>
              Try the{" "}
              <Link href="/chaos" className="text-primary underline-offset-4 hover:underline">
                Chaos Console
              </Link>
            </EmptyDescription>
          </EmptyHeader>
          <EmptyContent />
        </Empty>
      ) : (
        <ul className="space-y-2">
          {incidents.slice(0, 12).map((inc) => (
            <li key={inc.id}>
              <Link
                href={`/incidents/${inc.id}`}
                className="block rounded-xl border border-border/60 bg-background/40 px-3 py-2 hover:bg-muted/50"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-mono text-xs text-muted-foreground">
                    {inc.id.slice(0, 8)}
                  </span>
                  <StatusBadge>{inc.status}</StatusBadge>
                </div>
                <div className="mt-1 text-sm">
                  {inc.root_cause_signature || inc.scenario_id || "investigating…"}
                </div>
                <div className="mt-1 font-mono text-[11px] text-muted-foreground">
                  {(inc.affected_services || []).join(", ")}
                </div>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
