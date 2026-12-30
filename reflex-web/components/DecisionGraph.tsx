"use client";

import { AnimatePresence, motion } from "framer-motion";
import { useMemo } from "react";
import { Badge } from "@/components/ui/badge";
import { labelAction, labelService, labelStatus } from "@/lib/labels";
import type { ActionRow } from "@/lib/types";

function scorePct(value?: number | null): string {
  if (value == null) return "";
  return `${Math.round(value * 100)}% likely`;
}

export function DecisionGraph({ actions }: { actions: ActionRow[] }) {
  const candidates = useMemo(() => actions.filter((a) => !a.is_chosen), [actions]);
  const chosen = useMemo(() => actions.filter((a) => a.is_chosen), [actions]);

  if (!actions.length) {
    return <p className="text-sm text-muted-foreground">No fix options yet.</p>;
  }

  return (
    <div>
      <p className="mb-3 text-xs text-muted-foreground">Options considered, then the chosen fix.</p>
      <div className="flex flex-wrap gap-3">
        <AnimatePresence initial={false}>
          {candidates.map((a) => (
            <motion.div
              key={a.id}
              layout
              initial={{ opacity: 0, scale: 0.9 }}
              animate={{ opacity: 0.7, scale: 1 }}
              exit={{ opacity: 0, scale: 0.8 }}
              className="min-w-[140px] rounded-xl bg-card px-3 py-2 ring-1 ring-foreground/10"
            >
              <Badge variant="outline">Risk {a.risk_tier}</Badge>
              <div className="mt-1 text-sm font-medium">{labelAction(a.action_type)}</div>
              <div className="text-xs text-muted-foreground">{labelService(a.target_service)}</div>
              <div className="mt-1 text-[11px] text-muted-foreground">{scorePct(a.predicted_effectiveness)}</div>
            </motion.div>
          ))}
        </AnimatePresence>
        {chosen.map((a) => (
          <motion.div
            key={a.id}
            layout
            initial={{ opacity: 0, scale: 0.85 }}
            animate={{ opacity: 1, scale: 1 }}
            className="min-w-[160px] rounded-xl bg-healthy/10 px-3 py-2 ring-1 ring-healthy/40"
          >
            <div className="text-xs text-healthy">Chosen · risk {a.risk_tier}</div>
            <div className="text-sm font-medium">{labelAction(a.action_type)}</div>
            <div className="text-xs text-muted-foreground">{labelService(a.target_service)}</div>
            <div className="mt-1 text-[11px] text-healthy">
              {[scorePct(a.predicted_effectiveness), labelStatus(a.status)].filter(Boolean).join(" · ")}
            </div>
          </motion.div>
        ))}
      </div>
    </div>
  );
}
