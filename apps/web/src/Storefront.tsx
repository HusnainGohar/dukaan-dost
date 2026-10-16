import { useEffect, useState } from "react";
import type { FormEvent } from "react";
import { api, message, money } from "./api";
import type { Policy, ShopCatalogPage, ShopProduct, Store } from "./api";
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
  const selected = product.variants.find((variant) => variant.id === variantId);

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
            checked={variantId === variant.id} onChange={() => setVariantId(variant.id)} />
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
      <p className="shop-notice">Browsing is ready. Cart, COD checkout and order tracking are not enabled yet.
        Prices and availability are checked when you load or refresh this page, not reserved.</p>
    </div>
  </article>;
}

export default function Storefront() {
  const productId = new URLSearchParams(window.location.search).get("product");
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

  useEffect(() => {
    const controller = new AbortController();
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
        : api<ShopCatalogPage>(`/api/shop/products?${params}`, "", options)
          .then((page) => { if (!controller.signal.aborted) setCatalog(page); }),
    ]).then(([nextStore, nextPolicies]) => {
      if (!controller.signal.aborted) { setStore(nextStore); setPolicies(nextPolicies); }
    }).catch((failure: unknown) => {
      if (!controller.signal.aborted) setError(message(failure));
    }).finally(() => {
      if (!controller.signal.aborted) setLoading(false);
    });
    return () => controller.abort();
  }, [productId, query, offset, reload]);

  function search(event: FormEvent) {
    event.preventDefault();
    setQuery(searchInput.trim());
    setOffset(0);
    setReload((value) => value + 1);
  }

  const ready = !loading && !error;

  return <div className="shop">
    <div className="shop-announcement">LOCAL DEMO · Fictional shop &amp; inventory · Browsing only</div>
    <header className="shop-header">
      <a className="shop-brand" href="/shop"><Logo />
        <span>{store?.name ?? "Dukaan Dost"}<small>Your everyday, thoughtfully chosen.</small></span></a>
      <nav aria-label="Shop navigation">
        <a href="/shop">Collection</a><a href="#shop-policies">Shop policies</a>
        <a href="/">Seller workspace</a>
      </nav>
    </header>
    <main className="shop-main">
      {!productId && <section className="shop-hero">
        <div><p className="eyebrow">THE EVERYDAY COLLECTION</p>
          <h1>Find your next<br /><em>everyday favourite.</em></h1>
          <p>Cotton classics, easy layers and a little festive detail.
            Explore the shop, then choose your size and colour.</p>
          <a className="shop-cta" href="#collection">Explore the collection &gt;</a>
        </div>
        <div className="shop-hero-card">
          <span className="tag">A LITTLE LESS GUESSWORK</span>
          <h2>Real catalog.<br />Clear choices.</h2>
          <p>Prices and availability come from the same backend your seller updates.</p>
          <span className="shop-script">Aap ki dukaan ka digital saathi.</span>
        </div>
      </section>}
      <section id="collection" className="shop-collection" aria-label="Shop collection">
        <div className="shop-section-heading">
          <div><p className="eyebrow">STRAIGHT FROM THE SHOP</p>
            {productId ? <a href="/shop">&lt; Back to collection</a> : <h2>Explore the collection</h2>}
          </div>
          <button className="secondary" disabled={loading} onClick={() => setReload((value) => value + 1)}>
            Refresh catalog
          </button>
        </div>
        {!productId && <form className="shop-search" onSubmit={search}>
          <label>Search products<input type="search" maxLength={200} value={searchInput}
            placeholder="Try black kurta or cotton" onChange={(event) => setSearchInput(event.target.value)} /></label>
          <button>Search</button>
        </form>}
        {loading && <p role="status">Loading current shop information...</p>}
        {error && <div className="error panel" role="alert"><h2>Could not load the shop</h2>
          <p>{error}</p><p>If STOREFRONT_DISABLED appears, enable the local storefront on the backend.</p>
          <button onClick={() => setReload((value) => value + 1)}>Retry</button></div>}
        {productId && product && <div hidden={!ready}><ProductDetail key={product.id} product={product} /></div>}
        {ready && !productId && catalog && <>
          <p className="muted" role="status">{catalog.total === 0 ? "No matching products. Try another search." :
            catalog.items.length === 0 ? "No products on this page. Go back to the previous page." :
              `${offset + 1}-${offset + catalog.items.length} of ${catalog.total} products`}</p>
          <div className="shop-grid">
            {catalog.items.map((item) => <a className="shop-product" key={item.id}
              href={`/shop?product=${encodeURIComponent(item.id)}`} aria-label={`View ${item.title}`}>
              <ProductArt category={item.category} />
              <div className="shop-product-copy"><p className="eyebrow">{item.category}</p>
                <h3>{item.title}</h3>
                <p>{item.variants.length ? `From ${money(Math.min(...item.variants.map((variant) => variant.unit_price_minor)))}` :
                  "No variants available"}</p>
                <span className="tag">{item.variants.some((variant) => variant.available) ? "Sizes available" : "Out of stock"}</span>
                <span className="shop-product-action">Choose size &amp; colour &gt;</span>
              </div>
            </a>)}
          </div>
          <div className="shop-pagination">
            <button className="secondary" disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - 9))}>Previous</button>
            <button className="secondary" disabled={offset + catalog.items.length >= catalog.total}
              onClick={() => setOffset(offset + 9)}>Next</button>
          </div>
        </>}
      </section>
      <aside className="shop-assistant-plan">
        <span className="tag">LOCAL CHAT · DEVELOPMENT</span>
        <h2>A shop assistant that speaks your language.</h2>
        <p>Ask about products and policies through the local assistant below.
          Cart, checkout and order tracking are not enabled. Model errors are shown, not replaced by fake replies.</p>
        <Chat />
      </aside>
      <section id="shop-policies" aria-label="Shop policies">
        <p className="eyebrow">GOOD TO KNOW</p><h2>Shop policies</h2>
        {ready ? <div className="shop-policies">
          {policies.map((policy) => <details key={policy.id}><summary>{policy.topic}</summary>
            <p>{policy.content}</p></details>)}
          {policies.length === 0 && <p>No shop policies have been published.</p>}
        </div> : <p className="muted">Policies will appear after shop data loads successfully.</p>}
      </section>
    </main>
    <footer className="shop-footer"><span className="shop-footer-brand"><Logo /><strong>Dukaan Dost</strong></span>
      <span>Local development storefront · No real purchases or customer data</span></footer>
  </div>;
}
