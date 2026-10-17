import { useCallback, useEffect, useState } from "react";
import { Banknote, MapPin, Phone, RefreshCw, User } from "lucide-react";
import { ORDER_STATUS_LABELS, api, message, money, orderTime } from "./api";
import type { OrderStatus, OrderSummary, SellerOrder } from "./api";

const FILTERS: (OrderStatus | "")[] = ["", "placed", "confirmed", "shipped", "delivered", "cancelled"];
const ACTIONS: Record<OrderStatus, string> = {
  placed: "Mark placed",
  confirmed: "Confirm order",
  shipped: "Mark shipped",
  delivered: "Mark delivered",
  cancelled: "Cancel order",
};

function StatusTag({ status }: { status: OrderStatus }) {
  return <span className={`tag order-status order-status-${status}`}>{ORDER_STATUS_LABELS[status]}</span>;
}

function OrderDetail({ token, orderId, onChange }: {
  token: string; orderId: string; onChange: () => void;
}) {
  const [order, setOrder] = useState<SellerOrder | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [confirmCancel, setConfirmCancel] = useState(false);

  useEffect(() => {
    const controller = new AbortController();
    setError("");
    api<SellerOrder>(`/api/orders/${encodeURIComponent(orderId)}`, token, { signal: controller.signal })
      .then((next) => { if (!controller.signal.aborted) setOrder(next); })
      .catch((failure: unknown) => { if (!controller.signal.aborted) setError(message(failure)); });
    return () => controller.abort();
  }, [orderId, token]);

  async function update(status: OrderStatus) {
    if (!order) return;
    if (status === "cancelled" && !confirmCancel) { setConfirmCancel(true); return; }
    setBusy(true);
    setError("");
    try {
      setOrder(await api<SellerOrder>(`/api/orders/${encodeURIComponent(order.id)}/status`, token, {
        method: "PATCH", body: JSON.stringify({ from_status: order.status, status }),
      }));
      setConfirmCancel(false);
      onChange();
    } catch (failure) {
      setError(message(failure).startsWith("ORDER_STATUS_CHANGED")
        ? "This order was updated elsewhere. Reload it before changing the status."
        : message(failure));
    } finally {
      setBusy(false);
    }
  }

  if (error && !order) return <section className="panel error" role="alert"><p>{error}</p></section>;
  if (!order) return <section className="panel"><p role="status">Loading order...</p></section>;

  return <section className="panel order-detail" aria-label={`Order ${order.order_number}`}>
    <div className="order-detail-head">
      <div><p className="eyebrow">ORDER</p><h2>{order.order_number}</h2>
        <small className="muted">Placed {orderTime(order.created_at)}</small></div>
      <StatusTag status={order.status} />
    </div>
    <div className="order-customer">
      <p><User size={16} aria-hidden="true" /><span>{order.customer_name}</span></p>
      <p><Phone size={16} aria-hidden="true" /><a href={`tel:${order.phone}`}>{order.phone}</a></p>
      <p><MapPin size={16} aria-hidden="true" /><span>{order.address}, {order.city}</span></p>
      {order.notes && <p className="muted">Note: {order.notes}</p>}
    </div>
    <ul className="order-lines">
      {order.items.map((item) => <li key={item.variant_id}>
        <span>{item.title}<small>{item.size} / {item.color} · {money(item.unit_price_minor)} × {item.quantity}</small></span>
        <strong>{money(item.line_total_minor)}</strong></li>)}
    </ul>
    <dl className="order-totals">
      <div><dt>Subtotal</dt><dd>{money(order.subtotal_minor)}</dd></div>
      <div><dt>Delivery</dt><dd>{money(order.delivery_fee_minor)}</dd></div>
      <div><dt className="icon-label"><Banknote size={16} aria-hidden="true" />Collect on delivery</dt><dd><strong>{money(order.total_minor)}</strong></dd></div>
    </dl>
    <ol className="order-history" aria-label="Status history">
      {order.events.map((event, index) => <li key={`${event.status}-${index}`}>
        <StatusTag status={event.status} /><time>{orderTime(event.created_at)}</time></li>)}
    </ol>
    {order.next_statuses.length > 0 && <div className="order-actions">
      {order.next_statuses.filter((status) => status !== "cancelled").map((status) =>
        <button key={status} disabled={busy} onClick={() => void update(status)}>{ACTIONS[status]}</button>)}
      {order.next_statuses.includes("cancelled") && <button className="secondary danger" disabled={busy}
        onClick={() => void update("cancelled")}>{confirmCancel ? "Confirm cancellation" : "Cancel order"}</button>}
    </div>}
    {confirmCancel && <p className="muted" role="status">Cancelling returns the items to stock. Select "Confirm cancellation" to continue.</p>}
    {error && <p className="error" role="alert">{error}</p>}
  </section>;
}

export default function Orders({ token }: { token: string }) {
  const [status, setStatus] = useState<OrderStatus | "">("");
  const [orders, setOrders] = useState<OrderSummary[] | null>(null);
  const [selectedId, setSelectedId] = useState("");
  const [error, setError] = useState("");
  const [reload, setReload] = useState(0);
  const refresh = useCallback(() => setReload((value) => value + 1), []);

  useEffect(() => {
    const controller = new AbortController();
    setError("");
    const params = new URLSearchParams({ limit: "100" });
    if (status) params.set("status", status);
    api<{ items: OrderSummary[] }>(`/api/orders?${params}`, token, { signal: controller.signal })
      .then((page) => { if (!controller.signal.aborted) setOrders(page.items); })
      .catch((failure: unknown) => { if (!controller.signal.aborted) setError(message(failure)); });
    return () => controller.abort();
  }, [token, status, reload]);

  return <>
    <div className="toolbar">
      <label className="search">Order status<select value={status}
        onChange={(event) => setStatus(event.target.value as OrderStatus | "")}>
        {FILTERS.map((value) => <option key={value} value={value}>{value ? ORDER_STATUS_LABELS[value] : "All orders"}</option>)}
      </select></label>
      <button className="secondary icon-label" onClick={refresh}><RefreshCw size={16} aria-hidden="true" />Refresh orders</button>
    </div>
    {error && <div className="error panel" role="alert"><p>{error}</p><button onClick={refresh}>Retry</button></div>}
    {orders && <div className="catalog-layout">
      <section className="product-list" aria-label="Orders">
        {orders.map((order) => <button key={order.id} type="button"
          className={selectedId === order.id ? "order-row selected" : "order-row"}
          aria-pressed={selectedId === order.id} onClick={() => setSelectedId(order.id)}>
          <span className="order-row-head"><strong>{order.order_number}</strong><StatusTag status={order.status} /></span>
          <span className="muted">{order.customer_name} · {order.city}</span>
          <span className="order-row-foot"><span>{order.item_count} {order.item_count === 1 ? "item" : "items"}</span>
            <strong>{money(order.total_minor)}</strong></span>
          <small className="muted">{orderTime(order.created_at)}</small>
        </button>)}
        {orders.length === 0 && <div className="panel empty"><h2>No orders yet</h2>
          <p>{status ? "No orders have this status." : "Cash-on-delivery orders from your storefront will appear here."}</p></div>}
      </section>
      {selectedId ? <OrderDetail key={selectedId} token={token} orderId={selectedId} onChange={refresh} /> :
        <section className="panel empty"><h2>Your orders, all together</h2>
          <p>Select an order to see delivery details, confirm it and update its status.
            Customers see these updates on the Track order page.</p></section>}
    </div>}
  </>;
}
