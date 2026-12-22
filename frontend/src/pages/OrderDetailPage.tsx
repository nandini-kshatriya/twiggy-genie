import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { Icon } from "../components/ui";
import { api, post } from "../lib/api";
import { rupees, STATUS_LABEL, timeOf } from "../lib/format";
import { useSession } from "../lib/session";
import type { Order } from "../lib/types";

const STEPS = ["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"];

function useNow(ms = 1000) {
  const [now, setNow] = useState(Date.now());
  useEffect(() => {
    const t = setInterval(() => setNow(Date.now()), ms);
    return () => clearInterval(t);
  }, [ms]);
  return now;
}

export function RouteMap({ order, now }: { order: Order; now: number }) {
  const end = new Date(order.expected_delivery_at).getTime();
  const outAt = new Date(order.timeline.find((t) => t.status === "OUT_FOR_DELIVERY")?.expected_at ?? order.expected_delivery_at).getTime();
  let progress = 0;
  if (order.status === "DELIVERED") progress = 1;
  else if (order.status === "OUT_FOR_DELIVERY") progress = Math.min(1, Math.max(0, (now - outAt) / Math.max(end - outAt, 1)));
  const x = 50 + progress * 260;
  const y = 120 - Math.sin(progress * Math.PI) * 40 - progress * 10;
  return (
    <svg viewBox="0 0 360 170" preserveAspectRatio="xMidYMid slice" className="route-map" role="img" aria-label="Delivery progress">
      <rect width="360" height="170" rx="18" fill="#F4F1EA" />
      {[30, 70, 110, 150].map((yy) => (
        <path key={yy} d={`M0 ${yy} H360`} stroke="#E9E4DA" strokeWidth="10" />
      ))}
      {[60, 150, 240, 320].map((xx) => (
        <path key={xx} d={`M${xx} 0 V170`} stroke="#E9E4DA" strokeWidth="10" />
      ))}
      <path d="M50 120 Q 180 40 310 110" stroke="#F0582A" strokeWidth="4" fill="none" strokeDasharray="8 7" strokeLinecap="round" />
      <g transform="translate(50 120)">
        <circle r="17" fill="#fff" stroke="#1D4D3C" strokeWidth="3" />
        <path d="M-7 -2h14v8h-14z M-8 -3l8-6 8 6" fill="#1D4D3C" />
      </g>
      <g transform="translate(310 110)">
        <circle r="17" fill="#fff" stroke="#F0582A" strokeWidth="3" />
        <path d="M-7 1 0 -6 7 1v7h-14z" fill="#F0582A" />
      </g>
      {order.status !== "CANCELLED" && (
        <g transform={`translate(${x} ${y})`} className="rider">
          <circle r="15" fill="#F0582A" />
          <path d="M-7 4a3 3 0 1 0 0 .01M7 4a3 3 0 1 0 0 .01M-7 4l4-7h5l3 7M0 -3l-2-3" stroke="#fff" strokeWidth="1.6" fill="none" strokeLinecap="round" />
        </g>
      )}
    </svg>
  );
}

export default function OrderDetailPage() {
  const { id = "" } = useParams();
  const { orders, upsertOrder, toast } = useSession();
  const [error, setError] = useState<string | null>(null);
  const now = useNow();
  const order = orders[id];

  useEffect(() => {
    api<Order>(`/api/orders/${id}`)
      .then(upsertOrder)
      .catch((e) => setError(e.message));
  }, [id, upsertOrder]);

  if (error) {
    return (
      <div className="container page-pad">
        <div className="notice danger">{error}</div>
      </div>
    );
  }
  if (!order) {
    return (
      <div className="container page-pad">
        <div className="skeleton" style={{ height: 300 }} />
      </div>
    );
  }

  const reached = new Map(order.timeline.filter((t) => t.reached).map((t) => [t.status, t.at]));
  const cancelled = order.status === "CANCELLED";
  const delivered = order.status === "DELIVERED";
  const remaining = Math.max(0, Math.round((new Date(order.expected_delivery_at).getTime() - now) / 1000));

  async function cancel() {
    try {
      upsertOrder(await post<Order>(`/api/orders/${order.order_id}/cancel`));
      toast("Order cancelled", "success");
    } catch (e) {
      toast((e as Error).message, "error");
    }
  }

  return (
    <div className="container page-pad order-detail">
      <Link to="/orders" className="btn text sm">
        ← All orders
      </Link>
      <div className="track-layout">
        <section className={`card track-hero ${cancelled ? "is-cancelled" : delivered ? "is-delivered" : ""}`}>
          <div className="track-head">
            <div>
              <span className="tiny muted">Order {order.order_id}</span>
              <h1 className="track-status">{STATUS_LABEL[order.status]}</h1>
              <p className="muted">
                {cancelled
                  ? "This order was cancelled before the kitchen started."
                  : delivered
                    ? `Delivered to ${order.delivery_address.line}.`
                    : `Arriving by ${timeOf(order.expected_delivery_at)} · ${Math.floor(remaining / 60)}:${String(remaining % 60).padStart(2, "0")} left`}
              </p>
            </div>
            <span className={`badge ${cancelled ? "red" : delivered ? "green" : "orange"} live-badge`}>{cancelled ? "Cancelled" : delivered ? "Done" : "Live"}</span>
          </div>
          {!cancelled && <RouteMap order={order} now={now} />}
          {!cancelled && (
            <ol className="track-steps">
              {STEPS.map((s) => {
                const at = reached.get(s);
                const current = order.status === s;
                return (
                  <li key={s} className={`${at ? "done" : ""} ${current ? "now" : ""}`}>
                    <span className="ts-dot">{at ? <Icon name="check" size={13} /> : null}</span>
                    <span className="ts-label">{STATUS_LABEL[s]}</span>
                    <span className="ts-time">{at ? timeOf(at) : timeOf(order.timeline.find((t) => t.status === s)?.expected_at)}</span>
                  </li>
                );
              })}
            </ol>
          )}
          {order.can_cancel && (
            <button className="btn ghost sm" onClick={cancel}>
              Cancel order
            </button>
          )}
        </section>

        <aside className="stack">
          <section className="card pad">
            <h3>{order.restaurant.name}</h3>
            <ul className="side-lines">
              {order.items.map((i) => (
                <li key={i.dish_id + i.added_by}>
                  <span>
                    {i.quantity}× {i.name}
                    {i.added_by && <em className="muted tiny"> · {i.added_by}</em>}
                  </span>
                  <span>{rupees(i.unit_price * i.quantity)}</span>
                </li>
              ))}
            </ul>
            <div className="side-total">
              <span>Paid</span>
              <strong>{rupees(order.total)}</strong>
            </div>
          </section>
          <section className="card pad">
            <div className="row">
              <Icon name="pin" />
              <div>
                <strong>Delivery address</strong>
                <p className="muted small">{order.delivery_address.line}</p>
              </div>
            </div>
          </section>
          <Link to={`/genie?q=${encodeURIComponent("where is my order?")}`} className="btn genie block">
            <Icon name="spark" size={16} /> Ask Genie about this order
          </Link>
        </aside>
      </div>
    </div>
  );
}
