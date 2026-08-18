"use client";

import { useEffect, useMemo, useState } from "react";
import { Bar, BarChart, CartesianGrid, XAxis, YAxis } from "recharts";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import {
  ChartContainer,
  ChartLegend,
  ChartLegendContent,
  ChartTooltip,
  ChartTooltipContent,
  type ChartConfig,
} from "@/components/ui/chart";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { apiGet } from "@/lib/api";

type EffRow = {
  root_cause_signature: string;
  action_type: string;
  success_count: number;
  failure_count: number;
  avg_time_to_resolve_ms?: number | null;
};

const chartConfig = {
  success: { label: "Success", color: "var(--healthy)" },
  failure: { label: "Failure", color: "var(--critical)" },
} satisfies ChartConfig;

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
        <h1 className="font-heading text-3xl tracking-tight">Learning</h1>
        <p className="text-sm text-muted-foreground">
          What Reflex has learned — action_effectiveness scored from verified outcomes.
        </p>
      </div>

      <Card size="sm">
        <CardHeader>
          <CardDescription className="uppercase tracking-wide">
            Autonomous success rate
          </CardDescription>
          <CardTitle className="font-heading text-3xl text-healthy">{overall}%</CardTitle>
        </CardHeader>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Effectiveness leaderboard</CardTitle>
        </CardHeader>
        <CardContent>
          {chart.length ? (
            <ChartContainer config={chartConfig} className="h-72 w-full">
              <BarChart data={chart}>
                <CartesianGrid vertical={false} />
                <XAxis dataKey="name" hide />
                <YAxis />
                <ChartTooltip content={<ChartTooltipContent />} />
                <ChartLegend content={<ChartLegendContent />} />
                <Bar dataKey="success" fill="var(--color-success)" radius={4} />
                <Bar dataKey="failure" fill="var(--color-failure)" radius={4} />
              </BarChart>
            </ChartContainer>
          ) : (
            <p className="text-sm text-muted-foreground">
              No learning rows yet — resolve an incident first.
            </p>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardContent>
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Signature</TableHead>
                <TableHead>Action</TableHead>
                <TableHead>Success</TableHead>
                <TableHead>Failure</TableHead>
                <TableHead>Avg resolve</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody className="font-mono text-xs">
              {rows.map((r) => (
                <TableRow key={`${r.root_cause_signature}-${r.action_type}`}>
                  <TableCell>{r.root_cause_signature}</TableCell>
                  <TableCell>{r.action_type}</TableCell>
                  <TableCell className="text-healthy">{r.success_count}</TableCell>
                  <TableCell className="text-critical">{r.failure_count}</TableCell>
                  <TableCell>
                    {r.avg_time_to_resolve_ms != null
                      ? `${Math.round(r.avg_time_to_resolve_ms / 1000)}s`
                      : "—"}
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </CardContent>
      </Card>
    </div>
  );
}
