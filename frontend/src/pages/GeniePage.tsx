import { useEffect, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { FoodImage } from "../art/FoodImage";
import { OrderCard, PreviewCard } from "../components/Cards";
import RichText from "../components/RichText";
import ToolTrace from "../components/ToolTrace";
import { Icon } from "../components/ui";
import { api, streamChat } from "../lib/api";
import { allergenLabel, DIET_LABEL, rupees } from "../lib/format";
import { useSession } from "../lib/session";
import type { ChatEvent, Order, Preview, ToolCallEvent } from "../lib/types";
import { listen, speak, speechInputSupported, speechOutputSupported, stopSpeaking } from "../lib/voice";

interface Msg {
  id: number;
  role: "user" | "assistant" | "system";
  text: string;
  tools: ToolCallEvent[];
  preview?: Preview;
  orderId?: string;
  order?: Order;
  awaiting?: string | null;
  meta?: string;
  pending?: boolean;
}

const CONV_KEY = "twiggy.conversation";
let nextId = 1;

const storage = {
  get: () => {
    try {
      return localStorage.getItem(CONV_KEY);
    } catch {
      return null;
    }
  },
  set: (v: string | null) => {
    try {
      if (v) localStorage.setItem(CONV_KEY, v);
      else localStorage.removeItem(CONV_KEY);
    } catch {
      /* ignore */
    }
  },
};

function metaOf(e: Extract<ChatEvent, { type: "done" }>) {
  return `${e.metrics.mode === "llm" ? "AI planner" : "rules planner"} · ${e.metrics.tool_calls} tool calls · ${(e.metrics.latency_ms / 1000).toFixed(1)}s`;
}

function msgFromEvents(role: Msg["role"], text: string, events: ChatEvent[]): Msg {
  const m: Msg = { id: nextId++, role, text, tools: [] };
  for (const e of events) {
    if (e.type === "tool_call") m.tools.push(e);
    else if (e.type === "preview") m.preview = e.preview;
    else if (e.type === "order") {
      m.orderId = e.order.order_id;
      m.order = e.order;
    } else if (e.type === "done") {
      m.awaiting = e.awaiting;
      m.meta = metaOf(e);
    }
  }
  return m;
}

const STATUS_TEXT: Record<string, string> = {
  ACCEPTED: "The restaurant accepted your order.",
  PREPARING: "Your food is being prepared.",
  OUT_FOR_DELIVERY: "Your order is out for delivery.",
  DELIVERED: "Delivered. Enjoy your meal!",
  CANCELLED: "The order was cancelled.",
};

const STARTERS = [
  "Order something spicy under 300 that arrives in 30 minutes",
  "Chicken biryani for two",
  "A light Jain lunch",
  "Kuch teekha chahiye 300 ke andar",
  "A dessert under 150",
  "Where is my order?",
];

export default function GeniePage() {
  const session = useSession();
  const { profile, cart, orders } = session;
  const [params, setParams] = useSearchParams();
  const [messages, setMessages] = useState<Msg[]>([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [conversationId, setConversationId] = useState<string | null>(storage.get);
  const [prompts, setPrompts] = useState<string[]>([]);
  const [listening, setListening] = useState(false);
  const [voiceLang, setVoiceLang] = useState<"en-IN" | "hi-IN">("en-IN");
  const [speakReplies, setSpeakReplies] = useState(false);
  const stopListening = useRef<() => void>(() => {});
  const seenStatus = useRef<Record<string, string>>({});
  const list = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);
  const started = useRef(false);

  useEffect(() => {
    api<{ prompts: string[] }>("/api/suggestions")
      .then((s) => setPrompts(s.prompts))
      .catch(() => {});
  }, []);

  useEffect(() => {
    if (started.current) return;
    started.current = true;
    const initial = params.get("q");
    if (initial) {
      setParams({}, { replace: true });
      setMessages([]);
      storage.set(null);
      setConversationId(null);
      send(initial, null);
      return;
    }
    if (!conversationId) return;
    api<{ messages: { role: "user" | "assistant"; content: string; events: ChatEvent[] }[] }>(`/api/chat/${conversationId}`)
      .then((h) => {
        const restored = h.messages.map((m) => msgFromEvents(m.role, m.content, m.events ?? []));
        for (const m of restored) if (m.order) seenStatus.current[m.order.order_id] = m.order.status;
        setMessages(restored);
      })
      .catch(() => {
        setConversationId(null);
        storage.set(null);
      });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    const ours = new Set(messages.filter((m) => m.orderId).map((m) => m.orderId!));
    const notes: Msg[] = [];
    for (const order of Object.values(orders)) {
      if (!ours.has(order.order_id)) continue;
      const prev = seenStatus.current[order.order_id];
      if (prev && prev !== order.status && STATUS_TEXT[order.status]) {
        notes.push({ id: nextId++, role: "system", text: STATUS_TEXT[order.status], tools: [] });
      }
      seenStatus.current[order.order_id] = order.status;
    }
    if (notes.length) setMessages((m) => [...m, ...notes]);
  }, [orders, messages]);

  useEffect(() => {
    const el = list.current;
    if (el) el.scrollTo({ top: el.scrollHeight, behavior: "smooth" });
  }, [messages]);

  function patchLast(fn: (m: Msg) => Msg) {
    setMessages((all) => {
      const copy = [...all];
      copy[copy.length - 1] = fn(copy[copy.length - 1]);
      return copy;
    });
  }

  async function send(text: string, convOverride?: string | null) {
    const message = text.trim();
    if (!message || busy) return;
    stopSpeaking();
    setInput("");
    setBusy(true);
    setMessages((m) => [...m, { id: nextId++, role: "user", text: message, tools: [] }, { id: nextId++, role: "assistant", text: "", tools: [], pending: true }]);
    let finalText = "";
    try {
      for await (const e of streamChat(message, convOverride === undefined ? conversationId : convOverride)) {
        if (e.type === "conversation") {
          setConversationId(e.conversation_id);
          storage.set(e.conversation_id);
        } else if (e.type === "text") {
          finalText += e.delta;
          patchLast((m) => ({ ...m, text: m.text + e.delta }));
        } else if (e.type === "tool_call") {
          patchLast((m) => ({ ...m, tools: [...m.tools, e] }));
        } else if (e.type === "preview") {
          patchLast((m) => ({ ...m, preview: e.preview }));
        } else if (e.type === "order") {
          seenStatus.current[e.order.order_id] = e.order.status;
          session.upsertOrder(e.order);
          patchLast((m) => ({ ...m, orderId: e.order.order_id, order: e.order }));
        } else if (e.type === "done") {
          patchLast((m) => ({ ...m, pending: false, awaiting: e.awaiting, meta: metaOf(e) }));
        } else if (e.type === "error") {
          patchLast((m) => ({ ...m, text: m.text + `\n\nSomething went wrong: ${e.message}`, pending: false }));
        }
      }
      if (speakReplies && finalText) speak(finalText, voiceLang);
    } catch (err) {
      patchLast((m) => ({ ...m, text: (err as Error).message, pending: false }));
    } finally {
      setBusy(false);
      inputRef.current?.focus();
    }
  }

  function toggleMic() {
    if (listening) {
      stopListening.current();
      return;
    }
    setListening(true);
    stopListening.current = listen(
      voiceLang,
      (partial) => setInput(partial),
      (final) => send(final),
      () => setListening(false),
    );
  }

  function newChat() {
    setMessages([]);
    setConversationId(null);
    storage.set(null);
    seenStatus.current = {};
  }

  const last = messages[messages.length - 1];
  const awaiting = last?.role === "assistant" ? last.awaiting : null;
  const starters = [...new Set([...prompts.slice(0, 2), ...STARTERS])].slice(0, 6);

  return (
    <div className="genie-page">
      <section className="chat-panel">
        <header className="chat-header">
          <span className="genie-avatar">
            <Icon name="spark" size={20} />
          </span>
          <div className="spacer">
            <h2>Genie</h2>
            <p className="tiny muted">
              {DIET_LABEL[profile.diet]}
              {profile.allergens.length ? ` · no ${profile.allergens.map(allergenLabel).join(", ")}` : ""} · budget ₹{profile.budget}
            </p>
          </div>
          {speechOutputSupported() && (
            <button
              className={`chip ${speakReplies ? "on" : ""}`}
              onClick={() => (speakReplies ? (stopSpeaking(), setSpeakReplies(false)) : setSpeakReplies(true))}
              title="Read replies aloud"
            >
              {speakReplies ? "🔊" : "🔈"}
              <span className="hide-sm">{speakReplies ? " Voice on" : " Voice off"}</span>
            </button>
          )}
          <button className="chip" onClick={() => setVoiceLang(voiceLang === "en-IN" ? "hi-IN" : "en-IN")} title="Speech language">
            {voiceLang === "en-IN" ? "EN" : "हिं"}
          </button>
          <button className="chip" onClick={newChat}>
            New chat
          </button>
        </header>

        <div className="messages" aria-live="polite" ref={list}>
          {messages.length === 0 && (
            <div className="chat-empty">
              <div className="chat-empty-art">
                <span className="genie-avatar lg">
                  <Icon name="spark" size={30} />
                </span>
              </div>
              <h3>What are you craving?</h3>
              <p className="muted">
                Ask for a dish, a mood, a budget or a deadline. I check everything against your diet and allergies, show you the cart, and only
                order when you say yes.
              </p>
              <div className="starter-grid">
                {starters.map((p) => (
                  <button key={p} className="starter" onClick={() => send(p)}>
                    {p}
                  </button>
                ))}
              </div>
            </div>
          )}
          {messages.map((m) => (
            <div key={m.id} className={`msg ${m.role}`}>
              {m.role === "system" ? (
                <div className="status-note">
                  <Icon name="bike" size={14} /> {m.text}
                </div>
              ) : (
                <>
                  {m.role === "assistant" && (
                    <span className="genie-avatar sm" aria-hidden>
                      <Icon name="spark" size={13} />
                    </span>
                  )}
                  <div className="msg-col">
                    {m.tools.length > 0 && <ToolTrace calls={m.tools} />}
                    {(m.text || m.pending) && (
                      <div className="bubble">{m.text ? <RichText text={m.text} /> : <span className="typing"><i /><i /><i /></span>}</div>
                    )}
                    {m.preview && (
                      <PreviewCard
                        preview={m.preview}
                        active={m === last && (m.awaiting === "confirm" || m.awaiting === "amount_confirm")}
                        awaiting={m.awaiting ?? null}
                        onSend={send}
                        busy={busy}
                      />
                    )}
                    {m.orderId && <OrderCard order={orders[m.orderId] ?? m.order!} onUpdate={session.upsertOrder} />}
                    {m.meta && <div className="meta">{m.meta}</div>}
                  </div>
                </>
              )}
            </div>
          ))}
        </div>

        {awaiting === "alternative" && !busy && (
          <div className="quick">
            <button className="btn primary sm" onClick={() => send("yes")}>
              Yes, add it
            </button>
            <button className="btn ghost sm" onClick={() => send("no")}>
              No thanks
            </button>
          </div>
        )}

        <form
          className="composer"
          onSubmit={(e) => {
            e.preventDefault();
            send(input);
          }}
        >
          <textarea
            ref={inputRef}
            rows={1}
            value={input}
            placeholder={listening ? "Listening…" : "Ask Genie for anything to eat…"}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                send(input);
              }
            }}
          />
          {speechInputSupported() && (
            <button type="button" className={`mic ${listening ? "on" : ""}`} onClick={toggleMic} aria-label={listening ? "Stop listening" : "Speak"}>
              <Icon name="mic" size={20} />
            </button>
          )}
          <button className="send" disabled={busy || !input.trim()} aria-label="Send">
            <Icon name="send" size={20} />
          </button>
        </form>
      </section>

      <aside className="genie-side">
        <section className="card pad">
          <div className="row">
            <h3 className="spacer">Live cart</h3>
            {cart?.restaurant && <span className="muted small">{cart.restaurant.name}</span>}
          </div>
          {!cart || cart.items.length === 0 ? (
            <p className="muted small">Empty. Dishes Genie picks appear here instantly, and so do changes made from any connected assistant.</p>
          ) : (
            <>
              <ul className="mini-cart">
                {cart.items.map((i) => (
                  <li key={i.dish_id + i.added_by}>
                    <span className="mc-img">
                      <FoodImage name={i.name} seed={i.dish_id} />
                    </span>
                    <span className="mc-name">
                      {i.name}
                      <small className="muted">
                        {rupees(i.unit_price)} · spice {i.spice_level}/5
                      </small>
                    </span>
                    <span className="add-ctl stepper sm">
                      <button onClick={() => session.setQty(i.dish_id, i.quantity - 1, i.added_by)} aria-label="Remove one">
                        −
                      </button>
                      <span>{i.quantity}</span>
                      <button onClick={() => session.setQty(i.dish_id, i.quantity + 1, i.added_by)} aria-label="Add one">
                        +
                      </button>
                    </span>
                  </li>
                ))}
              </ul>
              <div className="side-total">
                <span>Total{cart.eta_minutes ? ` · ${cart.eta_minutes} min` : ""}</span>
                <strong>{rupees(cart.total)}</strong>
              </div>
              {cart.warnings.map((w) => (
                <p key={w} className="notice small">
                  {w}
                </p>
              ))}
              <Link to="/cart" className="btn ghost block">
                Open checkout
              </Link>
            </>
          )}
        </section>
        <section className="card pad genie-tips">
          <h3>Try saying</h3>
          <ul>
            <li>“make it two”</li>
            <li>“swap the paneer for something less spicy”</li>
            <li>“also add a dessert”</li>
            <li>“the usual”</li>
            <li>“cancel my order”</li>
          </ul>
        </section>
      </aside>
    </div>
  );
}
