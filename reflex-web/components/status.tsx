import type { ReactNode } from "react";
import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";

export function statusTone(status?: string): string {
  if (status === "resolved" || status === "healthy") return "text-healthy";
  if (
    status === "awaiting_approval" ||
    status === "degraded" ||
    status === "verifying" ||
    status === "planning"
  ) {
    return "text-anomaly";
  }
  if (status === "failed" || status === "escalated" || status === "critical") {
    return "text-critical";
  }
  return "text-muted-foreground";
}

export function StatusBadge({ children }: { children: ReactNode }) {
  const label = String(children);
  return (
    <Badge variant="outline" className={cn("font-mono", statusTone(label))}>
      {children}
    </Badge>
  );
}
