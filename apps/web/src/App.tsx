import { useCallback, useEffect, useState } from "react";
import type { FormEvent } from "react";
import { ArrowRight, ChevronRight, Package, Plus } from "lucide-react";
import { api, message } from "./api";
import type { CatalogPage, Policy, Store } from "./api";
import ConversationInbox from "./Inbox";
import Logo from "./Logo";
import ProductEditor, { NewProduct, ProductSummary } from "./ProductEditor";

type Page = "Catalog" | "Conversations" | "Orders" | "Store policies";

export default function App() {
  const [token, setToken] = useState("");
  const [tokenInput, setTokenInput] = useState("");
  const [page, setPage] = useState<Page>("Catalog");
  const [store, setStore] = useState<Store | null>(null);
  const [catalog, setCatalog] = useState<CatalogPage | null>(null);
  const [policies, setPolicies] = useState<Policy[]>([]);
  const [query, setQuery] = useState("");
  const [showArchived, setShowArchived] = useState(false);
  const [selectedId, setSelectedId] = useState("");
  const [adding, setAdding] = useState(false);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [reloadKey, setReloadKey] = useState(0);

  const load = useCallback(async (signal?: AbortSignal) => {
    const params = new URLSearchParams({
      q: query, include_archived: String(showArchived), limit: "100",
    });
    const [nextStore, nextCatalog, nextPolicies] = await Promise.all([
      api<Store>("/api/store", token, { signal }),
      api<CatalogPage>(`/api/catalog/products?${params}`, token, { signal }),
      api<Policy[]>("/api/policies", token, { signal }),
    ]);
    setStore(nextStore);
    setCatalog(nextCatalog);
    setPolicies(nextPolicies);
  }, [token, query, showArchived]);

  useEffect(() => {
    if (!token) return;
    const controller = new AbortController();
    setLoading(true);
    setError("");
    void load(controller.signal)
      .catch((error: unknown) => { if (!controller.signal.aborted) setError(message(error)); })
      .finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => controller.abort();
  }, [token, load, reloadKey]);

  function refresh() {
    setReloadKey((value) => value + 1);
  }

  function connect(event: FormEvent) {
    event.preventDefault();
    setToken(tokenInput.trim());
    setTokenInput("");
  }

  function disconnect() {
    setToken("");
    setStore(null);
    setCatalog(null);
    setPolicies([]);
    setSelectedId("");
    setAdding(false);
    setError("");
  }

  const selected = catalog?.items.find((product) => product.id === selectedId);
  const visible = !error && catalog !== null;

  return (
    <div className="workspace">
      <aside className="sidebar">
        <a href="/" className="brand"><Logo />
          <span>Dukaan Dost<small>Seller workspace</small></span></a>
        <div className="store-label">YOUR STORE</div>
        <div className="store-name">{store?.name ?? "Your workspace"}</div>
        <a className="shop-link icon-label" href="/shop">View customer storefront <ArrowRight size={16} aria-hidden="true" /></a>
        <nav aria-label="Main navigation">
          {(["Catalog", "Conversations", "Orders", "Store policies"] satisfies Page[]).map((item) =>
            <button key={item} className={page === item ? "nav-active" : ""}
              aria-current={page === item ? "page" : undefined} onClick={() => setPage(item)}>
              {item}{item === "Catalog" ? <Package size={18} aria-hidden="true" /> : <ChevronRight size={18} aria-hidden="true" />}
            </button>)}
        </nav>
        <div className="sidebar-note"><span className="status-dot" /> Your business, connected
          <p>Manage your collection, keep stock up to date and help customers from one workspace.</p></div>
        <small className="version">DUKAAN DOST / SELLER WORKSPACE</small>
      </aside>

      <main>
        <header className="topbar"><span>{store?.name ?? "Store operations"} / {page}</span>
          <span className="tag warning">Preview workspace</span></header>
        <div className="content">
          <div className="page-heading"><div><p className="eyebrow">A LITTLE LESS BUSYWORK</p>
            <h1>{page}</h1><p className="muted">Your store, with the facts in one place.</p></div>
            {token && <button className="secondary" onClick={disconnect}>Disconnect</button>}
          </div>

          {!token ? (
            <section className="panel connect">
              <span className="tag">Seller access</span>
              <h2>Connect your store</h2>
              <p>Enter your configured store access token to open your workspace.</p>
              <form className="stack" onSubmit={connect}>
                <label>Store access token<input type="password" value={tokenInput}
                  autoComplete="off" required minLength={32}
                  onChange={(event) => setTokenInput(event.target.value)} /></label>
                <button>Connect store</button>
              </form>
              <p className="muted">The token stays in memory and is cleared when you disconnect or reload.</p>
              <details className="workspace-information"><summary>About workspace access</summary>
                <p>This preview uses development-only token access, not production seller authentication.
                  Keep the API and workspace private. Sample store content is for evaluation, not real sales.</p>
              </details>
            </section>
          ) : (
            <>
              {error && <div className="error panel" role="alert"><strong>Could not load store data.</strong>
                <p>{error}</p><button onClick={refresh}>Retry</button></div>}
              {loading && <p role="status">Loading live store data...</p>}
              {page === "Catalog" && (
                <>
                  <section className="stats" aria-label="Catalog overview">
                    <div className="panel"><small>Matching products</small><strong>{visible ? catalog?.total ?? 0 : "--"}</strong></div>
                    <div className="panel"><small>Currency</small><strong>{store?.currency ?? "--"}</strong></div>
                    <div className="panel"><small>Inventory source</small><strong className="small-stat">Store catalog</strong></div>
                  </section>
                  <div className="toolbar">
                    <label className="search">Search catalog<input type="search" value={query}
                      placeholder="Search title, description or SKU"
                      onChange={(event) => setQuery(event.target.value)} /></label>
                    <label className="checkbox"><input type="checkbox" checked={showArchived}
                      onChange={(event) => setShowArchived(event.target.checked)} />Show archived</label>
                    <button className="icon-label" onClick={() => { setAdding(true); setSelectedId(""); }}><Plus size={16} aria-hidden="true" />Add product</button>
                  </div>
                  {visible && catalog && <div className="catalog-layout">
                    <section className="product-list" aria-label="Products">
                      {catalog.items.map((product) => <ProductSummary key={product.id}
                        product={product} selected={selectedId === product.id}
                        onSelect={() => { setSelectedId(product.id); setAdding(false); }} />)}
                      {catalog.total === 0 && <div className="panel empty"><h2>No matching products</h2>
                        <p>Try a different search or add a product.</p></div>}
                      {catalog.total > catalog.items.length && <p className="muted">
                        Showing the first 100 matches. Narrow your search to find more products.</p>}
                    </section>
                    {adding ? <NewProduct token={token} onCreated={(id) => {
                      setQuery(""); setShowArchived(true); setAdding(false); setSelectedId(id);
                      refresh();
                    }} /> : selected ? <ProductEditor key={selected.id}
                      product={selected} token={token} onChange={refresh} /> :
                      <section className="panel empty"><span className="empty-symbol"><Package size={28} aria-hidden="true" /></span>
                        <h2>A clearer view of your catalog</h2><p>Select a product to edit its details,
                          price and stock. Every save goes straight to the backend.</p></section>}
                  </div>}
                </>
              )}
              {visible && page === "Conversations" && <ConversationInbox token={token} />}
              {visible && page === "Orders" && <section className="panel empty">
                <span className="tag warning">Coming soon</span><h2>Your orders, all together</h2>
                <p>Checkout, cash-on-delivery orders and order tracking are not available yet.</p>
                <p>Orders will appear here once ordering is available.</p></section>}
              {visible && page === "Store policies" && <section className="policy-grid">
                {policies.map((policy) => <article className="panel" key={policy.id}>
                  <span className="tag">Revision {policy.version}</span><h2>{policy.topic === "cod" ? "COD" : policy.topic}</h2>
                  <p>{policy.content}</p><details className="workspace-information"><summary>Policy reference</summary>
                    <small className="muted">Source: {policy.id}</small></details>
                </article>)}
                {!policies.length && <p>No policies configured.</p>}
              </section>}
            </>
          )}
        </div>
      </main>
    </div>
  );
}
