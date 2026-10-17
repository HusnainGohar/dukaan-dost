import { useEffect, useMemo, useState } from "react";
import type { FormEvent } from "react";
import {
  ArrowLeft, ArrowRight, Banknote, Check, CircleCheck, CircleX, Copy, LoaderCircle, MapPin,
  Minus, Package, PackageCheck, Plus, Search, ShieldCheck, ShoppingBag, Trash, Truck,
} from "lucide-react";
import { ApiError, ORDER_STATUS_LABELS, api, message, money, orderTime } from "./api";
import type { OrderReceipt, OrderStatus, OrderTracking, Quote, QuoteLine } from "./api";
import { MAX_QUANTITY, useCart } from "./cart";

const MOBILE = /^(?:\+92|92|0)3\d{9}$/;
const STEPS: OrderStatus[] = ["placed", "confirmed", "shipped", "delivered"];
const STEP_ICONS = { placed: ShoppingBag, confirmed: PackageCheck, shipped: Truck, delivered: CircleCheck };

function errorCode(failure: unknown): string {
  return failure instanceof ApiError ? failure.code : "";
}

function Stepper({ line, quantity, onChange, onRemove, disabled }: {
  line: QuoteLine; quantity: number; onChange: (quantity: number) => void; onRemove: () => void; disabled: boolean;
}) {
  const label = line.title ? `${line.title} ${line.size} / ${line.color}` : "item";
  return <div className="cart-controls">
    {line.status !== "unavailable" && <div className="cart-stepper" role="group" aria-label={`Quantity for ${label}`}>
      <button type="button" className="secondary" aria-label="Decrease quantity"
        disabled={disabled || quantity <= 1} onClick={() => onChange(quantity - 1)}><Minus size={16} aria-hidden="true" /></button>
      <span className="cart-stepper-value" aria-live="polite">{quantity}</span>
      <button type="button" className="secondary" aria-label="Increase quantity"
        disabled={disabled || quantity >= MAX_QUANTITY} onClick={() => onChange(quantity + 1)}><Plus size={16} aria-hidden="true" /></button>
    </div>}
    <button type="button" className="cart-remove" aria-label={`Remove ${label}`} disabled={disabled}
      onClick={onRemove}><Trash size={16} aria-hidden="true" /><span>Remove</span></button>
  </div>;
}

function Receipt({ receipt }: { receipt: OrderReceipt }) {
  const [copied, setCopied] = useState(false);
  async function copy() {
    try {
      await navigator.clipboard.writeText(receipt.order_number);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1800);
    } catch { setCopied(false); }
  }
  return <section className="checkout-success" aria-labelledby="order-placed-heading">
    <span className="checkout-success-mark"><CircleCheck size={34} aria-hidden="true" /></span>
    <p className="eyebrow">ORDER PLACED</p>
    <h1 id="order-placed-heading">Shukriya! Your order is in.</h1>
    <p>The seller will confirm it before dispatch. Pay <strong>{money(receipt.total_minor)}</strong> in cash when it arrives.</p>
    <div className="checkout-order-number">
      <span>Order number</span>
      <strong data-testid="order-number">{receipt.order_number}</strong>
      <button type="button" className="secondary icon-label" onClick={() => void copy()}>
        {copied ? <Check size={16} aria-hidden="true" /> : <Copy size={16} aria-hidden="true" />}{copied ? "Copied" : "Copy"}
      </button>
    </div>
    <p className="muted">Keep this order number. You will need it with the same phone number to track your order.</p>
    <ul className="checkout-receipt-lines">
      {receipt.items.map((item) => <li key={item.variant_id}>
        <span>{item.title}<small>{item.size} / {item.color} × {item.quantity}</small></span>
        <strong>{money(item.line_total_minor)}</strong></li>)}
    </ul>
    <div className="checkout-actions">
      <a className="shop-button icon-label" href={`/shop?view=track&order=${encodeURIComponent(receipt.order_number)}`}>
        <Truck size={18} aria-hidden="true" />Track this order</a>
      <a className="icon-label" href="/shop">Continue shopping <ArrowRight size={16} aria-hidden="true" /></a>
    </div>
  </section>;
}

interface Details { name: string; phone: string; address: string; city: string; notes: string }
const EMPTY: Details = { name: "", phone: "", address: "", city: "", notes: "" };

