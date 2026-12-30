"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { clearSession, loadToken, saveToken } from "@/lib/cart";
import { isShopError, money, shopFetch, type Order, type ShopError } from "@/lib/shop";

export default function OrdersPage() {
  const [orders, setOrders] = useState<Order[]>([]);
  const [error, setError] = useState<ShopError | null>(null);
  const [username, setUsername] = useState("demo");
  const [password, setPassword] = useState("demo");
  const [signedIn, setSignedIn] = useState(false);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async (token: string) => {
    const data = await shopFetch<{ orders: Order[] }>("/orders", {
      headers: { authorization: `Bearer ${token}` },
    });
    setOrders(data.orders || []);
  }, []);

  useEffect(() => {
    const token = loadToken();
    if (!token) return;
    setSignedIn(true);
    void load(token).catch((err) => {
      setError(isShopError(err) ? err : { status: 500, title: "Shop request failed", detail: String(err) });
    });
  }, [load]);

  async function signIn() {
    setBusy(true);
    setError(null);
    try {
      const data = await shopFetch<{ token?: string; access_token?: string; user_id?: string }>("/login", {
        method: "POST",
        body: JSON.stringify({ username, password }),
      });
      const token = data.token || data.access_token;
      if (!token) {
        throw { status: 401, title: "Sign-in required", detail: "Login did not return a token" } satisfies ShopError;
      }
      saveToken(token, data.user_id);
      setSignedIn(true);
      await load(token);
    } catch (err) {
      setError(isShopError(err) ? err : { status: 500, title: "Shop request failed", detail: String(err) });
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 className="font-heading text-2xl">Orders</h2>
        {signedIn ? (
          <Button
            variant="outline"
            size="sm"
            onClick={() => {
              clearSession();
              setSignedIn(false);
              setOrders([]);
            }}
          >
            Sign out
          </Button>
        ) : null}
      </div>
      {error ? (
        <div role="alert" className="border border-destructive/40 bg-destructive/10 px-4 py-3">
          <p className="font-heading text-destructive">{error.title}</p>
          <p className="mt-1 font-mono text-xs">{error.detail}</p>
        </div>
      ) : null}
      {signedIn ? (
        orders.length === 0 ? (
          <p className="text-sm text-muted-foreground">No orders yet for this auth-svc user.</p>
        ) : (
          <ul className="divide-y divide-border border border-border">
            {orders.map((order) => (
              <li key={order.order_id} className="flex flex-wrap items-center justify-between gap-2 px-4 py-3">
                <Link href={`/shop/orders/${order.order_id}`} className="font-heading hover:underline">
                  {order.order_id}
                </Link>
                <span className="text-sm text-muted-foreground">
                  {order.product_id} × {order.qty} · {money(order.amount_cents)} · {order.status}
                </span>
              </li>
            ))}
          </ul>
        )
      ) : (
        <div className="max-w-sm space-y-3 border border-border p-4">
          <p className="text-sm text-muted-foreground">Sign in through auth-svc to load orders from Redis.</p>
          <Input value={username} onChange={(e) => setUsername(e.target.value)} aria-label="Username" />
          <Input
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            aria-label="Password"
          />
          <Button disabled={busy} onClick={() => void signIn()}>
            {busy ? "Signing in…" : "Sign in"}
          </Button>
        </div>
      )}
    </div>
  );
}
