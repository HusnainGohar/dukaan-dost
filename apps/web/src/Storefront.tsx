import { useEffect, useRef, useState } from "react";
import {
  ArrowLeft, ArrowRight, Check, ChevronLeft, ChevronRight, Minus, Plus, RefreshCw, Search,
  ShoppingBag, Truck,
} from "lucide-react";
import { api, message, money } from "./api";
import type { Policy, ShopCatalogPage, ShopProduct, Store } from "./api";
import { MAX_QUANTITY, useCart } from "./cart";
import { CartView, TrackView } from "./Checkout";
import Logo from "./Logo";
import Chat from "./Chat";
import "./storefront.css";

function ProductArt({ category }: { category: string }) {
  return <div className={`shop-art shop-art-${category}`}>
    <svg viewBox="0 0 180 180" aria-hidden="true" focusable="false">
      <circle cx="90" cy="90" r="74" fill="currentColor" opacity=".06" />
      <path d="M64 40 40 57 25 92l25 12 9-19-5 66h72l-5-66 9 19 25-12-15-35-24-17-13 9H77Z"
        fill="currentColor" opacity=".8" />
      <path d="m77 41 13 15 13-15M90 56v35M64 126h52" fill="none"
        stroke="#fff" strokeWidth="3" opacity=".8" />
    </svg>
    <span>Catalog illustration</span>
  </div>;
}

function ProductDetail({ product }: { product: ShopProduct }) {
  const [variantId, setVariantId] = useState("");
  const [quantity, setQuantity] = useState(1);
  const [added, setAdded] = useState<"" | "added" | "full">("");
  const cart = useCart();
  const selected = product.variants.find((variant) => variant.id === variantId);
  const inCart = cart.items.find((item) => item.variant_id === variantId)?.quantity ?? 0;

  function addToCart() {
    if (!selected?.available) return;
    setAdded(cart.add(selected.id, quantity) ? "added" : "full");
  }

  return <article className="shop-detail" aria-label="Product details">
    <ProductArt category={product.category} />
    <div>
      <p className="eyebrow">{product.category}</p>
      <h1>{product.title}</h1>
      <p className="shop-description">{product.description}</p>
      <fieldset className="shop-variants">
        <legend>Choose a size and colour</legend>
        {product.variants.map((variant) => <label key={variant.id}
          className={variantId === variant.id ? "shop-option selected" : "shop-option"}>
          <input type="radio" name="variant" value={variant.id}
            checked={variantId === variant.id} onChange={() => { setVariantId(variant.id); setAdded(""); }} />
          <span><strong>{variant.size} / {variant.color}</strong>
            <small>{money(variant.unit_price_minor)} · {variant.available ? "In stock" : "Out of stock"}</small>
          </span>
        </label>)}
      </fieldset>
      <div className="shop-selection" role="status">
        {selected ? <><strong>{money(selected.unit_price_minor)}</strong>
          <span>{selected.size} / {selected.color} — {selected.available ? "In stock" : "Out of stock"}</span></> :
          <span>Select a variant to see its current price and availability.</span>}
      </div>
      <div className="shop-buy">
        <div className="cart-stepper" role="group" aria-label="Quantity">
          <button type="button" className="secondary" aria-label="Decrease quantity" disabled={quantity <= 1}
            onClick={() => { setQuantity(quantity - 1); setAdded(""); }}><Minus size={16} aria-hidden="true" /></button>
          <span className="cart-stepper-value" aria-live="polite">{quantity}</span>
          <button type="button" className="secondary" aria-label="Increase quantity" disabled={quantity >= MAX_QUANTITY}
            onClick={() => { setQuantity(quantity + 1); setAdded(""); }}><Plus size={16} aria-hidden="true" /></button>
        </div>
        <button type="button" className="shop-add icon-label" disabled={!selected?.available} onClick={addToCart}>
          <ShoppingBag size={18} aria-hidden="true" />{selected && !selected.available ? "Out of stock" : "Add to cart"}</button>
      </div>
      {added === "added" && <p className="shop-added" role="status"><Check size={16} aria-hidden="true" />
        Added to cart{inCart > 0 && ` (${inCart} in cart)`}. <a href="/shop?view=cart">View cart</a></p>}
      {added === "full" && <p className="checkout-notice" role="alert">Your cart can hold up to 20 different items.</p>}
      <p className="shop-notice">Pay cash on delivery. Prices and availability are confirmed again when you place your order.</p>
    </div>
  </article>;
}