export function CartView() {
  const cart = useCart();
  const [quote, setQuote] = useState<Quote | null>(null);
  const [quoting, setQuoting] = useState(false);
  const [quoteError, setQuoteError] = useState("");
  const [reload, setReload] = useState(0);
  const [details, setDetails] = useState<Details>(EMPTY);
  const [accepted, setAccepted] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [notice, setNotice] = useState("");
  const [receipt, setReceipt] = useState<OrderReceipt | null>(null);
  // A retry of the same cart, details and total reuses its request ID so the order is placed once.
  const requestId = useMemo(() => crypto.randomUUID(), [cart.items, details, quote?.total_minor]);

  useEffect(() => {
    if (!cart.items.length) { setQuote(null); return; }
    const controller = new AbortController();
    setQuoting(true);
    setQuoteError("");
    const timeout = window.setTimeout(() => {
      api<Quote>("/api/shop/cart/quote", "", {
        method: "POST", body: JSON.stringify({ items: cart.items }), signal: controller.signal,
      }).then((next) => { if (!controller.signal.aborted) setQuote(next); })
        .catch((failure: unknown) => { if (!controller.signal.aborted) setQuoteError(message(failure)); })
        .finally(() => { if (!controller.signal.aborted) setQuoting(false); });
    }, 200);
    return () => { window.clearTimeout(timeout); controller.abort(); };
  }, [cart.items, reload]);

  const field = (key: keyof Details) => ({
    value: details[key],
    onChange: (event: { target: { value: string } }) => setDetails({ ...details, [key]: event.target.value }),
  });
  const phone = details.phone.replace(/[\s-]/g, "");
  const phoneInvalid = phone.length > 0 && !MOBILE.test(phone);
  const canSubmit = !!quote && quote.orderable && !quoting && accepted && !submitting && !phoneInvalid;

  async function placeOrder(event: FormEvent) {
    event.preventDefault();
    if (!quote || !canSubmit) return;
    setSubmitting(true);
    setNotice("");
    try {
      const result = await api<OrderReceipt>("/api/shop/orders", "", {
        method: "POST",
        body: JSON.stringify({
          request_id: requestId,
          items: cart.items,
          customer: { ...details, phone },
          accepted_total_minor: quote.total_minor,
          accept_cod: true,
        }),
      });
      setReceipt(result);
      cart.clear();
      setDetails(EMPTY);
      setAccepted(false);
      window.scrollTo({ top: 0, behavior: "smooth" });
    } catch (failure) {
      const code = errorCode(failure);
      if (code === "QUOTE_CHANGED") {
        setNotice("Prices or delivery charges changed. Please review the updated total and confirm again.");
        setAccepted(false);
        setReload((value) => value + 1);
      } else if (code === "OUT_OF_STOCK" || code === "ITEM_UNAVAILABLE") {
        setNotice("Some items just sold out or are no longer available. Please review your cart.");
        setAccepted(false);
        setReload((value) => value + 1);
      } else if (code === "INVALID_INPUT") {
        setNotice("Please check your details. Use a Pakistani mobile number such as 0300 1234567.");
      } else {
        setNotice(`We could not place your order. ${message(failure)}`);
      }
    } finally {
      setSubmitting(false);
    }
  }

  if (receipt) return <Receipt receipt={receipt} />;

  if (!cart.items.length) return <section className="cart-empty">
    <span className="cart-empty-mark"><ShoppingBag size={34} aria-hidden="true" /></span>
    <h1>Your cart is empty</h1>
    <p>Choose a size and colour on any product, then add it to your cart.</p>
    <a className="shop-button icon-label" href="/shop">Explore the collection <ArrowRight size={18} aria-hidden="true" /></a>
  </section>;

  const lines = quote?.lines ?? [];
  return <div className="checkout">
    <a className="icon-label checkout-back" href="/shop"><ArrowLeft size={18} aria-hidden="true" />Continue shopping</a>
    <h1>Your cart</h1>
    <div className="checkout-layout">
      <section className="cart-lines" aria-label="Cart items" aria-busy={quoting}>
        {quoteError && <div className="error panel" role="alert"><p>Could not check current prices. {quoteError}</p>
          <button type="button" onClick={() => setReload((value) => value + 1)}>Retry</button></div>}
        {!quote && !quoteError && <p className="muted" role="status">Checking current prices and availability...</p>}
        {lines.map((line) => <article key={line.variant_id}
          className={line.status === "available" ? "cart-line" : "cart-line cart-line-problem"}>
          <span className="cart-line-mark"><Package size={22} aria-hidden="true" /></span>
          <div className="cart-line-copy">
            {line.title ? <>
              <a href={`/shop?product=${encodeURIComponent(line.product_id ?? "")}`}><strong>{line.title}</strong></a>
              <small>{line.size} / {line.color} · {money(line.unit_price_minor ?? 0)} each</small>
            </> : <strong>Item no longer available</strong>}
            {line.status === "insufficient_stock" && <p className="cart-line-warning" role="status">Not enough stock for this quantity. Reduce it or remove the item.</p>}
            {line.status === "unavailable" && <p className="cart-line-warning" role="status">This item can no longer be ordered. Please remove it.</p>}
          </div>
          <Stepper line={line} disabled={submitting}
            quantity={cart.items.find((item) => item.variant_id === line.variant_id)?.quantity ?? line.quantity}
            onChange={(quantity) => cart.setQuantity(line.variant_id, quantity)}
            onRemove={() => cart.remove(line.variant_id)} />
          <strong className="cart-line-total">{line.status === "unavailable" ? "--" : money(line.line_total_minor)}</strong>
        </article>)}
      </section>
      <aside className="checkout-summary" aria-label="Order summary">
        <h2>Order summary</h2>
        {quote ? <dl>
          <div><dt>Subtotal</dt><dd>{money(quote.subtotal_minor)}</dd></div>
          <div><dt>Delivery</dt><dd>{money(quote.delivery_fee_minor)}</dd></div>
          <div className="checkout-total"><dt>Total (COD)</dt><dd data-testid="checkout-total">{money(quote.total_minor)}</dd></div>
        </dl> : <p className="muted">Totals appear once prices are checked.</p>}
        <form className="checkout-form" onSubmit={(event) => void placeOrder(event)}>
          <h3 className="icon-label"><MapPin size={18} aria-hidden="true" />Delivery details</h3>
          <label>Full name<input autoComplete="name" required minLength={2} maxLength={80} {...field("name")} /></label>
          <label>Mobile number<input type="tel" inputMode="tel" autoComplete="tel" required maxLength={20}
            placeholder="03XX XXXXXXX" aria-invalid={phoneInvalid} aria-describedby="checkout-phone-help" {...field("phone")} />
            <small id="checkout-phone-help" className={phoneInvalid ? "checkout-field-error" : "muted"}>
              {phoneInvalid ? "Enter a Pakistani mobile number such as 0300 1234567." : "Used by the seller to confirm delivery and to track your order."}</small></label>
          <label>Address<textarea autoComplete="street-address" required minLength={10} maxLength={300} rows={3} {...field("address")} /></label>
          <label>City<input autoComplete="address-level2" required minLength={2} maxLength={60} {...field("city")} /></label>
          <label>Delivery note <span className="muted">(optional)</span><input maxLength={300} {...field("notes")} /></label>
          <label className="checkout-cod">
            <input type="checkbox" checked={accepted} disabled={!quote?.orderable}
              onChange={(event) => setAccepted(event.target.checked)} />
            <span><Banknote size={18} aria-hidden="true" /> I will pay {quote ? money(quote.total_minor) : "the total"} in cash on delivery.</span>
          </label>
          {notice && <p className="checkout-notice" role="alert">{notice}</p>}
          {quote && !quote.orderable && <p className="checkout-notice" role="status">Update the highlighted items before placing your order.</p>}
          <button className="checkout-submit icon-label" disabled={!canSubmit}>
            {submitting ? <LoaderCircle className="spin" size={18} aria-hidden="true" /> : <ShieldCheck size={18} aria-hidden="true" />}
            {submitting ? "Placing order..." : "Place COD order"}
          </button>
          <p className="muted checkout-fine-print">Prices and stock are confirmed when you place the order. The seller confirms each order before dispatch.</p>
        </form>
      </aside>
    </div>
  </div>;
}

