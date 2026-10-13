"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";
import {
  ChartBarIcon,
  HardDrivesIcon,
  LightningIcon,
  PulseIcon,
  ShieldCheckIcon,
} from "@phosphor-icons/react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { isDemoMode } from "@/lib/demo";
import { useReflexEvents } from "@/lib/useReflexEvents";

const REPO_URL = "https://github.com/ChitrangiBhatnagar/reflex";

const NAV = [
  { href: "/", label: "Console", icon: PulseIcon },
  { href: "/chaos", label: "Chaos", icon: LightningIcon },
  { href: "/approvals", label: "Approvals", icon: ShieldCheckIcon },
  { href: "/memory", label: "Memory", icon: HardDrivesIcon },
  { href: "/learning", label: "Learning", icon: ChartBarIcon },
];

export function Shell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const { connected } = useReflexEvents();
  // Resolved after mount: demo mode depends on window.location, which the server can't see.
  const [demo, setDemo] = useState(false);
  useEffect(() => setDemo(isDemoMode()), []);

  return (
    <div className="min-h-svh">
      <header className="sticky top-0 z-40 border-b bg-background/80 backdrop-blur">
        <div className="mx-auto flex max-w-7xl items-center justify-between gap-4 px-4 py-3">
          <Link href="/" className="font-heading text-xl tracking-tight">
            Reflex
          </Link>
          <nav className="flex flex-wrap items-center gap-1">
            {NAV.map((item) => {
              const active =
                item.href === "/"
                  ? pathname === "/"
                  : pathname.startsWith(item.href);
              const Icon = item.icon;
              return (
                <Button
                  key={item.href}
                  variant={active ? "secondary" : "ghost"}
                  size="sm"
                  render={<Link href={item.href} />}
                >
                  <Icon data-icon="inline-start" />
                  {item.label}
                </Button>
              );
            })}
          </nav>
          {demo ? (
            <Badge variant="outline" className="gap-1.5">
              <span className="size-1.5 rounded-full bg-anomaly" />
              demo
            </Badge>
          ) : (
            <Badge variant={connected ? "outline" : "destructive"} className="gap-1.5">
              <span
                className={`size-1.5 rounded-full ${connected ? "bg-healthy" : "bg-critical"}`}
              />
              {connected ? "live" : "offline"}
            </Badge>
          )}
        </div>
        {demo && (
          <div className="border-t bg-anomaly/10">
            <p className="mx-auto max-w-7xl px-4 py-2 text-xs text-muted-foreground">
              <span className="font-medium text-foreground">Interactive demo.</span> The mesh,
              chaos and agents are simulated in your browser, so nothing needs installing. Try{" "}
              <Link href="/chaos" className="text-primary underline-offset-4 hover:underline">
                Chaos
              </Link>{" "}
              → <span className="font-mono">Bad catalog deploy</span>, then approve the rollback
              on{" "}
              <Link href="/approvals" className="text-primary underline-offset-4 hover:underline">
                Approvals
              </Link>
              . The real system (LangGraph agents, FastAPI, Postgres, Qdrant) runs with Docker, see
              the{" "}
              <a
                href={REPO_URL}
                target="_blank"
                rel="noreferrer"
                className="text-primary underline-offset-4 hover:underline"
              >
                GitHub repo
              </a>
              .
            </p>
          </div>
        )}
      </header>
      <main className="mx-auto max-w-7xl px-4 py-6">{children}</main>
    </div>
  );
}
