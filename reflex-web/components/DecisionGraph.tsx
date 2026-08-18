"use client";

import { AnimatePresence, motion } from "framer-motion";
import { useMemo } from "react";
import { Badge } from "@/components/ui/badge";
import type { ActionRow } from "@/lib/types";

export function DecisionGraph({ actions }: { actions: ActionRow[] }) {
  const candidates = useMemo(() => actions.filter((a) => !a.is_chosen), [actions]);
  const chosen = useMemo(() => actions.filter((a) => a.is_chosen), [actions]);

  if (!actions.length) {
    return <p className="text-sm text-muted-foreground">No candidate actions recorded yet.</p>;
  }

  return (
    <div className="rounded-xl bg-background/40 p-3 ring-1 ring-foreground/10">
      <p className="mb-3 text-xs text-muted-foreground">Strategist candidates → chosen plan</p>
      <div className="flex flex-wrap gap-3">
        <AnimatePresence initial={false}>
          {candidates.map((a) => (
            <motion.div
              key={a.id}
              layout
              initial={{ opacity: 0, scale: 0.9 }}
              animate={{ opacity: 0.55, scale: 1 }}
              exit={{ opacity: 0, scale: 0.8 }}
              className="min-w-[140px] rounded-xl bg-card px-3 py-2 ring-1 ring-foreground/10"
            >
              <Badge variant="outline" className="font-mono text-[10px]">
                tier {a.risk_tier}
              </Badge>
              <div className="mt-1 font-heading text-sm">{a.action_type}</div>
              <div className="text-xs text-muted-foreground">{a.target_service}</div>
              <div className="mt-1 font-mono text-[11px] text-muted-foreground">
                score {(a.predicted_effectiveness ?? 0).toFixed(2)}
              </div>
            </motion.div>
          ))}
        </AnimatePresence>
        {chosen.map((a) => (
          <motion.div
            key={a.id}
            layout
            initial={{ opacity: 0, scale: 0.85 }}
            animate={{ opacity: 1, scale: 1.05 }}
            className="min-w-[160px] rounded-xl bg-healthy/10 px-3 py-2 ring-1 ring-healthy/40"
          >
            <div className="font-mono text-xs text-healthy">chosen · tier {a.risk_tier}</div>
            <div className="font-heading text-sm">{a.action_type}</div>
            <div className="text-xs text-muted-foreground">{a.target_service}</div>
            <div className="mt-1 font-mono text-[11px] text-healthy">
              score {(a.predicted_effectiveness ?? 0).toFixed(2)} · {a.status}
            </div>
          </motion.div>
        ))}
      </div>
    </div>
  );
}
