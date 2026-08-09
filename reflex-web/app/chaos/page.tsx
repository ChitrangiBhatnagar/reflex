"use client";

import { useEffect, useState } from "react";
import { SystemGraph } from "@/components/SystemGraph";
import { VitalsLine } from "@/components/VitalsLine";
import { apiGet, apiPost } from "@/lib/api";

type Scenario = { id: string; name: string; description: string };

export default function ChaosPage() {
  const [scenarios, setScenarios] = useState<Scenario[]>([]);
  const [busy, setBusy] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [manual, setManual] = useState({
    service: "payments-svc",
    fault_type: "latency",
    latency_ms: 2000,
    duration_seconds: 45,
  });

  useEffect(() => {
    void (async () => {
      try {
        const data = await apiGet<{ scenarios: Scenario[] }>("/api/chaos/scenarios");
        setScenarios(data.scenarios || []);
      } catch (e) {
        setMessage(e instanceof Error ? e.message : "failed to load scenarios");
      }
    })();
  }, []);

  const injectScenario = async (id: string) => {
    setBusy(id);
    setMessage(null);
    try {
      await apiPost("/api/chaos/inject", { scenario_id: id });
      setMessage(`Injected ${id}. Agent run scheduled — watch the graph and Approvals.`);
    } catch (e) {
      setMessage(e instanceof Error ? e.message : "inject failed");
    } finally {
      setBusy(null);
    }
  };

  const injectManual = async () => {
    setBusy("manual");
    setMessage(null);
    try {
      await apiPost("/api/chaos/inject", {
        service: manual.service,
        fault_type: manual.fault_type,
        params:
          manual.fault_type === "latency"
            ? { latency_ms: manual.latency_ms }
            : manual.fault_type === "error_rate" || manual.fault_type === "malformed_response"
              ? { rate: 0.4 }
              : {},
        duration_seconds: manual.duration_seconds,
      });
      setMessage("Manual fault injected. Agent run scheduled.");
    } catch (e) {
      setMessage(e instanceof Error ? e.message : "inject failed");
    } finally {
      setBusy(null);
    }
  };

  return (
    <div className="space-y-4">
      <div>
        <h1 className="font-display text-3xl text-mist">Chaos Console</h1>
        <p className="text-sm text-mute">
          Game Day scenarios break the sandbox mesh and kick the Reflex agent loop.
        </p>
      </div>

      {message && <p className="font-mono text-xs text-anomaly">{message}</p>}

      <VitalsLine />
      <SystemGraph compact />

      <section className="grid gap-3 md:grid-cols-2">
        {scenarios.map((s) => (
          <div key={s.id} className="rounded-lg border border-white/5 bg-panel p-4">
            <h2 className="font-display text-lg text-mist">{s.name}</h2>
            <p className="mt-1 text-sm text-mute">{s.description}</p>
            <button
              type="button"
              disabled={busy === s.id}
              onClick={() => void injectScenario(s.id)}
              className="mt-3 rounded bg-critical/20 px-3 py-1.5 text-sm text-critical"
            >
              Inject Failure
            </button>
          </div>
        ))}
      </section>

      <section className="rounded-lg border border-white/5 bg-panel p-4">
        <h2 className="font-display text-lg text-mist">Manual inject</h2>
        <div className="mt-3 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <label className="text-xs text-mute">
            Service
            <select
              className="mt-1 w-full rounded bg-ink px-2 py-2 text-sm text-mist"
              value={manual.service}
              onChange={(e) => setManual({ ...manual, service: e.target.value })}
            >
              {[
                "gateway",
                "auth-svc",
                "catalog-svc",
                "orders-svc",
                "payments-svc",
                "inventory-svc",
              ].map((s) => (
                <option key={s} value={s}>
                  {s}
                </option>
              ))}
            </select>
          </label>
          <label className="text-xs text-mute">
            Fault
            <select
              className="mt-1 w-full rounded bg-ink px-2 py-2 text-sm text-mist"
              value={manual.fault_type}
              onChange={(e) => setManual({ ...manual, fault_type: e.target.value })}
            >
              {[
                "latency",
                "error_rate",
                "crash",
                "memory_leak",
                "malformed_response",
                "db_pool_exhaustion",
              ].map((s) => (
                <option key={s} value={s}>
                  {s}
                </option>
              ))}
            </select>
          </label>
          <label className="text-xs text-mute">
            Latency ms
            <input
              type="number"
              className="mt-1 w-full rounded bg-ink px-2 py-2 text-sm text-mist"
              value={manual.latency_ms}
              onChange={(e) =>
                setManual({ ...manual, latency_ms: Number(e.target.value) || 0 })
              }
            />
          </label>
          <label className="text-xs text-mute">
            Duration s
            <input
              type="number"
              className="mt-1 w-full rounded bg-ink px-2 py-2 text-sm text-mist"
              value={manual.duration_seconds}
              onChange={(e) =>
                setManual({ ...manual, duration_seconds: Number(e.target.value) || 1 })
              }
            />
          </label>
        </div>
        <button
          type="button"
          disabled={busy === "manual"}
          onClick={() => void injectManual()}
          className="mt-3 rounded bg-anomaly/20 px-3 py-1.5 text-sm text-anomaly"
        >
          Inject Failure
        </button>
      </section>
    </div>
  );
}