export default function Storefront() {
  const params = new URLSearchParams(window.location.search);
  const view = params.get("view");
  const page = view === "cart" || view === "track" ? view : null;
  const productId = page ? null : params.get("product");
  const cart = useCart();
  const [store, setStore] = useState<Store | null>(null);
  const [catalog, setCatalog] = useState<ShopCatalogPage | null>(null);
  const [product, setProduct] = useState<ShopProduct | null>(null);
  const [policies, setPolicies] = useState<Policy[]>([]);
  const [searchInput, setSearchInput] = useState("");
  const [query, setQuery] = useState("");
  const [offset, setOffset] = useState(0);
  const [reload, setReload] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const results = useRef<HTMLDivElement>(null);
  const [loadingHeight, setLoadingHeight] = useState<number>();

  useEffect(() => {
    const nextQuery = searchInput.trim();
    if (nextQuery === query) return;
    const timeout = window.setTimeout(() => {
      setQuery(nextQuery);
      setOffset(0);
    }, 350);
    return () => window.clearTimeout(timeout);
  }, [searchInput, query]);

  useEffect(() => {
    const controller = new AbortController();
    setLoadingHeight(results.current?.getBoundingClientRect().height);
    setLoading(true);
    setError("");
    const options = { signal: controller.signal };
    const params = new URLSearchParams({ q: query, limit: "9", offset: String(offset) });
    void Promise.all([
      api<Store>("/api/shop/store", "", options),
      api<Policy[]>("/api/shop/policies", "", options),
      productId
        ? api<ShopProduct>(`/api/shop/products/${encodeURIComponent(productId)}`, "", options)
          .then((detail) => { if (!controller.signal.aborted) setProduct(detail); })
        : page ? Promise.resolve() : api<ShopCatalogPage>(`/api/shop/products?${params}`, "", options)
          .then((next) => { if (!controller.signal.aborted) setCatalog(next); }),
    ]).then(([nextStore, nextPolicies]) => {
      if (!controller.signal.aborted) { setStore(nextStore); setPolicies(nextPolicies); }
    }).catch((failure: unknown) => {
      if (!controller.signal.aborted) setError(message(failure));
    }).finally(() => {
      if (!controller.signal.aborted) setLoading(false);
    });
    return () => controller.abort();
  }, [productId, page, query, offset, reload]);

  const ready = !loading && !error;

  return <div className="shop">
    <div className="shop-announcement">Thoughtfully chosen. Effortlessly explored.</div>
    <header className="shop-header">
      <a className="shop-brand" href="/shop"><Logo />
        <span>{store?.name ?? "Dukaan Dost"}<small>Your everyday, thoughtfully chosen.</small></span></a>
      <nav aria-label="Shop navigation">
        <a href="/shop">Collection</a><a href="#shop-policies">Shop policies</a>
        <a className="icon-label" href="/shop?view=track"><Truck size={16} aria-hidden="true" />Track order</a>
        <a href="/">Seller workspace</a>
        <a className="shop-cart-link" href="/shop?view=cart" aria-label={`Cart, ${cart.count} ${cart.count === 1 ? "item" : "items"}`}>
          <ShoppingBag size={20} aria-hidden="true" />
          {cart.count > 0 && <span className="shop-cart-badge" key={cart.count} aria-hidden="true">{cart.count}</span>}
        </a>
      </nav>
    </header>
    <main className="shop-main">
      {page === "cart" && <CartView />}
      {page === "track" && <TrackView />}
      {!productId && !page && <section className="shop-hero">
        <div><p className="eyebrow">THE EVERYDAY COLLECTION</p>
          <h1>Find your next<br /><em>everyday favourite.</em></h1>
          <p>Cotton classics, easy layers and a little festive detail.
            Explore the shop, then choose your size and colour.</p>
          <a className="shop-cta icon-label" href="#collection">Explore the collection <ArrowRight size={18} aria-hidden="true" /></a>
        </div>
        <div className="shop-hero-card">
          <span className="tag">A LITTLE LESS GUESSWORK</span>
          <h2>Your style.<br />Clear choices.</h2>
          <p>Explore sizes, colours and current availability, all in one place.</p>
          <span className="shop-script">Aap ki dukaan ka digital saathi.</span>
        </div>
      </section>}
      {!page && <section id="collection" className="shop-collection" aria-label="Shop collection">
        <div className="shop-section-heading">
          <div><p className="eyebrow">STRAIGHT FROM THE SHOP</p>
            {productId ? <a className="icon-label" href="/shop"><ArrowLeft size={18} aria-hidden="true" />Back to collection</a> : <h2>Explore the collection</h2>}
          </div>
          <button className="secondary icon-label" disabled={loading} onClick={() => setReload((value) => value + 1)}>
            <RefreshCw size={16} aria-hidden="true" />Refresh catalog
          </button>
        </div>
        {!productId && <div className="shop-search" role="search" aria-label="Search collection">
          <label htmlFor="shop-product-search">Search products</label>
          <div className="shop-search-field">
            <Search size={20} aria-hidden="true" />
            <input id="shop-product-search" type="search" maxLength={200} value={searchInput}
              placeholder="Search products, styles or colours"
              onChange={(event) => setSearchInput(event.target.value)} />
          </div>
        </div>}
        {loading && <div className="shop-loading" style={{ minHeight: loadingHeight }}>
          <p className="muted" role="status">Loading current shop information...</p>
          {!productId && <div className="shop-grid" aria-hidden="true">
            {Array.from({ length: catalog?.items.length || 9 }, (_, index) =>
              <div className="shop-product-skeleton" key={index}>
                <div className="shop-skeleton-art" /><div className="shop-skeleton-copy"><span /><span /><span /></div>
              </div>)}
          </div>}
        </div>}
        {error && <div className="error panel" role="alert"><h2>Could not load the shop</h2>
          <p>{error}</p><p>Please try again. If the shop is unavailable, contact the seller.</p>
          <button onClick={() => setReload((value) => value + 1)}>Retry</button></div>}
        {productId && product && <div hidden={!ready}><ProductDetail key={product.id} product={product} /></div>}
        {ready && !productId && catalog && <div className="shop-results" ref={results}>
          <p className="muted" role="status">{catalog.total === 0 ? "No matching products. Try another search." :
            catalog.items.length === 0 ? "No products on this page. Go back to the previous page." :
              `${offset + 1}-${offset + catalog.items.length} of ${catalog.total} products`}</p>
          <div className="shop-grid">
            {catalog.items.map((item, index) => <a className="shop-product" key={item.id}
              style={{ animationDelay: `${Math.min(index, 5) * 35}ms` }}
              href={`/shop?product=${encodeURIComponent(item.id)}`} aria-label={`View ${item.title}`}>
              <ProductArt category={item.category} />
              <div className="shop-product-copy"><p className="eyebrow">{item.category}</p>
                <h3>{item.title}</h3>
                <p>{item.variants.length ? `From ${money(Math.min(...item.variants.map((variant) => variant.unit_price_minor)))}` :
                  "No variants available"}</p>
                <span className="tag">{item.variants.some((variant) => variant.available) ? "Sizes available" : "Out of stock"}</span>
                <span className="shop-product-action icon-label">Choose size &amp; colour <ArrowRight size={16} aria-hidden="true" /></span>
              </div>
            </a>)}
          </div>
          <div className="shop-pagination">
            <button className="secondary icon-label" disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - 9))}><ChevronLeft size={16} aria-hidden="true" />Previous</button>
            <button className="secondary icon-label" disabled={offset + catalog.items.length >= catalog.total}
              onClick={() => setOffset(offset + 9)}>Next<ChevronRight size={16} aria-hidden="true" /></button>
          </div>
        </div>}
      </section>}
      {!page && <aside className="shop-assistant-plan">
        <span className="tag">MEET DUKAAN DOST</span>
        <h2>A little help. A better find.</h2>
        <p>Ask about products and policies using the chat button at the bottom of your screen.
          Find the right size, check availability or understand shop policies. When you are ready,
          add items to your cart and pay cash on delivery.</p>
      </aside>}
      <section id="shop-policies" aria-label="Shop policies">
        <p className="eyebrow">GOOD TO KNOW</p><h2>Shop policies</h2>
        {ready ? <div className="shop-policies">
          {policies.map((policy) => <details key={policy.id}><summary>{policy.topic === "cod" ? "COD" : policy.topic}</summary>
            <p>{policy.content}</p></details>)}
          {policies.length === 0 && <p>No shop policies have been published.</p>}
        </div> : <p className="muted">Policies will appear after shop data loads successfully.</p>}
      </section>
    </main>
    <footer className="shop-footer"><span className="shop-footer-brand"><Logo /><strong>Dukaan Dost</strong></span>
      <span>Everyday finds. Thoughtful choices.</span>
      <details className="shop-about"><summary>About this store</summary>
        <p>This preview uses sample products, inventory and policies, not a trading shop.
          Orders are saved by this preview for the seller to review; no courier or payment
          provider is connected. Use test details rather than real personal information.</p>
      </details></footer>
    <Chat />
  </div>;
}
