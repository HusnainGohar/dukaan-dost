import { useSyncExternalStore } from "react";
import type { CartItem } from "./api";

const KEY = "dukaan-dost-cart";
const EVENT = "dukaan-dost-cart-change";
export const MAX_QUANTITY = 10;
export const MAX_LINES = 20;

let cached: { raw: string | null; items: CartItem[] } = { raw: null, items: [] };

function parse(raw: string | null): CartItem[] {
  try {
    const value: unknown = JSON.parse(raw ?? "[]");
    if (!Array.isArray(value)) return [];
    const seen = new Set<string>();
    return value.flatMap((entry: unknown) => {
      if (typeof entry !== "object" || entry === null) return [];
      const { variant_id, quantity } = entry as Record<string, unknown>;
      if (typeof variant_id !== "string" || !variant_id || variant_id.length > 64 || seen.has(variant_id)) return [];
      if (typeof quantity !== "number" || !Number.isInteger(quantity)) return [];
      seen.add(variant_id);
      return [{ variant_id, quantity: Math.min(MAX_QUANTITY, Math.max(1, quantity)) }];
    }).slice(0, MAX_LINES);
  } catch {
    return [];
  }
}

function read(): CartItem[] {
  let raw: string | null = null;
  try { raw = window.localStorage.getItem(KEY); } catch { raw = null; }
  if (raw !== cached.raw) cached = { raw, items: parse(raw) };
  return cached.items;
}

function write(items: CartItem[]) {
  // Only variant IDs and quantities are stored; prices and stock always come from the backend.
  try { window.localStorage.setItem(KEY, JSON.stringify(items)); } catch { /* storage unavailable */ }
  window.dispatchEvent(new Event(EVENT));
}

function subscribe(callback: () => void) {
  window.addEventListener(EVENT, callback);
  window.addEventListener("storage", callback);
  return () => {
    window.removeEventListener(EVENT, callback);
    window.removeEventListener("storage", callback);
  };
}

export function useCart() {
  const items = useSyncExternalStore(subscribe, read, () => []);
  return {
    items,
    count: items.reduce((sum, item) => sum + item.quantity, 0),
    add(variantId: string, quantity: number): boolean {
      const current = read();
      const existing = current.find((item) => item.variant_id === variantId);
      if (!existing && current.length >= MAX_LINES) return false;
      write(existing
        ? current.map((item) => item.variant_id === variantId
          ? { ...item, quantity: Math.min(MAX_QUANTITY, item.quantity + quantity) } : item)
        : [...current, { variant_id: variantId, quantity: Math.min(MAX_QUANTITY, quantity) }]);
      return true;
    },
    setQuantity(variantId: string, quantity: number) {
      write(read().map((item) => item.variant_id === variantId
        ? { ...item, quantity: Math.min(MAX_QUANTITY, Math.max(1, quantity)) } : item));
    },
    remove(variantId: string) {
      write(read().filter((item) => item.variant_id !== variantId));
    },
    clear() {
      write([]);
    },
  };
}
