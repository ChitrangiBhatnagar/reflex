"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  ChartBarIcon,
  HardDrivesIcon,
  LightningIcon,
  PulseIcon,
  ShieldCheckIcon,
} from "@phosphor-icons/react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { useReflexEvents } from "@/lib/useReflexEvents";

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
          <Badge variant={connected ? "outline" : "destructive"} className="gap-1.5">
            <span
              className={`size-1.5 rounded-full ${connected ? "bg-healthy" : "bg-critical"}`}
            />
            {connected ? "live" : "offline"}
          </Badge>
        </div>
      </header>
      <main className="mx-auto max-w-7xl px-4 py-6">{children}</main>
    </div>
  );
}
