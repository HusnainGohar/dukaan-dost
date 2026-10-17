import { useEffect, useRef, useState } from "react";
import type { FormEvent, KeyboardEvent } from "react";
import { ArrowUpRight, Info, LoaderCircle, MessageCircle, MessageSquarePlus, Package, RefreshCw, RotateCcw, Send, ShieldCheck, Sparkles, Truck, X } from "lucide-react";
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
  const [initialized, setInitialized] = useState(false);
  const dialog = useRef<HTMLDialogElement>(null);
  const confirmation = useRef<HTMLDivElement>(null);
  const newChatTrigger = useRef<HTMLButtonElement>(null);
  const [confirmNewChat, setConfirmNewChat] = useState(false);
  const content = useRef<HTMLDivElement>(null);
  const followLatest = useRef(true);
  const autoScrolling = useRef(false);
  const seenMessages = useRef(new Set<string>());
  const [arrivals, setArrivals] = useState(new Set<string>());
  const [token, setToken] = useState("");
  const [view, setView] = useState<ChatView | null>(null);
  const [input, setInput] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [pending, setPending] = useState<Pending | null>(null);

  function receive(data: ChatView, animate = false, requestId?: string) {
    const confirmedInbound = data.turns.find((turn) => turn.request_id === requestId)?.inbound_message_id;
    setArrivals(new Set(animate ? data.messages.filter((item) =>
      !seenMessages.current.has(item.id) && item.id !== confirmedInbound,
    ).map((item) => item.id) : []));
    seenMessages.current = new Set(data.messages.map((item) => item.id));
    setView(data);
  }

  useEffect(() => {
    if (!open) return;
    const modal = dialog.current;
    if (!modal) return;
    const previousOverflow = document.body.style.overflow;
    modal.showModal();
    document.body.style.overflow = "hidden";
    return () => {
      modal.close();
      document.body.style.overflow = previousOverflow;
    };
  }, [open]);

  useEffect(() => {
    if (!confirmNewChat) return;
    confirmation.current?.querySelector("button")?.focus();
    function dismissOutside(event: PointerEvent) {
      if (event.target instanceof Node && !confirmation.current?.contains(event.target)
        && !newChatTrigger.current?.contains(event.target)) setConfirmNewChat(false);
    }
    function dismissEscape(event: globalThis.KeyboardEvent) {
      if (event.key !== "Escape") return;
      event.preventDefault();
      event.stopPropagation();
      setConfirmNewChat(false);
      newChatTrigger.current?.focus();
    }
    document.addEventListener("pointerdown", dismissOutside);
    document.addEventListener("keydown", dismissEscape, true);
    return () => {
      document.removeEventListener("pointerdown", dismissOutside);
      document.removeEventListener("keydown", dismissEscape, true);
    };
  }, [confirmNewChat]);

  useEffect(() => {
    if (!open || !followLatest.current) return;
    const panel = content.current;
    if (!panel) return;
    autoScrolling.current = true;
    panel.scrollTo({
      top: view?.messages.length || pending ? panel.scrollHeight : 0,
      behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "instant" : "smooth",
    });
  }, [open, view, pending, busy, error]);

  useEffect(() => {
    if (!initialized) return;
    const controller = new AbortController();
    setBusy(true);
    setError("");
    void (async () => {
      const status = await api<{ enabled: boolean }>("/api/shop/chat/status", "", { signal: controller.signal });
      if (!status.enabled) throw new Error("CHAT_DISABLED — chat is currently unavailable. Please contact the shop directly.");
      const saved = sessionStorage.getItem(STORAGE);
      if (saved) {
        const data = await api<ChatView>("/api/shop/chat", "", {
          signal: controller.signal, headers: { "X-Chat-Token": saved },
        });
        if (!controller.signal.aborted) { setToken(saved); receive(data); }
      }
    })().catch((failure: unknown) => {
      if (!controller.signal.aborted) setError(message(failure));
    }).finally(() => { if (!controller.signal.aborted) setBusy(false); });
    return () => controller.abort();
  }, [initialized]);

  async function refresh() {
    setError("");
    setBusy(true);
    try {
      const data = await api<ChatView>("/api/shop/chat", "", { headers: { "X-Chat-Token": token } });
      receive(data, true);
    } catch (failure) { setError(message(failure)); }
    finally { setBusy(false); }
  }

  function newChat() {
    try {
      sessionStorage.removeItem(STORAGE);
      seenMessages.current.clear(); setArrivals(new Set()); followLatest.current = true;
      setToken(""); setView(null); setPending(null); setInput(""); setError("");
      setConfirmNewChat(false);
      dialog.current?.querySelector("textarea")?.focus();
    } catch (failure) { setConfirmNewChat(false); setError(message(failure)); }
  }

  async function send(payload: Pending) {
    followLatest.current = true;
    setBusy(true);
    setError("");
    setPending(payload);
    setInput("");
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
      receive(result, true, payload.request_id); setPending(null);
    } catch (failure) {
      setError(message(failure));
    } finally { setBusy(false); }
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    if (!busy && !retry && input.trim()) void send({ request_id: crypto.randomUUID(), text: input.trim() });
  }

  function containFocus(event: KeyboardEvent<HTMLDialogElement>) {
    if (event.key !== "Tab") return;
    const controls = Array.from(event.currentTarget.querySelectorAll<HTMLElement>(
      'button:not(:disabled), a[href], input:not(:disabled), textarea:not(:disabled), summary, [tabindex="0"]',
    )).filter((element) => element.getClientRects().length > 0);
    const first = controls[0], last = controls.at(-1);
    if (event.shiftKey && document.activeElement === first) {
      event.preventDefault();
      last?.focus();
    } else if (!event.shiftKey && document.activeElement === last) {
      event.preventDefault();
      first?.focus();
    }
  }

  const failed = view?.turns.find((turn) => turn.state === "failed" || turn.state === "processing");
  const failedMessage = view?.messages.find((item) => item.id === failed?.inbound_message_id);
  const retry = pending ?? (failed && failedMessage
    ? { request_id: failed.request_id, text: failedMessage.text } : null);
  const isNewChat = initialized && !view?.messages.length && !pending && !busy;
  const pendingIsSaved = pending && view?.turns.some((turn) => turn.request_id === pending.request_id);
  const visibleMessages = (view?.messages ?? []).map((item) => ({
    ...item,
    key: view?.turns.find((turn) => turn.inbound_message_id === item.id)?.request_id ?? item.id,
    arriving: arrivals.has(item.id),
  }));
  if (pending && !pendingIsSaved) visibleMessages.push({
    id: pending.request_id, key: pending.request_id, direction: "inbound",
    author: "customer", text: pending.text, arriving: true,
  });

  function suggest(text: string) {
    setInput(text);
    dialog.current?.querySelector("textarea")?.focus();
  }

  return <section className="shop-chat" aria-label="Dukaan Dost assistant">
    <button className="shop-chat-toggle" aria-expanded={open} aria-controls="shop-chat-panel"
      aria-haspopup="dialog" onClick={() => { followLatest.current = true; setInitialized(true); setOpen(true); }}>
      <Logo /><span>Ask Dukaan Dost</span><MessageCircle size={20} aria-hidden="true" />
    </button>
    <dialog ref={dialog} id="shop-chat-panel" className="shop-chat-panel"
      aria-labelledby="shop-chat-title" aria-describedby="shop-chat-description"
      onKeyDown={containFocus}
      onCancel={(event) => { event.preventDefault(); setOpen(false); }}
      onClick={(event) => { if (event.target === event.currentTarget) setOpen(false); }}>
      <div className="shop-chat-surface">
      <header className="shop-chat-header"><div><h2 id="shop-chat-title">Dukaan Dost</h2><small>Shopping help, a message away</small></div>
        <button className="secondary chat-close" autoFocus aria-label="Close chat"
          onClick={() => setOpen(false)}><X size={20} aria-hidden="true" /></button></header>
      <div className="shop-chat-content" ref={content}
        onWheel={() => { autoScrolling.current = false; }}
        onTouchMove={() => { autoScrolling.current = false; }}
        onPointerDown={() => { autoScrolling.current = false; }}
        onKeyDown={() => { autoScrolling.current = false; }}
        onScrollEnd={() => { autoScrolling.current = false; }}
        onScroll={(event) => {
        const panel = event.currentTarget;
        if (!autoScrolling.current) followLatest.current = panel.scrollHeight - panel.scrollTop - panel.clientHeight < 64;
      }}>
      <p id="shop-chat-description" className="chat-accessible-description">Product, policy and order status assistant. AI can make mistakes. Share only your order number and checkout mobile number for order status.</p>
      {isNewChat && <section className="chat-welcome" aria-label="Welcome to Dukaan Dost">
        <div className="chat-welcome-art"><Logo /><span><Sparkles size={18} aria-hidden="true" /></span></div>
        <span className="chat-welcome-eyebrow">YOUR SHOPPING SIDEKICK</span>
        <h3>Assalam o alaikum!</h3>
        <p>Pasand ka product, sahi size ya shop ki policy?<br />Chaliye, baat karte hain.</p>
        <div className="chat-starters">
          <button type="button" onClick={() => suggest("Black kurta medium mein available hai?")}>
            <Package size={19} aria-hidden="true" /><span><strong>Find your fit</strong><small>Product, price &amp; availability</small></span><ArrowUpRight size={17} aria-hidden="true" />
          </button>
          <button type="button" onClick={() => suggest("Size fit na ho tou exchange policy kya hai?")}>
            <RefreshCw size={19} aria-hidden="true" /><span><strong>Know before you buy</strong><small>Exchange &amp; shop policies</small></span><ArrowUpRight size={17} aria-hidden="true" />
          </button>
          <button type="button" onClick={() => suggest("Mera order kahan hai? Status check kar dein.")}>
            <Truck size={19} aria-hidden="true" /><span><strong>Where is my order?</strong><small>Status with order number &amp; mobile</small></span><ArrowUpRight size={17} aria-hidden="true" />
          </button>
        </div>
        <div className="chat-welcome-note"><ShieldCheck size={16} aria-hidden="true" /><span>Order from your cart with COD.<br />For status, share your order number and checkout mobile.</span></div>
      </section>}
      <details className="chat-information">
        <summary><Info size={14} aria-hidden="true" />Chat information</summary>
        <p>AI can make mistakes; check product details. Chat cannot place or change orders; use the cart and talk to the seller for changes. Order status is shown only when the order number and checkout mobile number match. Do not share your address or other private information.</p>
        <p>This tab stores a private chat access token for up to 24 hours. New chat disconnects this tab; saved messages remain in the seller inbox.</p>
      </details>
      {view && <div className="shop-chat-meta">
        <span>{view.mode === "human" ? "Seller support — automated replies paused; response time is not guaranteed." : "Shopping assistant"}</span>
        <button className="secondary icon-label" disabled={busy} onClick={() => { void refresh(); }}><RefreshCw size={16} aria-hidden="true" />Refresh chat</button>
      </div>}
      <div className="shop-chat-history" aria-live="polite" aria-relevant="additions">
        {visibleMessages.map((item) => <article key={item.key}
          className={`chat-bubble ${item.direction}${item.arriving ? " chat-message-enter" : ""}`}>
          <small>{item.author === "customer" ? "You" : item.author === "seller" ? "Shop seller" : "Dukaan Dost"}</small>
          <p>{item.text}</p>
          {pending?.request_id === item.key && <small className="chat-send-state">{busy ? "In progress" : "Needs retry"}</small>}
        </article>)}
        {view?.truncated && <p>Showing the latest 100 messages.</p>}
        {busy && <div className="chat-activity" role="status">
          <span className="chat-activity-mark" aria-hidden="true">
            {pending && view?.mode !== "human" ? <Sparkles size={18} /> : <RefreshCw size={18} />}
          </span>
          <div><strong>{pending ? view?.mode === "human" ? "Sending your message" : "Dukaan Dost is thinking" : "Updating your chat"}</strong>
            <span className="chat-activity-detail">{pending && view?.mode !== "human" ? "Finding the right words for you" : "This may take a moment"}</span>
            <span className="chat-typing-dots" aria-hidden="true"><i /><i /><i /></span>
          </div>
        </div>}
      </div>
      {view?.turns.filter((turn) => turn.evidence.length).slice(-1).map((turn) =>
        <details className="chat-evidence" key={turn.request_id}><summary>Latest sourced answer</summary>
          <small>{turn.model_name} · {turn.prompt_version}</small>
          <ul>{turn.evidence.map((source) => <li key={source.id}>
            {source.type === "product" ? <a href={`/shop?product=${encodeURIComponent(source.id)}`}>{source.id}</a> :
              source.type === "order" ? `Order ${source.id} · ${source.version} (verified)` : `${source.id} (v${source.version})`}
          </li>)}</ul></details>)}
      {error && <p className="error" role="alert">{error}</p>}
      {failed && <p className="error">{failed.state === "failed"
        ? `A saved reply failed: ${failed.error_code}.`
        : "A saved reply is still processing. A restart may require waiting up to 10 minutes."} Retry or start a new chat.</p>}
      {retry && <button className="secondary icon-label" disabled={busy} onClick={() => { void send(retry); }}><RotateCcw size={16} aria-hidden="true" />Retry same message</button>}
      </div>
      <div className="chat-composer-area">
      {confirmNewChat && <div ref={confirmation} id="chat-reset-popover" className="chat-reset-popover"
        role="dialog" aria-modal="false" aria-labelledby="chat-reset-title"
        aria-describedby="chat-reset-description"
        onBlur={(event) => {
          if (event.relatedTarget instanceof Node && !event.currentTarget.contains(event.relatedTarget)
            && !newChatTrigger.current?.contains(event.relatedTarget)) setConfirmNewChat(false);
        }}>
        <h2 id="chat-reset-title">Start a new chat?</h2>
        <p id="chat-reset-description">Your draft will be cleared and this tab will leave the conversation.
          Saved messages remain in the seller inbox.</p>
        <div className="chat-reset-actions">
          <button type="button" className="secondary" onClick={() => {
            setConfirmNewChat(false); newChatTrigger.current?.focus();
          }}>Keep chatting</button>
          <button type="button" onClick={newChat}>Start new chat</button>
        </div>
      </div>}
      <form className="shop-chat-composer" onSubmit={submit}>
        <div className="shop-chat-input-bar">
          <button ref={newChatTrigger} type="button" className="chat-new" aria-label="New chat" title="New chat"
            aria-haspopup="dialog" aria-expanded={confirmNewChat} aria-controls="chat-reset-popover"
            onClick={() => setConfirmNewChat((value) => !value)} disabled={busy}><MessageSquarePlus size={21} aria-hidden="true" /></button>
          <textarea aria-label="Your message" rows={1} maxLength={1000} required value={input} disabled={busy}
            placeholder="Type a message" onChange={(event) => setInput(event.target.value)} />
        </div>
        <button className={`chat-send${busy && pending ? " is-sending" : ""}`} aria-label="Send message" title="Send message"
          disabled={busy || !input.trim() || retry !== null}>
          <Send className="chat-send-plane" size={21} aria-hidden="true" />
          {busy && pending && <LoaderCircle className="chat-send-loader" size={22} aria-hidden="true" />}
        </button>
      </form>
      </div>
      </div>
    </dialog>
  </section>;
}
