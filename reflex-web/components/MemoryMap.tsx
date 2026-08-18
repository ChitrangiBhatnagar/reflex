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
        <CardTitle>Memory Map</CardTitle>
        <CardDescription>2D projection of Qdrant incident_memory vectors</CardDescription>
      </CardHeader>
      <CardContent>
        <ChartContainer config={chartConfig} className="h-72 w-full">
          <ScatterChart>
            <XAxis type="number" dataKey="x" name="x" tick={{ fontSize: 10 }} />
            <YAxis type="number" dataKey="y" name="y" tick={{ fontSize: 10 }} />
            <ZAxis range={[60, 60]} />
            <ChartTooltip
              cursor={{ strokeDasharray: "3 3" }}
              content={
                <ChartTooltipContent
                  hideLabel
                  formatter={(_value, _name, item) => {
                    const p = item?.payload as Point | undefined;
                    return p?.payload?.root_cause_signature || p?.id || "";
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
        {selected && (
          <p className="mt-2 text-sm text-muted-foreground">
            Selected{" "}
            <Link
              className="text-primary underline-offset-4 hover:underline"
              href={`/incidents/${selected.payload?.incident_id || selected.id}`}
            >
              {selected.payload?.incident_id || selected.id}
            </Link>{" "}
            · {selected.payload?.outcome || "unknown outcome"}
          </p>
        )}
      </CardContent>
    </Card>
  );
}
