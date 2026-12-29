"use client";

import { highlightFromEvents, storyConcluded, storyKind, storyLookedAt, storyNext } from "@/lib/agentStory";
import { formatClock, labelAgent, labelService } from "@/lib/labels";
import type { AgentEvent } from "@/lib/types";

export function InvestigationTimeline({
  events,
}: {
  events: AgentEvent[];
}) {
  const focus = highlightFromEvents(events);
  if (!events.length) {
    return <p className="text-sm text-muted-foreground">No investigation yet. Break the shop to start one.</p>;
  }
  return (
    <div className="space-y-3">
      {focus ? (
        <p className="text-sm">
          Looking at <span className="text-primary">{labelService(focus)}</span>
        </p>
      ) : null}
      <ol className="space-y-3">
        {events.map((ev) => {
          const kind = storyKind(ev);
          const svc = examinedServiceSafe(ev);
          const on = Boolean(focus && svc === focus);
          return (
            <li
              key={ev.id}
              className={`border-l-2 pl-3 ${on ? "border-primary" : "border-border"}`}
            >
              <div className="flex flex-wrap items-baseline gap-2">
                <span className="font-heading">{labelAgent(ev.agent_name)}</span>
                <span className="rounded-full border border-border px-2 py-0.5 text-[10px] uppercase tracking-wide">
                  {kind === "llm" ? "LLM" : "Rules"}
                </span>
                <span className="text-xs text-muted-foreground">{formatClock(ev.created_at)}</span>
              </div>
              <p className="mt-1 text-sm">
                <span className="text-muted-foreground">Looked at. </span>
                {storyLookedAt(ev)}
              </p>
              <p className="text-sm">
                <span className="text-muted-foreground">Concluded. </span>
                {storyConcluded(ev)}
              </p>
              <p className="text-sm">
                <span className="text-muted-foreground">Next. </span>
                {storyNext(ev)}
              </p>
            </li>
          );
        })}
      </ol>
    </div>
  );
}

function examinedServiceSafe(ev: AgentEvent): string | null {
  const evidence = (ev.evidence || {}) as Record<string, unknown>;
  const output = (ev.output || {}) as Record<string, unknown>;
  if (typeof output.service === "string") return output.service;
  if (typeof evidence.service === "string") return evidence.service;
  return null;
}
