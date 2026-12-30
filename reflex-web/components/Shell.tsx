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
  ShoppingBagIcon,
  TreeStructureIcon,
} from "@phosphor-icons/react";
import { ThemeToggle } from "@/components/ThemeToggle";
import { Badge } from "@/components/ui/badge";
import { isDemoMode } from "@/lib/demo";
import { useReflexEvents } from "@/lib/useReflexEvents";

const NAV = [
  {
    label: "Watch",
    items: [
      { href: "/demo", label: "Demo", icon: LightningIcon },
      { href: "/shop", label: "Shop", icon: ShoppingBagIcon },
      { href: "/system", label: "System", icon: TreeStructureIcon },
    ],
  },
  {
    label: "Ops",
    items: [
      { href: "/", label: "Overview", icon: PulseIcon },
      { href: "/approvals", label: "Approvals", icon: ShieldCheckIcon },
      { href: "/chaos", label: "Chaos", icon: LightningIcon },
    ],
  },
  {
    label: "Memory",
    items: [
      { href: "/memory", label: "Memory", icon: HardDrivesIcon },
      { href: "/learning", label: "Learning", icon: ChartBarIcon },
    ],
  },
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
    <div className={embed ? "min-h-svh" : "grid min-h-svh grid-cols-[13.5rem_minmax(0,1fr)]"}>
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-4 focus:z-50 focus:rounded-md focus:bg-card focus:px-3 focus:py-2"
      >
        Skip to content
      </a>
      {embed ? null : (
        <aside className="sticky top-0 h-svh overflow-y-auto border-r border-border bg-sidebar text-sidebar-foreground">
          <div className="px-4 py-5">
            <Link href="/demo" className="font-heading text-lg tracking-tight">
              Reflex
            </Link>
            <Badge
              variant={connected || demo ? "outline" : "destructive"}
              className="mt-3 gap-1.5"
              aria-live="polite"
            >
              <span
                className={`size-1.5 rounded-full ${
                  demo ? "bg-anomaly" : connected ? "bg-healthy" : "bg-critical"
                }`}
                aria-hidden="true"
              />
              {demo ? "Simulated" : connected ? "Live" : "Offline"}
            </Badge>
          </div>
          <nav className="space-y-5 px-3 pb-6">
            {NAV.map((group) => (
              <div key={group.label}>
                <p className="px-2 pb-1 text-[10px] font-medium tracking-[0.18em] text-muted-foreground uppercase">
                  {group.label}
                </p>
                {group.items.map((item) => {
                  const active =
                    item.href === "/" ? pathname === "/" : pathname.startsWith(item.href);
                  const Icon = item.icon;
                  return (
                    <Link
                      key={item.href}
                      href={item.href}
                      className={`flex items-center gap-2 rounded-md px-2.5 py-2 text-sm ${
                        active
                          ? "bg-sidebar-accent text-sidebar-accent-foreground"
                          : "text-muted-foreground hover:bg-sidebar-accent/60 hover:text-foreground"
                      }`}
                    >
                      <Icon className="size-4 shrink-0" aria-hidden="true" />
                      {item.label}
                    </Link>
                  );
                })}
              </div>
            ))}
          </nav>
          <div className="px-3 pb-6">
            <ThemeToggle />
          </div>
        </aside>
      )}
      <main id="main" className={`min-w-0 ${embed ? "px-4 py-3" : "px-4 py-6 lg:px-8"}`}>
        <div className={embed ? "" : "mx-auto max-w-6xl"}>{children}</div>
      </main>
    </div>
  );
}
