"use client";

import { useMemo } from "react";
import {
  Accordion,
  AccordionContent,
  AccordionItem,
  AccordionTrigger,
} from "@/components/ui/accordion";
import { Badge } from "@/components/ui/badge";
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
    return <p className="text-sm text-muted-foreground">No agent events yet for this incident.</p>;
  }

  return (
    <Accordion defaultValue={[sorted[0]?.id]} className="bg-card">
      {sorted.map((ev) => (
        <AccordionItem key={ev.id} value={ev.id}>
          <AccordionTrigger className="hover:no-underline">
            <div className="flex min-w-0 flex-1 flex-col items-start gap-1 pr-4">
              <div className="flex w-full items-center justify-between gap-2">
                <span className="font-heading text-sm text-healthy">{ev.agent_name}</span>
                <Badge variant="outline" className="font-mono text-[10px]">
                  {ev.step_type}
                </Badge>
              </div>
              <p className="font-mono text-xs leading-relaxed text-muted-foreground">
                {ev.reasoning || "(no reasoning)"}
              </p>
            </div>
          </AccordionTrigger>
          <AccordionContent>
            <pre className="overflow-x-auto rounded-xl bg-background p-2 font-mono text-[11px] text-muted-foreground">
              {JSON.stringify(
                { confidence: ev.confidence, evidence: ev.evidence, output: ev.output },
                null,
                2,
              )}
            </pre>
          </AccordionContent>
        </AccordionItem>
      ))}
    </Accordion>
  );
}
