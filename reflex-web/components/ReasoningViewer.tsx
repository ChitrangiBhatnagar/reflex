"use client";

import { useMemo } from "react";
import {
  Accordion,
  AccordionContent,
  AccordionItem,
  AccordionTrigger,
} from "@/components/ui/accordion";
import { firstSentence, formatClock, labelAgent, labelStep } from "@/lib/labels";
import type { AgentEvent } from "@/lib/types";

export function ReasoningViewer({ events }: { events: AgentEvent[] }) {
  const sorted = useMemo(
    () =>
      [...events].sort((a, b) =>
        String(a.created_at || "").localeCompare(String(b.created_at || "")),
      ),
    [events],
  );

  if (!sorted.length) {
    return <p className="text-sm text-muted-foreground">Agents have not reported on this yet.</p>;
  }

  return (
    <ol className="space-y-3">
      {sorted.map((ev) => {
        const hasDetail = ev.evidence != null || ev.output != null || ev.confidence != null;
        return (
          <li key={ev.id} className="border-l-2 border-healthy/40 pl-3">
            <div className="flex flex-wrap items-baseline justify-between gap-2">
              <p className="text-sm">
                <span className="font-medium text-healthy">{labelAgent(ev.agent_name)}</span>
                <span className="text-muted-foreground"> · {labelStep(ev.step_type)}</span>
              </p>
              <time className="text-[11px] tabular-nums text-muted-foreground">
                {formatClock(ev.created_at)}
              </time>
            </div>
            {ev.reasoning || hasDetail ? (
              <Accordion className="mt-1 border-0 bg-transparent">
                <AccordionItem value={ev.id} className="border-0">
                  <AccordionTrigger className="p-0 text-xs text-muted-foreground hover:no-underline">
                    Note
                  </AccordionTrigger>
                  <AccordionContent>
                    {ev.reasoning ? (
                      <p className="mb-2 text-sm text-pretty text-muted-foreground">
                        {firstSentence(ev.reasoning, 280)}
                      </p>
                    ) : null}
                    {hasDetail ? (
                      <pre className="overflow-x-auto rounded-xl bg-background p-2 font-mono text-[11px] text-muted-foreground">
                        {JSON.stringify(
                          { confidence: ev.confidence, evidence: ev.evidence, output: ev.output },
                          null,
                          2,
                        )}
                      </pre>
                    ) : null}
                  </AccordionContent>
                </AccordionItem>
              </Accordion>
            ) : null}
          </li>
        );
      })}
    </ol>
  );
}
