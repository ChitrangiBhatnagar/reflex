"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { Scatter, ScatterChart, XAxis, YAxis, ZAxis } from "recharts";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import {
  ChartContainer,
  ChartTooltip,
  ChartTooltipContent,
  type ChartConfig,
} from "@/components/ui/chart";
import { apiGet } from "@/lib/api";
import { incidentTitle, labelStatus } from "@/lib/labels";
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

const chartConfig = {
  memory: {
    label: "Incident",
    color: "var(--healthy)",
  },
} satisfies ChartConfig;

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
    <Card>
      <CardHeader>
        <CardTitle>Similar past incidents</CardTitle>
        <CardDescription>Nearby points usually share a root cause.</CardDescription>
      </CardHeader>
      <CardContent>
        {points.length === 0 ? (
          <p className="text-sm text-muted-foreground">Nothing stored yet.</p>
        ) : (
          <ChartContainer config={chartConfig} className="h-64 w-full">
            <ScatterChart>
              <XAxis type="number" dataKey="x" hide />
              <YAxis type="number" dataKey="y" hide />
              <ZAxis range={[60, 60]} />
              <ChartTooltip
                cursor={{ strokeDasharray: "3 3" }}
                content={
                  <ChartTooltipContent
                    hideLabel
                    formatter={(_value, _name, item) => {
                      const p = item?.payload as Point | undefined;
                      return incidentTitle({
                        root_cause_signature: p?.payload?.root_cause_signature,
                      });
                    }}
                  />
                }
              />
              <Scatter
                data={points}
                fill="var(--color-memory)"
                onClick={(d) => setSelected(d as unknown as Point)}
              />
            </ScatterChart>
          </ChartContainer>
        )}
        {selected && (
          <p className="mt-2 text-sm text-muted-foreground">
            <Link
              className="text-primary underline-offset-4 hover:underline"
              href={`/incidents/${selected.payload?.incident_id || selected.id}`}
            >
              {incidentTitle({ root_cause_signature: selected.payload?.root_cause_signature })}
            </Link>
            {selected.payload?.outcome
              ? ` · ${labelStatus(selected.payload.outcome)}`
              : ""}
          </p>
        )}
      </CardContent>
    </Card>
  );
}
