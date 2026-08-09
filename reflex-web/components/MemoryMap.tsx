"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { Scatter, ScatterChart, Tooltip, XAxis, YAxis, ZAxis, ResponsiveContainer } from "recharts";
import { apiGet } from "@/lib/api";
import { useReflexEvents } from "@/lib/useReflexEvents";

type Point = {
  id: string;
  x: number;
  y: number;
  payload?: {
    incident_id?: string;
    root_cause_signature?: string;
    outcome?: string;
  };
};

export function MemoryMap() {
  const [points, setPoints] = useState<Point[]>([]);
  const [selected, setSelected] = useState<Point | null>(null);

  const load = async () => {
    try {
      const data = await apiGet<{ points: Point[] }>("/api/memory/map");
      setPoints(data.points || []);
    } catch {
      // keep
    }
  };

  useReflexEvents((ev) => {
    if (ev.type === "agent_event" && ev.payload?.agent_name === "archivist") void load();
    if (ev.type === "incident_status") void load();
  });

  useEffect(() => {
    void load();
  }, []);

  return (
    <div className="rounded-lg border border-white/5 bg-panel p-4">
      <h2 className="font-display text-lg text-mist">Memory Map</h2>
      <p className="mb-3 text-sm text-mute">2D projection of Qdrant incident_memory vectors</p>
      <div className="h-72 w-full">
        <ResponsiveContainer width="100%" height="100%">
          <ScatterChart>
            <XAxis type="number" dataKey="x" name="x" tick={{ fill: "#7C8AA5", fontSize: 10 }} />
            <YAxis type="number" dataKey="y" name="y" tick={{ fill: "#7C8AA5", fontSize: 10 }} />
            <ZAxis range={[60, 60]} />
            <Tooltip
              cursor={{ strokeDasharray: "3 3" }}
              content={({ payload }) => {
                const p = payload?.[0]?.payload as Point | undefined;
                if (!p) return null;
                return (
                  <div className="rounded bg-ink px-2 py-1 font-mono text-[11px] text-mist">
                    {p.payload?.root_cause_signature || p.id}
                  </div>
                );
              }}
            />
            <Scatter
              data={points}
              fill="#4FD1C5"
              onClick={(d) => setSelected(d as unknown as Point)}
            />
          </ScatterChart>
        </ResponsiveContainer>
      </div>
      {selected && (
        <p className="mt-2 text-sm text-mute">
          Selected{" "}
          <Link
            className="text-healthy underline"
            href={`/incidents/${selected.payload?.incident_id || selected.id}`}
          >
            {selected.payload?.incident_id || selected.id}
          </Link>{" "}
          · {selected.payload?.outcome || "unknown outcome"}
        </p>
      )}
    </div>
  );
}
