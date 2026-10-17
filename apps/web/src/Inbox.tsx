import { useCallback, useEffect, useState } from "react";
import { api, message } from "./api";
import type { Conversation, Evidence, Inbox, InboxMessage } from "./api";

const SOURCE_LABELS: Record<string, string> = { product: "Product", policy: "Policy", order: "Order" };

function sourceText(source: Evidence): string {
  const label = SOURCE_LABELS[source.type] ?? source.type;
  if (source.type === "product") return `${label}: ${source.id} (live catalog)`;
  if (source.type === "order") return `${label}: ${source.id} · ${source.version} (number + mobile verified)`;
  return `${label}: ${source.id} (v${source.version})`;
}

function AiSources({ ai }: { ai: NonNullable<InboxMessage["ai"]> }) {
  return <details className="inbox-ai">
    <summary>AI reply · {ai.evidence.length ? `${ai.evidence.length} source${ai.evidence.length > 1 ? "s" : ""}` : "no sources"}</summary>
    {ai.evidence.length ? <ul>{ai.evidence.map((source) =>
      <li key={`${source.type}:${source.id}`}>{sourceText(source)}</li>)}</ul>
      : <p>Fixed reply (clarification, handover or order details request); no store data used.</p>}
    <small>{ai.model_name} · {ai.prompt_version}</small>
  </details>;
}

