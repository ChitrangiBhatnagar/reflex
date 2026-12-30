"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { cartTotal, loadCart, setCartQty, type CartLine } from "@/lib/cart";
import { money } from "@/lib/shop";

export default function CartPage() {
  const [cart, setCart] = useState<CartLine[]>([]);
  useEffect(() => setCart(loadCart()), []);

  return (
    <div className="grid gap-8 lg:grid-cols-[minmax(0,1fr)_18rem]">
      <div>
        <h2 className="font-heading text-2xl">Your bag</h2>
        {cart.length === 0 ? (
          <p className="mt-4 text-sm text-muted-foreground">
            Empty.{" "}
            <Link href="/shop" className="underline">
              Browse the catalog
            </Link>
            .
          </p>
        ) : (
          <ul className="mt-6 divide-y divide-border">
            {cart.map((line) => (
              <li key={line.product.id} className="flex flex-wrap items-center justify-between gap-3 py-4">
                <div>
                  <Link href={`/shop/${line.product.id}`} className="font-heading text-lg hover:underline">
                    {line.product.name}
                  </Link>
                  <p className="text-sm text-muted-foreground">{money(line.product.price_cents)} each</p>
                </div>
                <div className="flex items-center gap-2">
                  <Button size="sm" variant="outline" onClick={() => setCart(setCartQty(line.product.id, line.qty - 1))}>
                    −
                  </Button>
                  <span className="w-8 text-center tabular-nums">{line.qty}</span>
                  <Button size="sm" variant="outline" onClick={() => setCart(setCartQty(line.product.id, line.qty + 1))}>
                    +
                  </Button>
                  <span className="w-20 text-right font-mono text-sm">
                    {money(line.product.price_cents * line.qty)}
                  </span>
                </div>
              </li>
            ))}
          </ul>
        )}
      </div>
      <aside className="h-fit border border-border bg-card p-5">
        <h3 className="font-heading text-lg">Order summary</h3>
        <p className="mt-4 flex justify-between font-heading text-lg">
          <span>Total</span>
          <span>{money(cartTotal(cart))}</span>
        </p>
        {cart.length === 0 ? (
          <Button className="mt-4 w-full" disabled>
            Checkout
          </Button>
        ) : (
          <Link
            href="/shop/checkout"
            className="mt-4 inline-flex h-9 w-full items-center justify-center rounded-4xl bg-primary text-sm font-medium text-primary-foreground"
          >
            Checkout
          </Link>
        )}
        <p className="mt-3 text-xs text-muted-foreground">
          Checkout signs in against auth-svc, reserves inventory, and charges payments-svc.
        </p>
      </aside>
    </div>
  );
}
