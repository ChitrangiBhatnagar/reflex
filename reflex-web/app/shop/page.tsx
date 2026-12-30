"use client";

import Link from "next/link";
import { useCallback, useEffect, useMemo, useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { addToCart } from "@/lib/cart";
import {
  categoryTint,
  isShopError,
  money,
  shopFetch,
  type Product,
  type ShopError,
} from "@/lib/shop";

type StockMap = Record<string, number>;

export default function ShopPage() {
  const [products, setProducts] = useState<Product[]>([]);
  const [stock, setStock] = useState<StockMap>({});
  const [error, setError] = useState<ShopError | null>(null);
  const [loading, setLoading] = useState(true);
  const [q, setQ] = useState("");
  const [category, setCategory] = useState("all");
  const [sort, setSort] = useState<"name" | "price-asc" | "price-desc">("name");
  const [note, setNote] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const params = new URLSearchParams();
      if (q.trim()) params.set("q", q.trim());
      if (category !== "all") params.set("category", category);
      const query = params.toString() ? `?${params.toString()}` : "";
      const [catalog, inventory] = await Promise.all([
        shopFetch<{ products: Product[] }>(`/products${query}`),
        shopFetch<{ stock: StockMap }>("/stock").catch(() => ({ stock: {} })),
      ]);
      setProducts(catalog.products || []);
      setStock(inventory.stock || {});
    } catch (err) {
      setProducts([]);
      setError(isShopError(err) ? err : { status: 500, title: "Catalog is down", detail: String(err) });
    } finally {
      setLoading(false);
    }
  }, [q, category]);

  useEffect(() => {
    void load();
  }, [load]);

  const categories = useMemo(() => {
    const set = new Set(products.map((p) => p.category));
    return ["all", ...Array.from(set).sort()];
  }, [products]);

  const shown = useMemo(() => {
    const copy = [...products];
    copy.sort((a, b) => {
      if (sort === "price-asc") return a.price_cents - b.price_cents;
      if (sort === "price-desc") return b.price_cents - a.price_cents;
      return a.name.localeCompare(b.name);
    });
    return copy;
  }, [products, sort]);

  return (
    <div className="space-y-6">
      <p className="max-w-2xl text-sm text-muted-foreground">
        Catalog, stock, login, checkout, and orders all go through the live gateway. When a mesh
        service breaks, this storefront says so.
      </p>
      {error ? (
        <div role="alert" className="border border-destructive/40 bg-destructive/10 px-4 py-3">
          <p className="font-heading text-lg text-destructive">{error.title}</p>
          <p className="mt-1 font-mono text-xs break-all text-destructive/90">{error.detail}</p>
          <Button className="mt-3" variant="outline" size="sm" onClick={() => void load()}>
            Retry catalog
          </Button>
        </div>
      ) : null}
      {note ? <p className="text-sm text-healthy">{note}</p> : null}
      <div className="flex flex-wrap gap-2">
        <Input
          value={q}
          onChange={(e) => setQ(e.target.value)}
          placeholder="Search products"
          aria-label="Search products"
          className="max-w-xs rounded-md"
        />
        <select
          className="h-9 rounded-md border border-input bg-background px-2 text-sm"
          value={category}
          onChange={(e) => setCategory(e.target.value)}
          aria-label="Category"
        >
          {categories.map((c) => (
            <option key={c} value={c}>
              {c === "all" ? "All categories" : c}
            </option>
          ))}
        </select>
        <select
          className="h-9 rounded-md border border-input bg-background px-2 text-sm"
          value={sort}
          onChange={(e) => setSort(e.target.value as typeof sort)}
          aria-label="Sort"
        >
          <option value="name">Name</option>
          <option value="price-asc">Price: low</option>
          <option value="price-desc">Price: high</option>
        </select>
      </div>
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
        {loading ? <p className="text-sm text-muted-foreground">Loading products from catalog-svc…</p> : null}
        {!loading && !error && shown.length === 0 ? (
          <p className="text-sm text-muted-foreground">No products match that search.</p>
        ) : null}
        {shown.map((product) => {
          const available = stock[product.id];
          return (
            <article key={product.id} className="flex flex-col overflow-hidden border border-border bg-card">
              <Link href={`/shop/${product.id}`} className={`block h-32 bg-gradient-to-br ${categoryTint(product.category)}`} />
              <div className="flex flex-1 flex-col gap-2 p-4">
                <p className="font-mono text-[11px] text-muted-foreground">
                  {product.category} · {product.id}
                </p>
                <Link href={`/shop/${product.id}`} className="font-heading text-xl leading-tight hover:underline">
                  {product.name}
                </Link>
                <p className="line-clamp-2 flex-1 text-sm text-muted-foreground">{product.description}</p>
                <p className="text-xs text-muted-foreground">
                  {available == null ? "Stock unknown" : available > 0 ? `${available} in stock` : "Out of stock"}
                </p>
                <div className="flex items-end justify-between gap-3">
                  <p className="font-heading text-2xl text-primary">{money(product.price_cents)}</p>
                  <Button
                    size="sm"
                    disabled={available === 0}
                    onClick={() => {
                      addToCart(product, 1);
                      setNote(`Added ${product.name}`);
                    }}
                  >
                    Add
                  </Button>
                </div>
              </div>
            </article>
          );
        })}
      </div>
    </div>
  );
}
