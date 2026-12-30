import type { ReactNode } from "react";
import { Badge } from "@/components/ui/badge";
import { labelStatus } from "@/lib/labels";
import { cn } from "@/lib/utils";

export function statusTone(status?: string): string {
  if (status === "resolved" || status === "healthy" || status === "succeeded") return "text-healthy";
  if (
    status === "awaiting_approval" ||
    status === "degraded" ||
    status === "verifying" ||
    status === "planning" ||
    status === "proposed"
  ) {
    return "text-anomaly";
  }
  if (status === "failed" || status === "escalated" || status === "critical" || status === "rejected") {
    return "text-critical";
  }
  return "text-muted-foreground";
}

export function StatusBadge({
  children,
  raw,
}: {
  children: ReactNode;
  raw?: string;
}) {
  const code = raw ?? String(children);
  return (
    <Badge variant="outline" className={cn("font-medium", statusTone(code))}>
      {labelStatus(code)}
    </Badge>
  );
}
