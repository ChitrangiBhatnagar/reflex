"use client";

import { useMemo, useState } from "react";
import type { AgentEvent } from "@/lib/types";

export function ReasoningViewer({ events }: { events: AgentEvent[] }) {
  const sorted = useMemo(
    () =>
      [...events].sort((a, b) =>
        String(a.created_at || "").localeCompare(String(b.created_at || "")),
      ),
    [events],
  );
  const [openId, setOpenId] = useState<string | null>(sorted[0]?.id ?? null);

  if (!sorted.length) {
    return <p className="text-sm text-mute">No agent events yet for this incident.</p>;
  }

  return (
    <div className="space-y-2">
      {sorted.map((ev) => {
        const open = openId === ev.id;
        return (
          <button
            key={ev.id}
            type="button"
            onClick={() => setOpenId(open ? null : ev.id)}
            className="w-full rounded border border-white/5 bg-ink/50 px-3 py-2 text-left"
          >
            <div className="flex items-center justify-between gap-2">
              <span className="font-display text-sm text-healthy">{ev.agent_name}</span>
              <span className="font-mono text-[11px] text-mute">{ev.step_type}</span>
            </div>
            <p className="mt-1 font-mono text-xs leading-relaxed text-mist">
              {ev.reasoning || "(no reasoning)"}
            </p>
            {open && (
              <pre className="mt-2 overflow-x-auto rounded bg-panel p-2 font-mono text-[11px] text-mute">
                {JSON.stringify(
                  { confidence: ev.confidence, evidence: ev.evidence, output: ev.output },
                  null,
                  2,
                )}
              </pre>
            )}
          </button>
        );
      })}
    </div>
  );
}
