import type { Product } from "@/lib/shop";

export type CartLine = { product: Product; qty: number };

const CART_KEY = "reflex-shop-cart";
const TOKEN_KEY = "reflex-shop-token";
const USER_KEY = "reflex-shop-user";

export function loadCart(): CartLine[] {
  if (typeof window === "undefined") return [];
  try {
    const raw = sessionStorage.getItem(CART_KEY);
    const parsed = raw ? (JSON.parse(raw) as CartLine[]) : [];
    return Array.isArray(parsed) ? parsed : [];
  } catch {
    return [];
  }
}

export function saveCart(lines: CartLine[]): void {
  sessionStorage.setItem(CART_KEY, JSON.stringify(lines));
  window.dispatchEvent(new Event("reflex-cart"));
}

export function addToCart(product: Product, qty = 1): CartLine[] {
  const prev = loadCart();
  const hit = prev.find((line) => line.product.id === product.id);
  const next = hit
    ? prev.map((line) =>
        line.product.id === product.id ? { ...line, qty: line.qty + qty } : line,
      )
    : [...prev, { product, qty }];
  saveCart(next);
  return next;
}

export function setCartQty(productId: string, qty: number): CartLine[] {
  const next =
    qty <= 0
      ? loadCart().filter((line) => line.product.id !== productId)
      : loadCart().map((line) => (line.product.id === productId ? { ...line, qty } : line));
  saveCart(next);
  return next;
}

export function clearCart(): void {
  saveCart([]);
}

export function cartCount(lines: CartLine[]): number {
  return lines.reduce((sum, line) => sum + line.qty, 0);
}

export function cartTotal(lines: CartLine[]): number {
  return lines.reduce((sum, line) => sum + line.product.price_cents * line.qty, 0);
}

export function loadToken(): string | null {
  if (typeof window === "undefined") return null;
  return sessionStorage.getItem(TOKEN_KEY);
}

export function saveToken(token: string, userId?: string): void {
  sessionStorage.setItem(TOKEN_KEY, token);
  if (userId) sessionStorage.setItem(USER_KEY, userId);
}

export function clearSession(): void {
  sessionStorage.removeItem(TOKEN_KEY);
  sessionStorage.removeItem(USER_KEY);
}

export function loadUserId(): string | null {
  if (typeof window === "undefined") return null;
  return sessionStorage.getItem(USER_KEY);
}

export { TOKEN_KEY };
