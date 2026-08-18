"use client";

import { useEffect, useState } from "react";
import { toast } from "sonner";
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
        setMessage(e instanceof Error ? e.message : "failed to load scenarios");
      }
    })();
  }, []);

  const injectScenario = async (id: string) => {
    setBusy(id);
    setMessage(null);
    try {
      await apiPost("/api/chaos/inject", { scenario_id: id });
      const text = `Injected ${id}. Agent run scheduled — watch the graph and Approvals.`;
      setMessage(text);
      toast.success(text);
    } catch (e) {
      const text = e instanceof Error ? e.message : "inject failed";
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
      const text = "Manual fault injected. Agent run scheduled.";
      setMessage(text);
      toast.success(text);
    } catch (e) {
      const text = e instanceof Error ? e.message : "inject failed";
      setMessage(text);
      toast.error(text);
    } finally {
      setBusy(null);
    }
  };

  return (
    <div className="space-y-4">
      <div>
        <h1 className="font-heading text-3xl tracking-tight">Chaos Console</h1>
        <p className="text-sm text-muted-foreground">
          Game Day scenarios break the sandbox mesh and kick the Reflex agent loop.
        </p>
      </div>

      {message && (
        <Alert>
          <AlertDescription className="font-mono text-xs">{message}</AlertDescription>
        </Alert>
      )}

      <VitalsLine />
      <SystemGraph compact />

      <section className="grid gap-3 md:grid-cols-2">
        {scenarios.map((s) => (
          <Card key={s.id} size="sm">
            <CardHeader>
              <CardTitle>{s.name}</CardTitle>
              <CardDescription>{s.description}</CardDescription>
            </CardHeader>
            <CardFooter>
              <Button
                variant="destructive"
                disabled={busy === s.id}
                onClick={() => void injectScenario(s.id)}
              >
                Inject Failure
              </Button>
            </CardFooter>
          </Card>
        ))}
      </section>

      <Card>
        <CardHeader>
          <CardTitle>Manual inject</CardTitle>
          <CardDescription>Target a single service with a specific fault.</CardDescription>
        </CardHeader>
        <CardContent className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <div className="space-y-2">
            <Label>Service</Label>
            <Select
              value={manual.service}
              onValueChange={(value) => {
                if (value) setManual({ ...manual, service: value });
              }}
            >
              <SelectTrigger className="w-full">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {SERVICES.map((s) => (
                  <SelectItem key={s} value={s}>
                    {s}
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
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {FAULTS.map((s) => (
                  <SelectItem key={s} value={s}>
                    {s}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
          <div className="space-y-2">
            <Label htmlFor="latency-ms">Latency ms</Label>
            <Input
              id="latency-ms"
              type="number"
              value={manual.latency_ms}
              onChange={(e) =>
                setManual({ ...manual, latency_ms: Number(e.target.value) || 0 })
              }
            />
          </div>
          <div className="space-y-2">
            <Label htmlFor="duration-s">Duration s</Label>
            <Input
              id="duration-s"
              type="number"
              value={manual.duration_seconds}
              onChange={(e) =>
                setManual({ ...manual, duration_seconds: Number(e.target.value) || 1 })
              }
            />
          </div>
        </CardContent>
        <CardFooter>
          <Button
            variant="outline"
            disabled={busy === "manual"}
            onClick={() => void injectManual()}
          >
            Inject Failure
          </Button>
        </CardFooter>
      </Card>
    </div>
  );
}
