export interface Variant {
  id: string;
  product_id: string;
  sku: string;
  size: string;
  color: string;
  unit_price_minor: number;
  stock: number;
}

export interface Product {
  id: string;
  title: string;
  description: string;
  category: string;
  active: boolean;
  variants: Variant[];
}

export interface Store {
  id: string;
  name: string;
  currency: string;
}

export interface Policy {
  id: string;
  topic: string;
  content: string;
  version: number;
}

export interface Conversation {
  id: string;
  channel: string;
  mode: string;
  state: string;
}

export interface InboxMessage {
  id: string;
  direction: string;
  message_type: string;
  text: string;
  received_at: string;
  provider_message_id: string | null;
  job_id: number | null;
  processing_state: string | null;
  delivery_state: string | null;
  error_code: string | null;
  attempts: number;
  ai: { model_name: string; prompt_version: string; evidence: Evidence[] } | null;
}

export interface Evidence { type: string; id: string; version: string }

export interface Inbox {
  conversation: Conversation;
  messages: InboxMessage[];
  truncated: boolean;
}

export interface CatalogPage {
  items: Product[];
  total: number;
  limit: number;
  offset: number;
}

export interface ShopVariant {
  id: string;
  size: string;
  color: string;
  unit_price_minor: number;
  available: boolean;
}

export interface ShopProduct {
  id: string;
  title: string;
  description: string;
  category: string;
  variants: ShopVariant[];
}

export interface ShopCatalogPage {
  items: ShopProduct[];
  total: number;
  limit: number;
  offset: number;
}

interface Envelope<T> {
  status: "success" | "error";
  data: T | null;
  error_code: string | null;
  request_id: string;
}

export class ApiError extends Error {
  constructor(public readonly code: string, requestId: string) {
    super(`${code} (request ${requestId})`);
  }
}

export interface CartItem {
  variant_id: string;
  quantity: number;
}

export interface QuoteLine {
  variant_id: string;
  product_id: string | null;
  title: string | null;
  size: string | null;
  color: string | null;
  unit_price_minor: number | null;
  quantity: number;
  line_total_minor: number;
  status: "available" | "insufficient_stock" | "unavailable";
}

export interface Quote {
  lines: QuoteLine[];
  subtotal_minor: number;
  delivery_fee_minor: number;
  total_minor: number;
  orderable: boolean;
  payment_method: "cod";
}

export type OrderStatus = "placed" | "confirmed" | "shipped" | "delivered" | "cancelled";

export interface OrderItem {
  variant_id: string;
  product_id: string;
  title: string;
  size: string;
  color: string;
  unit_price_minor: number;
  quantity: number;
  line_total_minor: number;
}

export interface OrderReceipt {
  order_number: string;
  status: OrderStatus;
  payment_method: "cod";
  items: OrderItem[];
  subtotal_minor: number;
  delivery_fee_minor: number;
  total_minor: number;
  created_at: number;
}

export interface OrderTracking extends OrderReceipt {
  city: string;
  events: { status: OrderStatus; created_at: number }[];
  tracking_source: "seller_updates";
}

export interface SellerOrder extends OrderTracking {
  id: string;
  customer_name: string;
  phone: string;
  address: string;
  notes: string;
  updated_at: number;
  next_statuses: OrderStatus[];
}

export interface OrderSummary {
  id: string;
  order_number: string;
  status: OrderStatus;
  customer_name: string;
  city: string;
  item_count: number;
  total_minor: number;
  created_at: number;
  updated_at: number;
}

export const ORDER_STATUS_LABELS: Record<OrderStatus, string> = {
  placed: "Placed",
  confirmed: "Confirmed",
  shipped: "Shipped",
  delivered: "Delivered",
  cancelled: "Cancelled",
};

export function orderTime(epochSeconds: number): string {
  return new Intl.DateTimeFormat("en-PK", { dateStyle: "medium", timeStyle: "short" })
    .format(new Date(epochSeconds * 1000));
}

export async function api<T>(
  path: string, token: string = "", options: RequestInit = {},
): Promise<T> {
  const headers = new Headers(options.headers);
  if (token) headers.set("Authorization", `Bearer ${token}`);
  if (options.body) headers.set("Content-Type", "application/json");
  const response = await fetch(path, { ...options, headers });
  if (!response.headers.get("content-type")?.includes("application/json")) {
    throw new Error(`API returned HTTP ${response.status}. Check that the backend is running.`);
  }
  const result: Envelope<T> = await response.json();
  if (!response.ok || result.status !== "success" || result.data === null) {
    throw new ApiError(result.error_code ?? "INVALID_RESPONSE", result.request_id ?? "unknown");
  }
  return result.data;
}

export function message(error: unknown): string {
  return error instanceof Error ? error.message : "An unexpected error occurred.";
}

export function money(minor: number): string {
  return new Intl.NumberFormat("en-PK", {
    style: "currency", currency: "PKR", minimumFractionDigits: 2, maximumFractionDigits: 2,
  }).format(minor / 100);
}

export function priceToMinor(value: string): number {
  if (!/^\d{1,8}(\.\d{1,2})?$/.test(value)) {
    throw new Error("Enter a nonnegative price with at most two decimal places.");
  }
  const [whole, fraction = ""] = value.split(".");
  const minor = Number(whole) * 100 + Number(fraction.padEnd(2, "0"));
  if (minor > 2_000_000_000) throw new Error("Price exceeds the supported maximum.");
  return minor;
}

export function stockValue(value: string): number {
  if (!/^\d{1,7}$/.test(value) || Number(value) > 1_000_000) {
    throw new Error("Stock must be a whole number between 0 and 1000000.");
  }
  return Number(value);
}
