"use client";

import { useEffect, useState } from "react";
import { toast } from "sonner";
import { PageHeader } from "@/components/PageHeader";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { SystemGraph } from "@/components/SystemGraph";
import { VitalsLine } from "@/components/VitalsLine";
import { apiGet, apiPost } from "@/lib/api";
import { firstSentence, labelFault, labelScenario, labelService } from "@/lib/labels";

type Scenario = { id: string; name: string; description: string };

const SERVICES = [
  "gateway",
  "auth-svc",
  "catalog-svc",
  "orders-svc",
  "payments-svc",
  "inventory-svc",
];

const FAULTS = [
  "latency",
  "error_rate",
  "crash",
  "memory_leak",
  "malformed_response",
  "db_pool_exhaustion",
];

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
        setMessage(e instanceof Error ? e.message : "Could not load scenarios.");
      }
    })();
  }, []);

  const injectScenario = async (id: string) => {
    setBusy(id);
    setMessage(null);
    try {
      await apiPost("/api/chaos/inject", { scenario_id: id });
      const text = `Started ${labelScenario(id)}. Watch Overview and Approvals.`;
      setMessage(text);
      toast.success(text);
    } catch (e) {
      const text = e instanceof Error ? e.message : "Could not inject the failure.";
      setMessage(text);
      toast.error(text);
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
      const text = `Fault on ${labelService(manual.service)}.`;
      setMessage(text);
      toast.success(text);
    } catch (e) {
      const text = e instanceof Error ? e.message : "Could not inject the failure.";
      setMessage(text);
      toast.error(text);
    } finally {
      setBusy(null);
    }
  };

  return (
    <div className="space-y-4">
      <PageHeader title="Chaos">
        Break a sandbox service, then watch Reflex diagnose and recover.
      </PageHeader>

      {message && (
        <Alert>
          <AlertDescription>{message}</AlertDescription>
        </Alert>
      )}

      <VitalsLine />
      <SystemGraph compact />

      <section className="grid gap-3 md:grid-cols-2">
        {scenarios.map((s) => (
          <Card key={s.id} size="sm">
            <CardHeader>
              <CardTitle>{labelScenario(s.id) || s.name}</CardTitle>
              <CardDescription>{firstSentence(s.description, 160)}</CardDescription>
            </CardHeader>
            <CardFooter>
              <Button
                variant="destructive"
                disabled={busy === s.id}
                onClick={() => void injectScenario(s.id)}
              >
                Inject
              </Button>
            </CardFooter>
          </Card>
        ))}
      </section>

      <details className="rounded-2xl bg-card p-4 ring-1 ring-foreground/10">
        <summary className="cursor-pointer font-heading text-base">Custom fault</summary>
        <p className="mt-1 text-sm text-muted-foreground">Target one service with a specific failure.</p>
        <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <div className="space-y-2">
            <Label>Service</Label>
            <Select
              value={manual.service}
              onValueChange={(value) => {
                if (value) setManual({ ...manual, service: value });
              }}
            >
              <SelectTrigger className="w-full">
                <SelectValue>{labelService(manual.service)}</SelectValue>
              </SelectTrigger>
              <SelectContent>
                {SERVICES.map((s) => (
                  <SelectItem key={s} value={s}>
                    {labelService(s)}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
          <div className="space-y-2">
            <Label>Fault</Label>
            <Select
              value={manual.fault_type}
              onValueChange={(value) => {
                if (value) setManual({ ...manual, fault_type: value });
              }}
            >
              <SelectTrigger className="w-full">
                <SelectValue>{labelFault(manual.fault_type)}</SelectValue>
              </SelectTrigger>
              <SelectContent>
                {FAULTS.map((s) => (
                  <SelectItem key={s} value={s}>
                    {labelFault(s)}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
          <div className="space-y-2">
            <Label htmlFor="latency-ms">Latency (ms)</Label>
            <Input
              id="latency-ms"
              type="number"
              value={manual.latency_ms}
              onChange={(e) => setManual({ ...manual, latency_ms: Number(e.target.value) || 0 })}
            />
          </div>
          <div className="space-y-2">
            <Label htmlFor="duration-s">Duration (s)</Label>
            <Input
              id="duration-s"
              type="number"
              value={manual.duration_seconds}
              onChange={(e) =>
                setManual({ ...manual, duration_seconds: Number(e.target.value) || 1 })
              }
            />
          </div>
        </div>
        <div className="mt-3">
          <Button variant="outline" disabled={busy === "manual"} onClick={() => void injectManual()}>
            Inject
          </Button>
        </div>
      </details>
    </div>
  );
}
