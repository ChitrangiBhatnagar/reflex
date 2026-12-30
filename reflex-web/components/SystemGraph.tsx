"use client";

import { useEffect, useState } from "react";
import { MeshCanvas } from "@/components/MeshCanvas";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { apiGet } from "@/lib/api";
import type { SystemGraphResponse } from "@/lib/types";
import { useReflexEvents } from "@/lib/useReflexEvents";

export function SystemGraph({ compact = false }: { compact?: boolean }) {
  const [data, setData] = useState<SystemGraphResponse | null>(null);

  const load = async () => {
    try {
      setData(await apiGet<SystemGraphResponse>("/api/system/graph"));
    } catch {
      // keep last
    }
  };

  useReflexEvents((ev) => {
    if (ev.type === "chaos_injected" || ev.type === "incident_status" || ev.type === "agent_event") {
      void load();
    }
  });

  useEffect(() => {
    void load();
    const id = setInterval(() => void load(), 5000);
    return () => clearInterval(id);
  }, []);

  const issueCount = Object.values(data?.health || {}).filter(
    (h) => h.state === "degraded" || h.state === "critical" || h.ok === false,
  ).length;

  const svg = <MeshCanvas data={data} compact={compact} />;

  if (compact) {
    return (
      <Card size="sm">
        <CardContent>{svg}</CardContent>
      </Card>
    );
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>Mesh</CardTitle>
        <CardDescription>
          {issueCount === 0
            ? "All services linked and healthy"
            : `${issueCount} service${issueCount === 1 ? "" : "s"} need attention`}
        </CardDescription>
      </CardHeader>
      <CardContent>{svg}</CardContent>
    </Card>
  );
}
