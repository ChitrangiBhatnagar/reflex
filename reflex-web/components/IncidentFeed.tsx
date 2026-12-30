"use client";

import Link from "next/link";
import { LightningIcon } from "@phosphor-icons/react";
import {
  Empty,
  EmptyDescription,
  EmptyHeader,
  EmptyMedia,
  EmptyTitle,
} from "@/components/ui/empty";
import { StatusBadge } from "@/components/status";
import {
  formatClock,
  incidentTitle,
  labelServices,
} from "@/lib/labels";
import type { IncidentSummary } from "@/lib/types";

export function IncidentFeed({ incidents }: { incidents: IncidentSummary[] }) {
  const open = incidents.filter((i) => !["resolved", "failed", "escalated"].includes(i.status));

  return (
    <section className="rounded-2xl bg-card p-4 ring-1 ring-foreground/10">
      <div className="mb-3 flex items-baseline justify-between gap-2">
        <h2 className="font-heading text-lg">Incidents</h2>
        <p className="text-xs text-muted-foreground tabular-nums">
          {open.length} open
        </p>
      </div>
      {incidents.length === 0 ? (
        <Empty className="border border-dashed py-8">
          <EmptyHeader>
            <EmptyMedia variant="icon">
              <LightningIcon />
            </EmptyMedia>
            <EmptyTitle>Quiet for now</EmptyTitle>
            <EmptyDescription>
              Start a failure from{" "}
              <Link href="/chaos" className="text-primary underline-offset-4 hover:underline">
                Chaos
              </Link>
              .
            </EmptyDescription>
          </EmptyHeader>
        </Empty>
      ) : (
        <ul className="space-y-1.5">
          {incidents.slice(0, 8).map((inc) => (
            <li key={inc.id}>
              <Link
                href={`/incidents/${inc.id}`}
                className="block rounded-xl px-3 py-2.5 hover:bg-muted/50"
              >
                <div className="flex items-start justify-between gap-2">
                  <span className="text-sm font-medium leading-snug">{incidentTitle(inc)}</span>
                  <StatusBadge>{inc.status}</StatusBadge>
                </div>
                <p className="mt-0.5 text-xs text-muted-foreground">
                  {[labelServices(inc.affected_services), formatClock(inc.created_at)]
                    .filter(Boolean)
                    .join(" · ")}
                </p>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
