export type Product = {
  id: string;
  name: string;
  price_cents: number;
  category: string;
  description?: string;
};

export type Order = {
  order_id: string;
  user_id?: string;
  product_id: string;
  qty: number;
  amount_cents: number;
  payment_id?: string;
  status: string;
};

export type ShopError = {
  status: number;
  title: string;
  detail: string;
};

export function money(cents: number): string {
  return `$${(cents / 100).toFixed(2)}`;
}

export function categoryTint(category: string): string {
  if (category === "apparel") return "from-amber-200 to-stone-300 dark:from-amber-800/50 dark:to-stone-900";
  if (category === "home") return "from-teal-200 to-stone-200 dark:from-teal-800/50 dark:to-stone-900";
  if (category === "merch") return "from-violet-200 to-stone-200 dark:from-violet-800/40 dark:to-stone-900";
  return "from-zinc-200 to-stone-200 dark:from-zinc-700 dark:to-stone-900";
}

function humanError(status: number, body: string): ShopError {
  let detail = body;
  try {
    const parsed = JSON.parse(body) as { detail?: unknown; message?: string };
    if (typeof parsed.detail === "string") detail = parsed.detail;
    else if (parsed.message) detail = parsed.message;
  } catch {
    detail = body.slice(0, 280) || `HTTP ${status}`;
  }
  const lower = detail.toLowerCase();
  if (status >= 500 && (lower.includes("payment") || lower.includes("charge"))) {
    return { status, title: "Payment failed", detail };
  }
  if (status >= 500 && (lower.includes("product") || lower.includes("catalog") || lower.includes("internal"))) {
    return { status, title: "Catalog is down", detail };
  }
  if (status === 401) {
    return { status, title: "Sign-in required", detail };
  }
  if (status === 409) {
    return { status, title: "Out of stock", detail };
  }
  if (status >= 500) {
    return { status, title: "Shop request failed", detail };
  }
  return { status, title: "Could not complete that", detail };
}

export async function shopFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`/shop-api${path}`, {
    cache: "no-store",
    ...init,
    headers: {
      "content-type": "application/json",
      ...(init?.headers || {}),
    },
  });
  const text = await res.text();
  if (!res.ok) {
    throw humanError(res.status, text);
  }
  return (text ? JSON.parse(text) : {}) as T;
}

export function isShopError(err: unknown): err is ShopError {
  return Boolean(err && typeof err === "object" && "title" in err && "status" in err);
}
