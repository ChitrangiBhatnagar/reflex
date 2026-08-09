"use client";

import { AnimatePresence, motion } from "framer-motion";
import { useMemo } from "react";
import type { ActionRow } from "@/lib/types";

export function DecisionGraph({ actions }: { actions: ActionRow[] }) {
  const candidates = useMemo(() => actions.filter((a) => !a.is_chosen), [actions]);
  const chosen = useMemo(() => actions.filter((a) => a.is_chosen), [actions]);

  if (!actions.length) {
    return <p className="text-sm text-mute">No candidate actions recorded yet.</p>;
  }

  return (
    <div className="rounded border border-white/5 bg-ink/40 p-3">
      <p className="mb-3 text-xs text-mute">Strategist candidates → chosen plan</p>
      <div className="flex flex-wrap gap-3">
        <AnimatePresence initial={false}>
          {candidates.map((a) => (
            <motion.div
              key={a.id}
              layout
              initial={{ opacity: 0, scale: 0.9 }}
              animate={{ opacity: 0.55, scale: 1 }}
              exit={{ opacity: 0, scale: 0.8 }}
              className="min-w-[140px] rounded border border-white/10 bg-panel px-3 py-2"
            >
              <div className="font-mono text-xs text-mute">tier {a.risk_tier}</div>
              <div className="font-display text-sm text-mist">{a.action_type}</div>
              <div className="text-xs text-mute">{a.target_service}</div>
              <div className="mt-1 font-mono text-[11px] text-mute">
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
            className="min-w-[160px] rounded border border-healthy/50 bg-healthy/10 px-3 py-2"
          >
            <div className="font-mono text-xs text-healthy">chosen · tier {a.risk_tier}</div>
            <div className="font-display text-sm text-mist">{a.action_type}</div>
            <div className="text-xs text-mute">{a.target_service}</div>
            <div className="mt-1 font-mono text-[11px] text-healthy">
              score {(a.predicted_effectiveness ?? 0).toFixed(2)} · {a.status}
            </div>
          </motion.div>
        ))}
      </div>
    </div>
  );
}
