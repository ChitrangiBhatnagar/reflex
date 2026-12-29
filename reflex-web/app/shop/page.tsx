"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { Button } from "@/components/ui/button";
import { isShopError, money, shopFetch, type Product, type ShopError } from "@/lib/shop";

type CartLine = { product: Product; qty: number };

const TOKEN_KEY = "reflex-shop-token";

function categoryTint(category: string): string {
  if (category === "apparel") return "from-amber-700/40 to-stone-900";
  if (category === "home") return "from-teal-800/50 to-stone-900";
  if (category === "merch") return "from-violet-800/40 to-stone-900";
  return "from-zinc-700 to-stone-900";
}

export default function ShopPage() {
  const [products, setProducts] = useState<Product[]>([]);
  const [cart, setCart] = useState<CartLine[]>([]);
  const [error, setError] = useState<ShopError | null>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [receipt, setReceipt] = useState<string | null>(null);
  const [token, setToken] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await shopFetch<{ products: Product[] }>("/products");
      setProducts(data.products || []);
    } catch (err) {
      setProducts([]);
      setError(isShopError(err) ? err : { status: 500, title: "Catalog is down", detail: String(err) });
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    setToken(sessionStorage.getItem(TOKEN_KEY));
    void load();
  }, [load]);

  const total = useMemo(
    () => cart.reduce((sum, line) => sum + line.product.price_cents * line.qty, 0),
    [cart],
  );

  function add(product: Product) {
    setReceipt(null);
    setCart((prev) => {
      const hit = prev.find((line) => line.product.id === product.id);
      if (!hit) return [...prev, { product, qty: 1 }];
      return prev.map((line) =>
        line.product.id === product.id ? { ...line, qty: line.qty + 1 } : line,
      );
    });
  }

  async function ensureToken(): Promise<string> {
    if (token) return token;
    const data = await shopFetch<{ access_token?: string; token?: string }>("/login", {
      method: "POST",
      body: JSON.stringify({ username: "demo", password: "demo" }),
    });
    const next = data.access_token || data.token;
    if (!next) {
      throw { status: 401, title: "Sign-in required", detail: "Login did not return a token" } satisfies ShopError;
    }
    sessionStorage.setItem(TOKEN_KEY, next);
    setToken(next);
    return next;
  }

  async function checkout() {
    setBusy(true);
    setError(null);
    setReceipt(null);
    try {
      const auth = await ensureToken();
      const orders: string[] = [];
      for (const line of cart) {
        const order = await shopFetch<{ order_id: string; status: string }>("/orders", {
          method: "POST",
          headers: { authorization: `Bearer ${auth}` },
          body: JSON.stringify({ product_id: line.product.id, qty: line.qty }),
        });
        orders.push(order.order_id);
      }
      setCart([]);
      setReceipt(`Order confirmed: ${orders.join(", ")}`);
    } catch (err) {
      setError(isShopError(err) ? err : { status: 500, title: "Shop request failed", detail: String(err) });
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="mx-auto grid max-w-6xl gap-8 lg:grid-cols-[1fr_20rem]">
      <div>
        <p className="font-heading text-xs tracking-[0.25em] text-primary uppercase">Live mesh storefront</p>
        <h1 className="font-heading mt-2 text-4xl tracking-tight">Counter</h1>
        <p className="mt-2 max-w-xl text-sm text-muted-foreground">
          Products and checkout hit the real gateway, catalog, orders, payments, and inventory.
          When a service breaks, this page says so.
        </p>
        {error ? (
          <div
            role="alert"
            className="mt-6 border border-destructive/40 bg-destructive/10 px-4 py-3"
          >
            <p className="font-heading text-lg text-destructive">{error.title}</p>
            <p className="mt-1 font-mono text-xs break-all text-destructive/90">{error.detail}</p>
            <Button className="mt-3" variant="outline" size="sm" onClick={() => void load()}>
              Retry catalog
            </Button>
          </div>
        ) : null}
        {receipt ? (
          <p className="mt-4 border border-healthy/40 bg-healthy/10 px-4 py-3 text-sm text-healthy">{receipt}</p>
        ) : null}
        <div className="mt-8 grid gap-4 sm:grid-cols-2">
          {loading ? <p className="text-sm text-muted-foreground">Loading products from catalog-svc…</p> : null}
          {!loading && !error && products.length === 0 ? (
            <p className="text-sm text-muted-foreground">Catalog returned no products.</p>
          ) : null}
          {products.map((product) => (
            <article key={product.id} className="overflow-hidden border border-border bg-card">
              <div className={`h-28 bg-gradient-to-br ${categoryTint(product.category)}`} />
              <div className="space-y-3 p-4">
                <p className="font-mono text-[11px] text-muted-foreground">{product.id}</p>
                <h2 className="font-heading text-xl leading-tight">{product.name}</h2>
                <div className="flex items-end justify-between gap-3">
                  <p className="font-heading text-2xl text-primary">{money(product.price_cents)}</p>
                  <Button size="sm" onClick={() => add(product)}>
                    Add
                  </Button>
                </div>
              </div>
            </article>
          ))}
        </div>
      </div>
      <aside className="h-fit border border-border bg-card p-5">
        <h2 className="font-heading text-lg">Cart</h2>
        {cart.length === 0 ? (
          <p className="mt-3 text-sm text-muted-foreground">Empty. Add a mug or a hoodie.</p>
        ) : (
          <ul className="mt-4 space-y-3">
            {cart.map((line) => (
              <li key={line.product.id} className="flex justify-between gap-2 text-sm">
                <span>
                  {line.product.name} × {line.qty}
                </span>
                <span className="font-mono">{money(line.product.price_cents * line.qty)}</span>
              </li>
            ))}
          </ul>
        )}
        <p className="mt-6 flex justify-between font-heading text-lg">
          <span>Total</span>
          <span>{money(total)}</span>
        </p>
        <Button className="mt-4 w-full" disabled={cart.length === 0 || busy} onClick={() => void checkout()}>
          {busy ? "Charging…" : "Checkout"}
        </Button>
        <p className="mt-3 text-xs text-muted-foreground">Signs in as demo / demo against auth-svc, then POST /api/orders.</p>
      </aside>
    </div>
  );
}
