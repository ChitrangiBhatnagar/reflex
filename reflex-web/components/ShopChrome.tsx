"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";
import { cartCount, loadCart, loadToken } from "@/lib/cart";

export function ShopChrome() {
  const pathname = usePathname();
  const [count, setCount] = useState(0);
  const [signedIn, setSignedIn] = useState(false);

  useEffect(() => {
    const tick = () => {
      setCount(cartCount(loadCart()));
      setSignedIn(Boolean(loadToken()));
    };
    tick();
    window.addEventListener("reflex-cart", tick);
    window.addEventListener("storage", tick);
    return () => {
      window.removeEventListener("reflex-cart", tick);
      window.removeEventListener("storage", tick);
    };
  }, [pathname]);

  const links = [
    {
      href: "/shop",
      label: "Catalog",
      match: (p: string) =>
        p === "/shop" ||
        (p.startsWith("/shop/") &&
          !p.startsWith("/shop/cart") &&
          !p.startsWith("/shop/checkout") &&
          !p.startsWith("/shop/orders")),
    },
    { href: "/shop/cart", label: count ? `Cart (${count})` : "Cart", match: (p: string) => p.startsWith("/shop/cart") },
    { href: "/shop/checkout", label: "Checkout", match: (p: string) => p.startsWith("/shop/checkout") },
    { href: "/shop/orders", label: signedIn ? "Orders" : "Sign in", match: (p: string) => p.startsWith("/shop/orders") },
  ];

  return (
    <div className="mb-8 flex flex-wrap items-end justify-between gap-4 border-b border-border pb-4">
      <div>
        <p className="font-heading text-xs tracking-[0.25em] text-primary uppercase">Live mesh storefront</p>
        <h1 className="font-heading mt-1 text-4xl tracking-tight">Counter</h1>
      </div>
      <nav className="flex flex-wrap gap-1" aria-label="Shop">
        {links.map((link) => {
          const active = link.match(pathname);
          return (
            <Link
              key={link.href}
              href={link.href}
              className={`rounded-md px-3 py-1.5 text-sm ${
                active ? "bg-primary text-primary-foreground" : "text-muted-foreground hover:bg-muted hover:text-foreground"
              }`}
            >
              {link.label}
            </Link>
          );
        })}
      </nav>
    </div>
  );
}
