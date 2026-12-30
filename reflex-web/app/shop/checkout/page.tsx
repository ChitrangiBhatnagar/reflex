"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import {
  cartTotal,
  clearCart,
  loadCart,
  loadToken,
  saveToken,
  type CartLine,
} from "@/lib/cart";
import { isShopError, money, shopFetch, type ShopError } from "@/lib/shop";

export default function CheckoutPage() {
  const router = useRouter();
  const [cart, setCart] = useState<CartLine[]>([]);
  const [username, setUsername] = useState("demo");
  const [password, setPassword] = useState("demo");
  const [name, setName] = useState("Demo Buyer");
  const [city, setCity] = useState("Local mesh");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<ShopError | null>(null);
  const [signedIn, setSignedIn] = useState(false);

  useEffect(() => {
    setCart(loadCart());
    setSignedIn(Boolean(loadToken()));
  }, []);

  async function placeOrder() {
    setBusy(true);
    setError(null);
    try {
      let auth = loadToken();
      if (!auth) {
        const data = await shopFetch<{ access_token?: string; token?: string; user_id?: string }>(
          "/login",
          { method: "POST", body: JSON.stringify({ username, password }) },
        );
        auth = data.access_token || data.token || null;
        if (!auth) {
          throw { status: 401, title: "Sign-in required", detail: "Login did not return a token" } satisfies ShopError;
        }
        saveToken(auth, data.user_id);
        setSignedIn(true);
      }
      const orders: string[] = [];
      for (const line of cart) {
        const order = await shopFetch<{ order_id: string }>("/orders", {
          method: "POST",
          headers: { authorization: `Bearer ${auth}` },
          body: JSON.stringify({ product_id: line.product.id, qty: line.qty }),
        });
        orders.push(order.order_id);
      }
      sessionStorage.setItem(
        "reflex-shop-last-order",
        JSON.stringify({ orders, name, city, total: cartTotal(cart) }),
      );
      clearCart();
      router.push(orders[0] ? `/shop/orders/${orders[0]}` : "/shop/orders");
    } catch (err) {
      setError(isShopError(err) ? err : { status: 500, title: "Shop request failed", detail: String(err) });
    } finally {
      setBusy(false);
    }
  }

  if (cart.length === 0) {
    return (
      <p className="text-sm text-muted-foreground">
        Cart is empty. <Link href="/shop" className="underline">Return to catalog</Link>.
      </p>
    );
  }

  return (
    <div className="grid gap-8 lg:grid-cols-[minmax(0,1fr)_18rem]">
      <div className="space-y-6">
        <h2 className="font-heading text-2xl">Checkout</h2>
        {error ? (
          <div role="alert" className="border border-destructive/40 bg-destructive/10 px-4 py-3">
            <p className="font-heading text-destructive">{error.title}</p>
            <p className="mt-1 font-mono text-xs">{error.detail}</p>
          </div>
        ) : null}
        <section className="space-y-3 border border-border p-4">
          <h3 className="font-heading text-lg">Account</h3>
          <p className="text-xs text-muted-foreground">
            {signedIn
              ? "Using the token already stored from auth-svc."
              : "Posts to auth-svc as demo / demo unless you change it."}
          </p>
          {signedIn ? null : (
            <div className="grid gap-3 sm:grid-cols-2">
              <Input value={username} onChange={(e) => setUsername(e.target.value)} aria-label="Username" />
              <Input
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                aria-label="Password"
              />
            </div>
          )}
        </section>
        <section className="space-y-3 border border-border p-4">
          <h3 className="font-heading text-lg">Delivery note</h3>
          <p className="text-xs text-muted-foreground">
            Shown on the confirmation screen only. The mesh does not persist an address.
          </p>
          <Input value={name} onChange={(e) => setName(e.target.value)} aria-label="Name" />
          <Input value={city} onChange={(e) => setCity(e.target.value)} aria-label="City" />
        </section>
        <section className="border border-border p-4">
          <h3 className="font-heading text-lg">Payment</h3>
          <p className="mt-2 text-sm text-muted-foreground">
            Charged through payments-svc when you place the order. No card number is collected.
          </p>
        </section>
      </div>
      <aside className="h-fit border border-border bg-card p-5">
        <h3 className="font-heading text-lg">Order summary</h3>
        <ul className="mt-3 space-y-2 text-sm">
          {cart.map((line) => (
            <li key={line.product.id} className="flex justify-between gap-2">
              <span>
                {line.product.name} × {line.qty}
              </span>
              <span className="font-mono">{money(line.product.price_cents * line.qty)}</span>
            </li>
          ))}
        </ul>
        <p className="mt-4 flex justify-between font-heading text-lg">
          <span>Total</span>
          <span>{money(cartTotal(cart))}</span>
        </p>
        <Button className="mt-4 w-full" disabled={busy} onClick={() => void placeOrder()}>
          {busy ? "Charging…" : "Place order"}
        </Button>
      </aside>
    </div>
  );
}