function Timeline({ order }: { order: OrderTracking }) {
  const reached = new Map(order.events.map((event) => [event.status, event.created_at]));
  if (order.status === "cancelled") {
    const when = reached.get("cancelled");
    return <div className="track-cancelled" role="status"><CircleX size={22} aria-hidden="true" />
      <span><strong>Order cancelled</strong>{when && <small>{orderTime(when)}</small>}</span></div>;
  }
  const current = STEPS.indexOf(order.status);
  return <ol className="track-steps" aria-label="Order progress">
    {STEPS.map((step, index) => {
      const Icon = STEP_ICONS[step as keyof typeof STEP_ICONS];
      const when = reached.get(step);
      const state = index < current ? "done" : index === current ? "current" : "upcoming";
      return <li key={step} className={`track-step ${state}`} aria-current={state === "current" ? "step" : undefined}>
        <span className="track-step-mark"><Icon size={18} aria-hidden="true" /></span>
        <span><strong>{ORDER_STATUS_LABELS[step]}</strong><small>{when ? orderTime(when) : "Pending"}</small></span>
      </li>;
    })}
  </ol>;
}

export function TrackView() {
  const initial = new URLSearchParams(window.location.search).get("order") ?? "";
  const [orderNumber, setOrderNumber] = useState(initial.slice(0, 20));
  const [phoneInput, setPhoneInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [order, setOrder] = useState<OrderTracking | null>(null);
  const phone = phoneInput.replace(/[\s-]/g, "");
  const phoneInvalid = phone.length > 0 && !MOBILE.test(phone);

  async function track(event: FormEvent) {
    event.preventDefault();
    if (phoneInvalid) return;
    setLoading(true);
    setError("");
    try {
      setOrder(await api<OrderTracking>("/api/shop/orders/track", "", {
        method: "POST", body: JSON.stringify({ order_number: orderNumber.trim(), phone }),
      }));
    } catch (failure) {
      setOrder(null);
      const code = errorCode(failure);
      setError(code === "ORDER_NOT_FOUND" || code === "INVALID_INPUT"
        ? "We could not find an order with that order number and mobile number. Check both and try again."
        : code === "TRACKING_RATE_LIMITED"
          ? "Too many unsuccessful attempts. Please wait 15 minutes and try again."
          : `Tracking is unavailable right now. ${message(failure)}`);
    } finally {
      setLoading(false);
    }
  }

  return <div className="track">
    <a className="icon-label checkout-back" href="/shop"><ArrowLeft size={18} aria-hidden="true" />Back to shop</a>
    <div className="track-layout">
      <section className="track-form-panel">
        <span className="cart-empty-mark"><Truck size={30} aria-hidden="true" /></span>
        <h1>Track your order</h1>
        <p className="muted">Enter your order number and the mobile number used at checkout.</p>
        <form className="checkout-form" onSubmit={(event) => void track(event)}>
          <label>Order number<input required maxLength={20} placeholder="DD-XXXXXXXX" autoCapitalize="characters"
            value={orderNumber} onChange={(event) => setOrderNumber(event.target.value)} /></label>
          <label>Mobile number<input type="tel" inputMode="tel" autoComplete="tel" required maxLength={20}
            placeholder="03XX XXXXXXX" aria-invalid={phoneInvalid} value={phoneInput}
            onChange={(event) => setPhoneInput(event.target.value)} />
            {phoneInvalid && <small className="checkout-field-error">Enter a Pakistani mobile number such as 0300 1234567.</small>}</label>
          {error && <p className="checkout-notice" role="alert">{error}</p>}
          <button className="checkout-submit icon-label" disabled={loading || phoneInvalid}>
            {loading ? <LoaderCircle className="spin" size={18} aria-hidden="true" /> : <Search size={18} aria-hidden="true" />}
            {loading ? "Checking..." : "Track order"}</button>
        </form>
      </section>
      {order && <section className="track-result" aria-label="Order status">
        <div className="track-result-head">
          <div><p className="eyebrow">ORDER {order.order_number}</p>
            <h2>{ORDER_STATUS_LABELS[order.status]}</h2>
            <small className="muted">Placed {orderTime(order.created_at)} · Delivery to {order.city}</small></div>
          <span className="tag">COD</span>
        </div>
        <Timeline order={order} />
        <p className="track-source"><ShieldCheck size={16} aria-hidden="true" />Status updates come from the seller. This is not live courier tracking.</p>
        <ul className="checkout-receipt-lines">
          {order.items.map((item) => <li key={item.variant_id}>
            <span>{item.title}<small>{item.size} / {item.color} × {item.quantity}</small></span>
            <strong>{money(item.line_total_minor)}</strong></li>)}
        </ul>
        <dl className="track-totals">
          <div><dt>Subtotal</dt><dd>{money(order.subtotal_minor)}</dd></div>
          <div><dt>Delivery</dt><dd>{money(order.delivery_fee_minor)}</dd></div>
          <div className="checkout-total"><dt>Cash on delivery</dt><dd>{money(order.total_minor)}</dd></div>
        </dl>
      </section>}
    </div>
  </div>;
}
