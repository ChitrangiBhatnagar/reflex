"use client";

import { useEffect, useMemo, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { apiGet } from "@/lib/api";

type EffRow = {
  root_cause_signature: string;
  action_type: string;
  success_count: number;
  failure_count: number;
  avg_time_to_resolve_ms?: number | null;
};

export default function LearningPage() {
  const [rows, setRows] = useState<EffRow[]>([]);

  useEffect(() => {
    void (async () => {
      try {
        const data = await apiGet<{ rows: EffRow[] }>("/api/learning/effectiveness");
        setRows(data.rows || []);
      } catch {
        // ignore
      }
    })();
  }, []);

  const chart = useMemo(
    () =>
      rows.map((r) => ({
        name: `${r.root_cause_signature.slice(0, 18)}…/${r.action_type}`,
        success: r.success_count,
        failure: r.failure_count,
        rate:
          r.success_count + r.failure_count === 0
            ? 0
            : Math.round((r.success_count / (r.success_count + r.failure_count)) * 100),
      })),
    [rows],
  );

  const overall = useMemo(() => {
    const s = rows.reduce((a, r) => a + r.success_count, 0);
    const f = rows.reduce((a, r) => a + r.failure_count, 0);
    return s + f === 0 ? 0 : Math.round((s / (s + f)) * 100);
  }, [rows]);

  return (
    <div className="space-y-4">
      <div>
        <h1 className="font-display text-3xl text-mist">Learning</h1>
        <p className="text-sm text-mute">
          What Reflex has learned — action_effectiveness scored from verified outcomes.
        </p>
      </div>

      <div className="rounded-lg border border-white/5 bg-panel px-4 py-3">
        <div className="text-xs uppercase tracking-wide text-mute">Autonomous success rate</div>
        <div className="font-display text-3xl text-healthy">{overall}%</div>
      </div>

      <section className="rounded-lg border border-white/5 bg-panel p-4">
        <h2 className="mb-3 font-display text-lg text-mist">Effectiveness leaderboard</h2>
        <div className="h-72 w-full">
          {chart.length ? (
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chart}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1f2a40" />
                <XAxis dataKey="name" hide />
                <YAxis tick={{ fill: "#7C8AA5", fontSize: 10 }} />
                <Tooltip
                  contentStyle={{ background: "#0B1220", border: "1px solid #1f2a40" }}
                  labelStyle={{ color: "#E8EDF6" }}
                />
                <Bar dataKey="success" fill="#4FD1C5" name="success" />
                <Bar dataKey="failure" fill="#E4574C" name="failure" />
              </BarChart>
            </ResponsiveContainer>
          ) : (
            <p className="text-sm text-mute">No learning rows yet — resolve an incident first.</p>
          )}
        </div>
      </section>

      <section className="rounded-lg border border-white/5 bg-panel p-4">
        <table className="w-full text-left text-sm">
          <thead className="text-mute">
            <tr>
              <th className="py-1">Signature</th>
              <th>Action</th>
              <th>Success</th>
              <th>Failure</th>
              <th>Avg resolve</th>
            </tr>
          </thead>
          <tbody className="font-mono text-xs">
            {rows.map((r) => (
              <tr
                key={`${r.root_cause_signature}-${r.action_type}`}
                className="border-t border-white/5"
              >
                <td className="py-1">{r.root_cause_signature}</td>
                <td>{r.action_type}</td>
                <td className="text-healthy">{r.success_count}</td>
                <td className="text-critical">{r.failure_count}</td>
                <td>
                  {r.avg_time_to_resolve_ms != null
                    ? `${Math.round(r.avg_time_to_resolve_ms / 1000)}s`
                    : "—"}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
    </div>
  );
}
