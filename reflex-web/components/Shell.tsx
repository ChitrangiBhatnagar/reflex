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
  { href: "/", label: "Overview", icon: PulseIcon },
  { href: "/demo", label: "Demo", icon: LightningIcon },
  { href: "/shop", label: "Shop", icon: PulseIcon },
  { href: "/system", label: "System", icon: HardDrivesIcon },
  { href: "/chaos", label: "Chaos", icon: LightningIcon },
  { href: "/approvals", label: "Approvals", icon: ShieldCheckIcon },
  { href: "/memory", label: "Memory", icon: HardDrivesIcon },
  { href: "/learning", label: "Learning", icon: ChartBarIcon },
];

export function Shell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const { connected } = useReflexEvents();
  const [demo, setDemo] = useState(false);
  const [embed, setEmbed] = useState(false);
  useEffect(() => setDemo(isDemoMode()), []);
  useEffect(() => {
    setEmbed(new URLSearchParams(window.location.search).has("embed"));
  }, []);

  return (
    <div className="min-h-svh">
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-4 focus:z-50 focus:rounded-md focus:bg-card focus:px-3 focus:py-2"
      >
        Skip to content
      </a>
      {embed ? null : (
      <header className="sticky top-0 z-40 border-b bg-background/85 backdrop-blur">
        <div className="mx-auto flex max-w-6xl items-center gap-3 px-4 py-2.5">
          <Link href="/" className="font-heading shrink-0 text-lg tracking-tight">
            Reflex
          </Link>
          <nav className="flex min-w-0 flex-1 items-center gap-0.5 overflow-x-auto">
            {NAV.map((item) => {
              const active =
                item.href === "/" ? pathname === "/" : pathname.startsWith(item.href);
              const Icon = item.icon;
              return (
                <Button
                  key={item.href}
                  variant={active ? "secondary" : "ghost"}
                  size="sm"
                  render={<Link href={item.href} />}
                >
                  <Icon data-icon="inline-start" aria-hidden="true" />
                  {item.label}
                </Button>
              );
            })}
          </nav>
          {demo ? (
            <Badge variant="outline" className="gap-1.5">
              <span className="size-1.5 rounded-full bg-anomaly" aria-hidden="true" />
              Demo
            </Badge>
          ) : (
            <Badge
              variant={connected ? "outline" : "destructive"}
              className="gap-1.5"
              aria-live="polite"
            >
              <span
                className={`size-1.5 rounded-full ${connected ? "bg-healthy" : "bg-critical"}`}
                aria-hidden="true"
              />
              {connected ? "Live" : "Offline"}
            </Badge>
          )}
        </div>
        {demo && (
          <div className="border-t bg-anomaly/10">
            <p className="mx-auto max-w-6xl px-4 py-2 text-xs text-muted-foreground">
              <span className="font-medium text-foreground">Browser demo.</span> Mesh and agents are
              simulated here. Try{" "}
              <Link href="/chaos" className="text-primary underline-offset-4 hover:underline">
                Chaos
              </Link>{" "}
              → Bad catalog deploy, then{" "}
              <Link href="/approvals" className="text-primary underline-offset-4 hover:underline">
                Approvals
              </Link>
              . Docker run:{" "}
              <a
                href={REPO_URL}
                target="_blank"
                rel="noreferrer"
                className="text-primary underline-offset-4 hover:underline"
              >
                GitHub
              </a>
              .
            </p>
          </div>
        )}
      </header>
      )}
      <main id="main" className={`mx-auto max-w-6xl scroll-mt-16 px-4 ${embed ? "py-3" : "py-6"}`}>
        {children}
      </main>
    </div>
  );
}
