"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { PulseIcon } from "@phosphor-icons/react";
import { Badge } from "@/components/ui/badge";
import {
  Empty,
  EmptyDescription,
  EmptyHeader,
  EmptyMedia,
  EmptyTitle,
} from "@/components/ui/empty";
import { apiGet } from "@/lib/api";
import type { AgentEvent } from "@/lib/types";
import { useReflexEvents } from "@/lib/useReflexEvents";

const MAX_EVENTS = 60;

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
      const data = await apiGet<{ events: AgentEvent[] }>("/api/events/recent?limit=50");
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
    <div className="rounded-2xl bg-card p-4 ring-1 ring-foreground/10">
      <div className="mb-3 flex items-center justify-between gap-2">
        <div>
          <h2 className="font-heading text-lg">Event Timeline</h2>
          <p className="text-sm text-muted-foreground">
            Live agent steps across all incidents
          </p>
        </div>
        <Badge variant="outline" className="font-mono text-[10px]">
          ws
        </Badge>
      </div>

      {loading && events.length === 0 ? (
        <p className="text-sm text-muted-foreground">Loading events…</p>
      ) : events.length === 0 ? (
        <Empty className="border border-dashed py-8">
          <EmptyHeader>
            <EmptyMedia variant="icon">
              <PulseIcon />
            </EmptyMedia>
            <EmptyTitle>No agent events yet</EmptyTitle>
            <EmptyDescription>
              Inject a scenario on the{" "}
              <Link href="/chaos" className="text-primary underline-offset-4 hover:underline">
                Chaos Console
              </Link>{" "}
              to watch agents work.
            </EmptyDescription>
          </EmptyHeader>
        </Empty>
      ) : (
        <ul className="max-h-80 space-y-2 overflow-y-auto pr-1">
          {[...events].reverse().map((ev) => (
            <li
              key={ev.id}
              className="rounded-xl border border-border/60 bg-background/40 px-3 py-2"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <span className="font-heading text-sm text-healthy">{ev.agent_name}</span>
                  <Badge variant="outline" className="font-mono text-[10px]">
                    {ev.step_type}
                  </Badge>
                </div>
                <time className="font-mono text-[10px] text-muted-foreground">
                  {ev.created_at ? new Date(ev.created_at).toLocaleTimeString() : "—"}
                </time>
              </div>
              <p className="mt-1 font-mono text-xs leading-relaxed text-muted-foreground">
                {ev.reasoning || "(no reasoning)"}
              </p>
              {ev.incident_id ? (
                <Link
                  href={`/incidents/${ev.incident_id}`}
                  className="mt-1 inline-block font-mono text-[10px] text-primary underline-offset-2 hover:underline"
                >
                  incident {ev.incident_id.slice(0, 8)}
                </Link>
              ) : null}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
