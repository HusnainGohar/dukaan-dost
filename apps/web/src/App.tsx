import { useCallback, useEffect, useState } from "react";
import type { FormEvent } from "react";
import { api, message } from "./api";
import type { CatalogPage, Conversation, Policy, Store } from "./api";
import ProductEditor, { NewProduct, ProductSummary } from "./ProductEditor";

type Page = "Catalog" | "Conversations" | "Orders" | "Store policies";

export default function App() {
  const [token, setToken] = useState("");
  const [tokenInput, setTokenInput] = useState("");
  const [page, setPage] = useState<Page>("Catalog");
  const [store, setStore] = useState<Store | null>(null);
  const [catalog, setCatalog] = useState<CatalogPage | null>(null);
  const [policies, setPolicies] = useState<Policy[]>([]);
  const [conversations, setConversations] = useState<Conversation[]>([]);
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
    const [nextStore, nextCatalog, nextPolicies, nextConversations] = await Promise.all([
      api<Store>("/api/store", token, { signal }),
      api<CatalogPage>(`/api/catalog/products?${params}`, token, { signal }),
      api<Policy[]>("/api/policies", token, { signal }),
      api<Conversation[]>("/api/conversations", token, { signal }),
    ]);
    setStore(nextStore);
    setCatalog(nextCatalog);
    setPolicies(nextPolicies);
    setConversations(nextConversations);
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
    setConversations([]);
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
        <a href="/" className="brand"><span className="brand-mark">dd</span>
          <span>Dukaan Dost<small>Seller workspace</small></span></a>
        <div className="store-label">YOUR STORE</div>
        <div className="store-name">{store?.name ?? "Development workspace"}</div>
        <nav aria-label="Main navigation">
          {(["Catalog", "Conversations", "Orders", "Store policies"] satisfies Page[]).map((item) =>
            <button key={item} className={page === item ? "nav-active" : ""}
              aria-current={page === item ? "page" : undefined} onClick={() => setPage(item)}>
              {item}<span aria-hidden="true">{item === "Catalog" ? "+" : ">"}</span>
            </button>)}
        </nav>
        <div className="sidebar-note"><span className="status-dot" /> WhatsApp first
          <p>Channel setup pending. Live messaging arrives in Version 0.1.</p></div>
        <small className="version">VERSION 0.0 / FOUNDATION</small>
      </aside>

      <main>
        <header className="topbar"><span>{store?.name ?? "Store operations"} / {page}</span>
          <span className="tag warning">Local development only</span></header>
        <div className="content">
          <div className="page-heading"><div><p className="eyebrow">A LITTLE LESS BUSYWORK</p>
            <h1>{page}</h1><p className="muted">Your store, with the facts in one place.</p></div>
            {token && <button className="secondary" onClick={disconnect}>Disconnect</button>}
          </div>

          {!token ? (
            <section className="panel connect">
              <span className="tag">Private demo access</span>
              <h2>Connect your local store</h2>
              <p>Use the development admin token configured on your API. This is not production seller authentication.</p>
              <form className="stack" onSubmit={connect}>
                <label>Development admin token<input type="password" value={tokenInput}
                  autoComplete="off" required minLength={32}
                  onChange={(event) => setTokenInput(event.target.value)} /></label>
                <button>Connect store</button>
              </form>
              <p className="muted">The token stays in memory and is cleared when you disconnect or reload.</p>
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
                    <div className="panel"><small>Source of truth</small><strong className="small-stat">Live catalog API</strong></div>
                  </section>
                  <div className="toolbar">
                    <label className="search">Search catalog<input type="search" value={query}
                      placeholder="Search title, description or SKU"
                      onChange={(event) => setQuery(event.target.value)} /></label>
                    <label className="checkbox"><input type="checkbox" checked={showArchived}
                      onChange={(event) => setShowArchived(event.target.checked)} />Show archived</label>
                    <button onClick={() => { setAdding(true); setSelectedId(""); }}>Add product</button>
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
                      <section className="panel empty"><span className="empty-symbol">+</span>
                        <h2>A clearer view of your catalog</h2><p>Select a product to edit its details,
                          price and stock. Every save goes straight to the backend.</p></section>}
                  </div>}
                </>
              )}
              {visible && page === "Conversations" && <section className="panel">
                <div className="section-heading"><h2>Customer inbox</h2><span className="tag warning">Channel not connected</span></div>
                {conversations.length ? conversations.map((conversation) =>
                  <p key={conversation.id}>{conversation.channel} / {conversation.mode} / {conversation.state}</p>)
                  : <div className="empty"><h3>No conversations yet</h3>
                    <p>This view reads the real API. No sample chats are presented as live messages.</p>
                    <p>WhatsApp intake, evidence and replies are planned for Version 0.1.</p></div>}
              </section>}
              {visible && page === "Orders" && <section className="panel empty">
                <span className="tag warning">Planned / Version 0.2</span><h2>Orders, when you are ready</h2>
                <p>COD carts, quotes and explicit confirmation are not enabled in this version.</p>
                <p>No orders or sales figures have been fabricated.</p></section>}
              {visible && page === "Store policies" && <section className="policy-grid">
                {policies.map((policy) => <article className="panel" key={policy.id}>
                  <span className="tag">Demo / v{policy.version}</span><h2>{policy.topic}</h2>
                  <p>{policy.content}</p><small className="muted">Source: {policy.id}</small>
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
