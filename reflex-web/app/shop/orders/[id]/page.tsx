"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { loadToken } from "@/lib/cart";
import { isShopError, money, shopFetch, type Order, type ShopError } from "@/lib/shop";

export default function OrderDetailPage() {
  const { id } = useParams<{ id: string }>();
  const [order, setOrder] = useState<Order | null>(null);
  const [error, setError] = useState<ShopError | null>(null);
  const [note, setNote] = useState<{ name?: string; city?: string } | null>(null);

  useEffect(() => {
    try {
      const raw = sessionStorage.getItem("reflex-shop-last-order");
      if (raw) {
        const parsed = JSON.parse(raw) as { orders?: string[]; name?: string; city?: string };
        if (parsed.orders?.includes(id)) {
          setNote({ name: parsed.name, city: parsed.city });
        }
      }
    } catch {
      // ignore
    }
    shopFetch<Order>(`/orders/${id}`)
      .then(setOrder)
      .catch((err) => {
        setError(isShopError(err) ? err : { status: 500, title: "Shop request failed", detail: String(err) });
      });
  }, [id]);

  if (error) {
    return (
      <div role="alert" className="border border-destructive/40 bg-destructive/10 px-4 py-3">
        <p className="font-heading text-destructive">{error.title}</p>
        <p className="mt-1 font-mono text-xs">{error.detail}</p>
        {!loadToken() ? (
          <p className="mt-2 text-sm">
            <Link href="/shop/orders" className="underline">
              Sign in
            </Link>{" "}
            if this order belongs to your account.
          </p>
        ) : null}
      </div>
    );
  }
  if (!order) {
    return <p className="text-sm text-muted-foreground">Loading order…</p>;
  }

  return (
    <div className="max-w-lg space-y-4 border border-border p-6">
      <p className="text-xs tracking-[0.2em] text-healthy uppercase">Thank you</p>
      <h2 className="font-heading text-3xl">Order confirmed</h2>
      <p className="font-mono text-sm">{order.order_id}</p>
      <p className="text-sm">
        {order.product_id} × {order.qty} · {money(order.amount_cents)} · {order.status}
      </p>
      {order.payment_id ? (
        <p className="text-xs text-muted-foreground">Payment {order.payment_id}</p>
      ) : null}
      {note?.name ? (
        <p className="text-sm text-muted-foreground">
          Delivery note: {note.name}
          {note.city ? `, ${note.city}` : ""}
        </p>
      ) : null}
      <Link href="/shop/orders" className="inline-block text-sm underline">
        All orders
      </Link>
    </div>
  );
}
