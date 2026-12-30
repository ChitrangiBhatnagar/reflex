"use client";

import { useEffect, useMemo, useState } from "react";
import { Bar, BarChart, CartesianGrid, XAxis, YAxis } from "recharts";
import { PageHeader } from "@/components/PageHeader";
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
import { formatSeconds, labelAction, labelSignature } from "@/lib/labels";

type EffRow = {
  root_cause_signature: string;
  action_type: string;
  success_count: number;
  failure_count: number;
  avg_time_to_resolve_ms?: number | null;
};

const chartConfig = {
  success: { label: "Worked", color: "var(--healthy)" },
  failure: { label: "Failed", color: "var(--critical)" },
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
        name: `${labelSignature(r.root_cause_signature)} · ${labelAction(r.action_type)}`,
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
      <PageHeader title="Learning">Which fixes actually recovered the mesh.</PageHeader>

      <Card size="sm">
        <CardHeader>
          <CardDescription>Success rate</CardDescription>
          <CardTitle className="font-heading text-3xl tabular-nums text-healthy">{overall}%</CardTitle>
        </CardHeader>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>What worked</CardTitle>
        </CardHeader>
        <CardContent>
          {chart.length ? (
            <ChartContainer config={chartConfig} className="h-64 w-full">
              <BarChart data={chart}>
                <CartesianGrid vertical={false} />
                <XAxis dataKey="name" hide />
                <YAxis />
                <ChartTooltip content={<ChartTooltipContent />} />
                <ChartLegend content={<ChartLegendContent />} />
                <Bar dataKey="success" fill="var(--healthy)" radius={4} />
                <Bar dataKey="failure" fill="var(--critical)" radius={4} />
              </BarChart>
            </ChartContainer>
          ) : (
            <p className="text-sm text-muted-foreground">No outcomes yet — recover an incident first.</p>
          )}
        </CardContent>
      </Card>

      {rows.length > 0 ? (
        <Card>
          <CardContent>
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Cause</TableHead>
                  <TableHead>Fix</TableHead>
                  <TableHead>Worked</TableHead>
                  <TableHead>Failed</TableHead>
                  <TableHead>Avg time</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody className="text-sm">
                {rows.map((r) => (
                  <TableRow key={`${r.root_cause_signature}-${r.action_type}`}>
                    <TableCell>{labelSignature(r.root_cause_signature)}</TableCell>
                    <TableCell>{labelAction(r.action_type)}</TableCell>
                    <TableCell className="tabular-nums text-healthy">{r.success_count}</TableCell>
                    <TableCell className="tabular-nums text-critical">{r.failure_count}</TableCell>
                    <TableCell className="tabular-nums">
                      {formatSeconds(r.avg_time_to_resolve_ms) || "—"}
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </CardContent>
        </Card>
      ) : null}
    </div>
  );
}
