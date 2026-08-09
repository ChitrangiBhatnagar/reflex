"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useReflexEvents } from "@/lib/useReflexEvents";

const NAV = [
  { href: "/", label: "Console" },
  { href: "/chaos", label: "Chaos" },
  { href: "/approvals", label: "Approvals" },
  { href: "/memory", label: "Memory" },
  { href: "/learning", label: "Learning" },
];

export function Shell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const { connected } = useReflexEvents();

  return (
    <div className="min-h-screen">
      <header className="border-b border-white/5 bg-ink/80 backdrop-blur">
        <div className="mx-auto flex max-w-7xl items-center justify-between gap-4 px-4 py-3">
          <Link href="/" className="font-display text-xl tracking-tight text-mist">
            Reflex
          </Link>
          <nav className="flex flex-wrap items-center gap-1 text-sm">
            {NAV.map((item) => {
              const active =
                item.href === "/"
                  ? pathname === "/"
                  : pathname.startsWith(item.href);
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  className={`rounded px-3 py-1.5 ${
                    active ? "bg-panel text-healthy" : "text-mute hover:text-mist"
                  }`}
                >
                  {item.label}
                </Link>
              );
            })}
          </nav>
          <div className="flex items-center gap-2 text-xs text-mute">
            <span
              className={`inline-block h-2 w-2 rounded-full ${
                connected ? "bg-healthy" : "bg-critical"
              }`}
            />
            {connected ? "live" : "offline"}
          </div>
        </div>
      </header>
      <main className="mx-auto max-w-7xl px-4 py-6">{children}</main>
    </div>
  );
}
