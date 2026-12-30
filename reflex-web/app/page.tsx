"use client";

import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { EventTimeline } from "@/components/EventTimeline";
import { IncidentFeed } from "@/components/IncidentFeed";
import { PageHeader } from "@/components/PageHeader";
import { SystemGraph } from "@/components/SystemGraph";
import { VitalsLine } from "@/components/VitalsLine";
import { apiGet } from "@/lib/api";
import type { IncidentSummary } from "@/lib/types";
import { useReflexEvents } from "@/lib/useReflexEvents";

export default function HomePage() {
  const [incidents, setIncidents] = useState<IncidentSummary[]>([]);

  const load = async () => {
    try {
      const data = await apiGet<{ incidents: IncidentSummary[] }>("/api/incidents");
      setIncidents(data.incidents || []);
    } catch {
      // ignore
    }
  };

  useReflexEvents((ev) => {
    if (ev.type === "incident_status") void load();
  });

  useEffect(() => {
    void load();
  }, []);

  const stats = useMemo(() => {
    const total = incidents.length;
    const waiting = incidents.filter((i) => i.status === "awaiting_approval").length;
    const open = incidents.filter(
      (i) => !["resolved", "failed", "escalated"].includes(i.status),
    ).length;
    const resolved = incidents.filter((i) => i.status === "resolved").length;
    const rate = total ? Math.round((resolved / total) * 100) : 0;
    return { waiting, open, resolved, rate };
  }, [incidents]);

  return (
    <div className="space-y-5">
      <PageHeader title="Overview">
        Mesh health on the left. Incidents and agent steps on the right.
      </PageHeader>

      <dl className="grid grid-cols-2 gap-3 text-sm sm:grid-cols-4">
        <Stat
          label="Needs you"
          value={String(stats.waiting)}
          href="/approvals"
          alert={stats.waiting > 0}
        />
        <Stat label="In progress" value={String(stats.open)} />
        <Stat label="Recovered" value={String(stats.resolved)} />
        <Stat label="Success" value={`${stats.rate}%`} />
      </dl>

      <div className="grid gap-4 md:grid-cols-[minmax(0,1.35fr)_minmax(16rem,0.95fr)]">
        <div className="space-y-3">
          <VitalsLine />
          <SystemGraph />
        </div>
        <IncidentFeed incidents={incidents} />
      </div>

      <EventTimeline />
    </div>
  );
}

function Stat({
  label,
  value,
  href,
  alert,
}: {
  label: string;
  value: string;
  href?: string;
  alert?: boolean;
}) {
  const body = (
    <>
      <dt className="text-xs text-muted-foreground">{label}</dt>
      <dd
        className={`mt-1 font-heading text-2xl tabular-nums ${alert ? "text-anomaly" : "text-foreground"}`}
      >
        {value}
      </dd>
    </>
  );
  if (href) {
    return (
      <Link
        href={href}
        className="rounded-xl bg-card px-3 py-2.5 ring-1 ring-foreground/10 hover:bg-muted/40"
      >
        {body}
      </Link>
    );
  }
  return <div className="rounded-xl bg-card px-3 py-2.5 ring-1 ring-foreground/10">{body}</div>;
}
