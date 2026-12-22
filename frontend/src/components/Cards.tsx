import { useState } from "react";
import { Link } from "react-router-dom";
import { FoodImage } from "../art/FoodImage";
import { post } from "../lib/api";
import { rupees, STATUS_LABEL } from "../lib/format";
import type { Order, Preview } from "../lib/types";

const STEPS = ["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"];
const SHORT: Record<string, string> = {
  PLACED: "Placed",
  ACCEPTED: "Accepted",
  PREPARING: "Preparing",
  OUT_FOR_DELIVERY: "On the way",
  DELIVERED: "Delivered",
};

export function PreviewCard({
  preview,
  active,
  awaiting,
  onSend,
  busy,
}: {
  preview: Preview;
  active: boolean;
  awaiting: string | null;
  onSend: (t: string) => void;
  busy: boolean;
}) {
  return (
    <div className={`chat-card preview ${active ? "" : "stale"}`}>
      <div className="cc-head">
        <span className="tiny muted">CART PREVIEW</span>
        <strong>{preview.restaurant.name}</strong>
      </div>
      <ul className="cc-lines">
        {preview.items.map((i) => (
          <li key={i.dish_id + i.added_by}>
            <span className="cc-img">
              <FoodImage name={i.name} seed={i.dish_id} />
            </span>
            <span className="cc-name">
              {i.quantity}× {i.name}
              {i.added_by && <small className="muted"> · {i.added_by}</small>}
            </span>
            <span>{rupees(i.line_total)}</span>
          </li>
        ))}
      </ul>
      <div className="cc-total">
        <span className="muted small">
          ~{preview.eta_minutes} min · {preview.delivery_address.line}
        </span>
        <strong>{rupees(preview.total)}</strong>
      </div>
      {preview.requires_amount_confirmation && (
        <p className="notice small">Needs a second confirmation: {preview.amount_confirmation_reasons.join("; ").replace(/the user's/g, "your")}.</p>
      )}
      {active && (
        <div className="cc-actions">
          {awaiting === "amount_confirm" ? (
            <button className="btn primary" disabled={busy} onClick={() => onSend(`yes, ${preview.total}`)}>
              Yes, spend {rupees(preview.total)}
            </button>
          ) : (
            <button className="btn primary" disabled={busy} onClick={() => onSend("yes")}>
              Yes, place order
            </button>
          )}
          <button className="btn ghost" disabled={busy} onClick={() => onSend("no")}>
            Not yet
          </button>
        </div>
      )}
    </div>
  );
}

export function OrderCard({ order, onUpdate }: { order: Order; onUpdate: (o: Order) => void }) {
  const [error, setError] = useState<string | null>(null);
  const cancelled = order.status === "CANCELLED";
  const reached = new Set(order.timeline.filter((t) => t.reached).map((t) => t.status));

  async function cancel() {
    setError(null);
    try {
      onUpdate(await post<Order>(`/api/orders/${order.order_id}/cancel`));
    } catch (e) {
      setError((e as Error).message);
    }
  }

  return (
    <div className={`chat-card order ${cancelled ? "cancelled" : ""}`}>
      <div className="cc-head">
        <span className="tiny muted">ORDER {order.order_id}</span>
        <strong>{order.restaurant.name}</strong>
        <span className={`badge ${cancelled ? "red" : order.status === "DELIVERED" ? "green" : "orange"}`}>{STATUS_LABEL[order.status]}</span>
      </div>
      {!cancelled && (
        <ol className="mini-steps">
          {STEPS.map((s) => (
            <li key={s} className={reached.has(s) ? "done" : ""}>
              <span className="pip" />
              {SHORT[s]}
            </li>
          ))}
        </ol>
      )}
      <div className="cc-total">
        <span className="muted small">{order.items.map((i) => `${i.quantity}× ${i.name}`).join(", ")}</span>
        <strong>{rupees(order.total)}</strong>
      </div>
      <div className="cc-actions">
        <Link to={`/orders/${order.order_id}`} className="btn ghost sm">
          Track order
        </Link>
        {order.can_cancel && (
          <button className="btn text sm" onClick={cancel}>
            Cancel
          </button>
        )}
      </div>
      {error && <p className="error-text">{error}</p>}
    </div>
  );
}
