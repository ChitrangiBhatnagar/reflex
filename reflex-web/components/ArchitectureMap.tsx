"use client";

import { useEffect, useState } from "react";
import { MeshCanvas } from "@/components/MeshCanvas";
import { apiGet } from "@/lib/api";
import { labelService, labelStatus } from "@/lib/labels";
import { toneCss, toneFromHealth } from "@/lib/meshLayout";
import type { SystemGraphResponse } from "@/lib/types";
import { useReflexEvents } from "@/lib/useReflexEvents";

const PURPOSE: Record<string, string> = {
  gateway: "Front door. The shop and other clients call here; it forwards to auth, catalog, and orders.",
  "auth-svc": "Issues and checks login tokens for checkout.",
  "catalog-svc": "Product list and prices. The shop grid is this service.",
  "orders-svc": "Creates orders: reserve inventory, charge payments, save the order.",
  "payments-svc": "Charges and refunds. Checkout says Payment failed when this errors.",
  "inventory-svc": "Stock reservations so two checkouts cannot take the same unit.",
  postgres: "Order-adjacent data plane.",
  redis: "Sessions, order records, and cache used by several services.",
};

type Detail = {
  id: string;
  purpose: string;
  health: SystemGraphResponse["health"][string];
  logs: string;
};

export function ArchitectureMap({
  highlight,
  compact = false,
}: {
  highlight?: string | null;
  compact?: boolean;
}) {
  const [data, setData] = useState<SystemGraphResponse | null>(null);
  const [selected, setSelected] = useState<string | null>(null);
  const [detail, setDetail] = useState<Detail | null>(null);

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
    const id = setInterval(() => void load(), 4000);
    return () => clearInterval(id);
  }, []);

  const active = selected || highlight || "gateway";
  const edges = data?.topology.edges || [];

  useEffect(() => {
    setDetail({
      id: active,
      purpose: PURPOSE[active] || "Mesh node.",
      health: data?.health?.[active] || {},
      logs: "",
    });
    let cancelled = false;
    void apiGet<Detail>(`/api/system/services/${active}`)
      .then((d) => {
        if (!cancelled) setDetail(d);
      })
      .catch(() => {
        /* keep local purpose/health */
      });
    return () => {
      cancelled = true;
    };
  }, [active, data]);

  const links = edges.filter((e) => e.from === active || e.to === active);

  return (
    <div className={compact ? "space-y-3" : "grid gap-6 xl:grid-cols-[minmax(0,1fr)_20rem]"}>
      <div className="overflow-hidden border border-border bg-card">
        <MeshCanvas data={data} active={active} onSelect={setSelected} compact={compact} />
      </div>
      <aside className="border border-border bg-card p-4 text-sm">
        {detail ? (
          <>
            <p className="font-heading text-lg">{labelService(detail.id)}</p>
            <p
              className="mt-1 text-xs tracking-wide uppercase"
              style={{ color: toneCss(toneFromHealth(detail.id, data?.health, edges)) }}
            >
              {labelStatus(detail.health?.state || (detail.health?.ok === false ? "critical" : "healthy"))}
            </p>
            <p className="mt-3 text-muted-foreground">{detail.purpose}</p>
            {links.length > 0 ? (
              <p className="mt-3 text-xs text-muted-foreground">
                Linked to {links.map((e) => labelService(e.from === active ? e.to : e.from)).join(", ")}
              </p>
            ) : null}
            {detail.health?.error ? (
              <p className="mt-3 font-mono text-xs text-destructive">{detail.health.error}</p>
            ) : null}
            {(detail.health?.active_faults || []).length > 0 ? (
              <p className="mt-3 font-mono text-xs">
                Faults: {(detail.health.active_faults || []).map((f) => f.fault_type).join(", ")}
              </p>
            ) : null}
            <pre className="mt-4 max-h-56 overflow-auto font-mono text-[11px] leading-relaxed text-muted-foreground">
              {detail.logs || "No logs for this node."}
            </pre>
          </>
        ) : (
          <p className="text-muted-foreground">Loading node detail from the live mesh…</p>
        )}
      </aside>
    </div>
  );
}
