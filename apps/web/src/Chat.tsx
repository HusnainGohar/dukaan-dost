import { useEffect, useState } from "react";
import type { FormEvent } from "react";
import { api, message } from "./api";
import Logo from "./Logo";

interface ChatMessage { id: string; direction: string; text: string; author: "customer" | "assistant" | "seller" }
interface Turn {
  request_id: string; inbound_message_id: string; state: string; error_code: string | null;
  evidence: { type: string; id: string; version: string }[];
  model_name: string; prompt_version: string;
}
interface ChatView {
  conversation_id: string; mode: string; messages: ChatMessage[]; turns: Turn[];
  truncated: boolean; model: string; prompt_version: string;
}
interface Pending { request_id: string; text: string }
const STORAGE = "dukaan-dost-chat-session";

export default function Chat() {
  const [open, setOpen] = useState(false);
  const [token, setToken] = useState("");
  const [view, setView] = useState<ChatView | null>(null);
  const [input, setInput] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [pending, setPending] = useState<Pending | null>(null);

  useEffect(() => {
    if (!open) return;
    const controller = new AbortController();
    setBusy(true);
    setError("");
    void (async () => {
      const status = await api<{ enabled: boolean }>("/api/shop/chat/status", "", { signal: controller.signal });
      if (!status.enabled) throw new Error("CHAT_DISABLED — local chat has not been enabled on the backend.");
      const saved = sessionStorage.getItem(STORAGE);
      if (saved) {
        const data = await api<ChatView>("/api/shop/chat", "", {
          signal: controller.signal, headers: { "X-Chat-Token": saved },
        });
        if (!controller.signal.aborted) { setToken(saved); setView(data); }
      }
    })().catch((failure: unknown) => {
      if (!controller.signal.aborted) setError(message(failure));
    }).finally(() => { if (!controller.signal.aborted) setBusy(false); });
    return () => controller.abort();
  }, [open]);

  async function refresh() {
    setError("");
    setBusy(true);
    try {
      const data = await api<ChatView>("/api/shop/chat", "", { headers: { "X-Chat-Token": token } });
      setView(data);
    } catch (failure) { setError(message(failure)); }
    finally { setBusy(false); }
  }

  function newChat() {
    try {
      sessionStorage.removeItem(STORAGE);
      setToken(""); setView(null); setPending(null); setInput(""); setError("");
    } catch (failure) { setError(message(failure)); }
  }

  async function send(payload: Pending) {
    setBusy(true);
    setError("");
    setPending(payload);
    try {
      let active = token;
      if (!active) {
        const started = await api<{ token: string }>("/api/shop/chat/sessions", "", { method: "POST" });
        active = started.token;
        sessionStorage.setItem(STORAGE, active);
        setToken(active);
      }
      const result = await api<ChatView>("/api/shop/chat/messages", "", {
        method: "POST", headers: { "X-Chat-Token": active }, body: JSON.stringify(payload),
      });
      setView(result); setInput(""); setPending(null);
    } catch (failure) {
      setError(message(failure));
    } finally { setBusy(false); }
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    if (input.trim()) void send({ request_id: crypto.randomUUID(), text: input.trim() });
  }

  const failed = view?.turns.find((turn) => turn.state === "failed" || turn.state === "processing");
  const failedMessage = view?.messages.find((item) => item.id === failed?.inbound_message_id);
  const retry = pending ?? (failed && failedMessage
    ? { request_id: failed.request_id, text: failedMessage.text } : null);

  return <section className="shop-chat" aria-label="Dukaan Dost assistant">
    <button className="shop-chat-toggle" aria-expanded={open} aria-controls="shop-chat-panel"
      onClick={() => setOpen((value) => !value)}>
      <Logo />{open ? "Close chat" : "Ask Dukaan Dost"}
    </button>
    {open && <div id="shop-chat-panel" className="shop-chat-panel">
      <header><div><h2>Your shop companion</h2><small>Local AI · Roman Urdu welcome</small></div>
        <button className="secondary" onClick={newChat} disabled={busy}>New chat</button></header>
      <p className="shop-chat-notice">Ask about products and policies. AI can make mistakes; check product details.
        Orders, checkout and parcel tracking are not enabled. Do not share private information.</p>
      <p className="shop-chat-notice">This tab stores a private chat access token for up to 24 hours.
        New chat disconnects this tab; saved messages remain in the seller inbox.</p>
      {view && <div className="shop-chat-meta">
        <span>{view.mode === "human" ? "Human mode — bot paused; seller response time is not guaranteed." : `Model: ${view.model}`}</span>
        <button className="secondary" disabled={busy} onClick={() => { void refresh(); }}>Refresh chat</button>
      </div>}
      <div className="shop-chat-history" aria-live="polite" aria-relevant="additions">
        {!view?.messages.length && <p>Assalam o alaikum! Product ka naam ya policy ke baare mein poochhein.</p>}
        {view?.messages.map((item) => <article key={item.id} className={`chat-bubble ${item.direction}`}>
          <small>{item.author === "customer" ? "You" : item.author === "seller" ? "Shop seller" : "Dukaan Dost"}</small>
          <p>{item.text}</p>
        </article>)}
        {view?.truncated && <p>Showing the latest 100 messages.</p>}
      </div>
      {view?.turns.filter((turn) => turn.evidence.length).slice(-1).map((turn) =>
        <details className="chat-evidence" key={turn.request_id}><summary>Latest sourced answer</summary>
          <small>{turn.model_name} · {turn.prompt_version}</small>
          <ul>{turn.evidence.map((source) => <li key={source.id}>
            {source.type === "product" ? <a href={`/shop?product=${encodeURIComponent(source.id)}`}>{source.id}</a> :
              `${source.id} (v${source.version})`}
          </li>)}</ul></details>)}
      {error && <p className="error" role="alert">{error}</p>}
      {failed && <p className="error">{failed.state === "failed"
        ? `A saved reply failed: ${failed.error_code}.`
        : "A saved reply is still processing. A restart may require waiting up to 10 minutes."} Retry or start a new chat.</p>}
      {busy && <p role="status">Working locally... the first response may take a while.</p>}
      {retry && <button className="secondary" disabled={busy} onClick={() => { void send(retry); }}>Retry same message</button>}
      <form onSubmit={submit}>
        <label>Your message<textarea maxLength={1000} required value={input} disabled={busy}
          placeholder="Black kurta medium mein hai?" onChange={(event) => setInput(event.target.value)} /></label>
        <button disabled={busy || !input.trim() || retry !== null}>Send message</button>
      </form>
    </div>}
  </section>;
}
