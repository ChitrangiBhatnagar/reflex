"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { PulseIcon } from "@phosphor-icons/react";
import {
  Empty,
  EmptyDescription,
  EmptyHeader,
  EmptyMedia,
  EmptyTitle,
} from "@/components/ui/empty";
import { apiGet } from "@/lib/api";
import { formatClock, labelAgent, labelStep } from "@/lib/labels";
import type { AgentEvent } from "@/lib/types";
import { useReflexEvents } from "@/lib/useReflexEvents";

const MAX_EVENTS = 40;

function evidenceLine(ev: AgentEvent): string {
  const evidence = (ev.evidence || {}) as Record<string, unknown>;
  const output = (ev.output || {}) as Record<string, unknown>;
  if (typeof evidence.pr_url === "string" && evidence.pr_url) return evidence.pr_url;
  if (typeof output.pr_url === "string" && output.pr_url) return String(output.pr_url);
  if (evidence.patch_ok === true) return "Patch tests passed";
  if (evidence.patch_ok === false) return "Patch tests failed";
  if (typeof evidence.http_status === "number") {
    return `HTTP ${evidence.http_status}`;
  }
  const httpErrors = evidence.http_errors;
  if (Array.isArray(httpErrors) && httpErrors[0] && typeof httpErrors[0] === "object") {
    const row = httpErrors[0] as { path?: string; status_code?: number };
    return `${row.path || "HTTP"} ${row.status_code ?? ""}`.trim();
  }
  if (typeof evidence.log_excerpt === "string" && evidence.log_excerpt.trim()) {
    return evidence.log_excerpt.replace(/\s+/g, " ").slice(0, 80);
  }
  if (typeof evidence.commits === "string" && evidence.commits.trim()) {
    return evidence.commits.split("\n")[0] || "";
  }
  return "";
}

function wsToAgentEvent(payload: Record<string, unknown>): AgentEvent | null {
  const id = payload.id;
  if (!id || typeof id !== "string") return null;
  return {
    id,
    incident_id: typeof payload.incident_id === "string" ? payload.incident_id : null,
    agent_name: String(payload.agent_name || "unknown"),
    step_type: String(payload.step_type || "event"),
    reasoning: typeof payload.reasoning === "string" ? payload.reasoning : null,
    confidence: typeof payload.confidence === "number" ? payload.confidence : null,
    evidence: payload.evidence,
    output: payload.output,
    created_at: typeof payload.created_at === "string" ? payload.created_at : null,
  };
}

export function EventTimeline() {
  const [events, setEvents] = useState<AgentEvent[]>([]);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    try {
      const data = await apiGet<{ events: AgentEvent[] }>("/api/events/recent?limit=40");
      setEvents(data.events || []);
    } catch {
      // keep last snapshot
    } finally {
      setLoading(false);
    }
  }, []);

  useReflexEvents((ev) => {
    if (ev.type !== "agent_event") return;
    const row = wsToAgentEvent(ev.payload);
    if (!row) return;
    setEvents((prev) => {
      if (prev.some((e) => e.id === row.id)) return prev;
      return [...prev, row].slice(-MAX_EVENTS);
    });
  });

  useEffect(() => {
    void load();
  }, [load]);

  return (
    <section className="rounded-2xl bg-card p-4 ring-1 ring-foreground/10">
      <h2 className="font-heading text-lg">Activity</h2>
      <p className="mb-3 text-sm text-muted-foreground">What the agents just did.</p>

      {loading && events.length === 0 ? (
        <p className="text-sm text-muted-foreground">Loading…</p>
      ) : events.length === 0 ? (
        <Empty className="border border-dashed py-8">
          <EmptyHeader>
            <EmptyMedia variant="icon">
              <PulseIcon />
            </EmptyMedia>
            <EmptyTitle>No activity yet</EmptyTitle>
            <EmptyDescription>
              Inject a scenario on{" "}
              <Link href="/chaos" className="text-primary underline-offset-4 hover:underline">
                Chaos
              </Link>
              .
            </EmptyDescription>
          </EmptyHeader>
        </Empty>
      ) : (
        <ol className="max-h-72 space-y-0 overflow-y-auto">
          {[...events].reverse().slice(0, 24).map((ev) => (
            <li
              key={ev.id}
              className="flex flex-col gap-0.5 border-t border-border/50 py-2 first:border-t-0 sm:flex-row sm:items-baseline sm:gap-3"
            >
              <span className="w-28 shrink-0 text-xs font-medium text-healthy">
                {labelAgent(ev.agent_name)}
              </span>
              <p className="min-w-0 flex-1 truncate text-sm">
                {labelStep(ev.step_type)}
                {evidenceLine(ev) ? ` — ${evidenceLine(ev)}` : ""}
              </p>
              <div className="flex shrink-0 items-center gap-2 text-xs text-muted-foreground">
                {ev.incident_id ? (
                  <Link
                    href={`/incidents/${ev.incident_id}`}
                    className="text-primary underline-offset-2 hover:underline"
                  >
                    Open
                  </Link>
                ) : null}
                <time className="tabular-nums">{formatClock(ev.created_at) || "—"}</time>
              </div>
            </li>
          ))}
        </ol>
      )}
    </section>
  );
}