function WebReply({ token, conversationId, onChange }: {
  token: string; conversationId: string; onChange: () => void;
}) {
  const [text, setText] = useState("");
  const [pending, setPending] = useState<{ text: string; request_id: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  return <form className="stack" onSubmit={(event) => {
    event.preventDefault();
    const payload = pending ?? { text: text.trim(), request_id: crypto.randomUUID() };
    setPending(payload); setBusy(true); setError("");
    void api(`/api/conversations/${conversationId}/reply`, token, {
      method: "POST", body: JSON.stringify(payload),
    }).then(() => { setText(""); setPending(null); onChange(); })
      .catch((failure: unknown) => setError(message(failure)))
      .finally(() => setBusy(false));
  }}>
    <label>Reply to website customer<textarea required maxLength={2000} value={text}
      disabled={busy || pending !== null} onChange={(event) => setText(event.target.value)} /></label>
    <button disabled={busy || !text.trim()}>{pending ? "Retry seller reply" : "Send seller reply"}</button>
    {error && <p className="error" role="alert">{error}</p>}
  </form>;
}

function Recovery({ item, token, onChange }: {
  item: InboxMessage; token: string; onChange: () => void;
}) {
  const [acknowledged, setAcknowledged] = useState(false);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  if (!["failed", "blocked", "uncertain"].includes(item.processing_state ?? "")) return null;
  const uncertain = item.processing_state === "uncertain";

  async function action(kind: "retry" | "close") {
    setError("");
    setBusy(true);
    try {
      await api(`/api/whatsapp/jobs/${item.job_id}/action`, token, {
        method: "POST",
        body: JSON.stringify({ action: kind, acknowledge_unknown_outcome: acknowledged }),
      });
      onChange();
    } catch (error) {
      setError(message(error));
    } finally {
      setBusy(false);
    }
  }
  return (
    <div className="job-recovery">
      {uncertain && <>
        <p>The provider may already have accepted this reply. It will not be resent automatically.</p>
        <label className="checkbox"><input type="checkbox" checked={acknowledged}
          onChange={(event) => setAcknowledged(event.target.checked)} />
          I understand the delivery outcome is unknown</label>
      </>}
      {item.processing_state === "failed" && <button className="secondary" disabled={busy}
        onClick={() => { void action("retry"); }}>Retry failed job</button>}
      <button className="secondary" disabled={busy || (uncertain && !acknowledged)}
        onClick={() => { void action("close"); }}>Close job without resending</button>
      {error && <p className="error" role="alert">{error}</p>}
    </div>
  );
}

export default function ConversationInbox({ token }: { token: string }) {
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [selected, setSelected] = useState("");
  const [inbox, setInbox] = useState<Inbox | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [refreshKey, setRefreshKey] = useState(0);
  const refresh = useCallback(() => setRefreshKey((value) => value + 1), []);

  useEffect(() => {
    const controller = new AbortController();
    setError("");
    setBusy(true);
    void (async () => {
      const items = await api<Conversation[]>("/api/conversations", token, { signal: controller.signal });
      const detail = selected
        ? await api<Inbox>(`/api/conversations/${selected}`, token, { signal: controller.signal })
        : null;
      if (!controller.signal.aborted) {
        setConversations(items);
        setInbox(detail);
      }
    })().catch((error: unknown) => {
      if (!controller.signal.aborted) setError(message(error));
    }).finally(() => { if (!controller.signal.aborted) setBusy(false); });
    return () => controller.abort();
  }, [token, selected, refreshKey]);

  async function changeMode() {
    if (!inbox) return;
    setBusy(true);
    setError("");
    try {
      await api(`/api/conversations/${inbox.conversation.id}/mode`, token, {
        method: "PATCH",
        body: JSON.stringify({ mode: inbox.conversation.mode === "human" ? "bot" : "human" }),
      });
      refresh();
    } catch (error) {
      setError(message(error));
      setBusy(false);
    }
  }

  const recoveryAnchors = new Map<number, string>();
  for (const item of inbox?.messages ?? []) {
    if (item.job_id !== null && (!recoveryAnchors.has(item.job_id) || item.direction === "inbound")) {
      recoveryAnchors.set(item.job_id, item.id);
    }
  }

  return (
    <section aria-label="Customer inbox">
      <div className="panel inbox-intro">
        <div className="section-heading"><h2>Customer inbox</h2>
          <button className="secondary" onClick={refresh} disabled={busy}>Refresh inbox</button></div>
        <p className="muted">Help customers and keep the conversation going.
          Refresh to see new messages and delivery updates.</p>
        <details className="workspace-information"><summary>Channel information</summary>
          <p>Website chat uses an experimental AI assistant. WhatsApp is not connected to that assistant;
            basic-mode replies are connection tests only. Phone delivery remains blocked by the provider.</p>
        </details>
        {busy && <p role="status">Loading inbox...</p>}
        {error && <p className="error" role="alert">{error}</p>}
      </div>
      {!busy && !error && conversations.length === 0 && <div className="panel empty">
        <h3>No conversations yet</h3>
        <p>Customer messages will appear here when they start a chat from your storefront.</p>
      </div>}
      {!error && conversations.length > 0 && <div className="catalog-layout">
        <div className="product-list">
          {conversations.map((conversation) => <button key={conversation.id}
            className={`product-card ${selected === conversation.id ? "selected" : ""}`}
            onClick={() => { setInbox(null); setSelected(conversation.id); }}
            aria-pressed={selected === conversation.id}>
            <span className="product-copy"><strong>{conversation.channel === "web" ? "Website" : "WhatsApp"} / {conversation.id.slice(0, 8)}</strong>
              <small>{conversation.state}</small></span>
            <span className={`tag ${conversation.mode === "human" ? "warning" : ""}`}>
              {conversation.mode === "human" ? "Human support" : "Bot mode"}</span>
          </button>)}
        </div>
        {inbox ? <section className="panel" aria-label="Conversation detail">
          <div className="section-heading"><h2>Conversation</h2>
            <button className="secondary" disabled={busy} onClick={() => { void changeMode(); }}>
              {inbox.conversation.mode === "human" ? "Resume bot" : "Take over"}
            </button></div>
          <p className="muted">Mode: {inbox.conversation.mode}. Resuming does not automatically retry
            failed or blocked work. Close or recover those jobs explicitly.</p>
          {inbox.truncated && <p className="tag warning">Showing the latest 100 messages</p>}
          <div className="inbox-messages">
            {inbox.messages.map((item) => <article key={item.id}
              className={`inbox-message ${item.direction === "outbound" ? "outbound" : ""}`}>
              <small>{item.direction} / {item.message_type}</small>
              <p>{item.text}</p>
              <time dateTime={item.received_at}>{item.received_at}</time>
              <div className="inbox-status">
                {item.processing_state && <span className="tag">{item.processing_state}</span>}
                {item.delivery_state && <span className="tag">Delivery: {item.delivery_state}</span>}
                {item.attempts > 0 && <small>{item.attempts} send attempt(s)</small>}
              </div>
              {item.error_code && <p className="error">{item.error_code}</p>}
              {item.ai && <AiSources ai={item.ai} />}
              {item.job_id !== null && recoveryAnchors.get(item.job_id) === item.id &&
                <Recovery item={item} token={token} onChange={refresh} />}
            </article>)}
          </div>
          {inbox.conversation.channel === "web" && inbox.conversation.mode === "human" &&
            <WebReply key={inbox.conversation.id} token={token}
              conversationId={inbox.conversation.id} onChange={refresh} />}
        </section> : <section className="panel empty"><h2>Select a conversation</h2>
          <p>Inspect messages, delivery outcomes and recoverable processing failures.</p></section>}
      </div>}
    </section>
  );
}
