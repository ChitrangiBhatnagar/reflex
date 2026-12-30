"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { addToCart } from "@/lib/cart";
import {
  categoryTint,
  isShopError,
  money,
  shopFetch,
  type Product,
  type ShopError,
} from "@/lib/shop";

export default function ProductPage() {
  const { id } = useParams<{ id: string }>();
  const [product, setProduct] = useState<Product | null>(null);
  const [available, setAvailable] = useState<number | null>(null);
  const [qty, setQty] = useState(1);
  const [error, setError] = useState<ShopError | null>(null);
  const [note, setNote] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    async function load() {
      setError(null);
      try {
        const item = await shopFetch<Product>(`/products/${id}`);
        const stock = await shopFetch<{ available: number }>(`/stock/${id}`).catch(() => null);
        if (cancelled) return;
        setProduct(item);
        setAvailable(stock?.available ?? null);
      } catch (err) {
        if (!cancelled) {
          setError(isShopError(err) ? err : { status: 500, title: "Catalog is down", detail: String(err) });
        }
      }
    }
    void load();
    return () => {
      cancelled = true;
    };
  }, [id]);

  if (error) {
    return (
      <div role="alert" className="border border-destructive/40 bg-destructive/10 px-4 py-3">
        <p className="font-heading text-lg text-destructive">{error.title}</p>
        <p className="mt-1 font-mono text-xs">{error.detail}</p>
        <Link href="/shop" className="mt-3 inline-block text-sm underline">
          Back to catalog
        </Link>
      </div>
    );
  }
  if (!product) {
    return <p className="text-sm text-muted-foreground">Loading product…</p>;
  }

  return (
    <div className="grid gap-8 lg:grid-cols-[minmax(0,1.1fr)_minmax(0,0.9fr)]">
      <div className={`min-h-72 bg-gradient-to-br ${categoryTint(product.category)}`} />
      <div className="space-y-4">
        <p className="font-mono text-xs text-muted-foreground">
          {product.category} · {product.id}
        </p>
        <h2 className="font-heading text-4xl tracking-tight">{product.name}</h2>
        <p className="text-sm text-muted-foreground">{product.description}</p>
        <p className="font-heading text-3xl text-primary">{money(product.price_cents)}</p>
        <p className="text-sm text-muted-foreground">
          {available == null ? "Stock unknown" : available > 0 ? `${available} in stock via inventory-svc` : "Out of stock"}
        </p>
        <div className="flex items-center gap-3">
          <label className="text-sm" htmlFor="qty">
            Qty
          </label>
          <input
            id="qty"
            type="number"
            min={1}
            max={available ?? 99}
            value={qty}
            onChange={(e) => setQty(Math.max(1, Number(e.target.value) || 1))}
            className="h-9 w-20 rounded-md border border-input bg-background px-2"
          />
        </div>
        <Button
          disabled={available === 0}
          onClick={() => {
            addToCart(product, qty);
            setNote(`Added ${qty} × ${product.name} to cart`);
          }}
        >
          Add to cart
        </Button>
        {note ? <p className="text-sm text-healthy">{note}</p> : null}
        <p>
          <Link href="/shop/cart" className="text-sm underline">
            Go to cart
          </Link>
        </p>
      </div>
    </div>
  );
}
