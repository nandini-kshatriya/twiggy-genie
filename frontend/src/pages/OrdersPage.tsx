import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { RestaurantArt } from "../art/RestaurantArt";
import { EmptyState } from "../components/ui";
import { api, post } from "../lib/api";
import { dateOf, rupees, STATUS_LABEL } from "../lib/format";
import { useSession } from "../lib/session";
import type { Cart, Order } from "../lib/types";

export default function OrdersPage() {
  const { orders, upsertOrder, setCart, toast } = useSession();
  const navigate = useNavigate();
  const [ids, setIds] = useState<string[] | null>(null);

  useEffect(() => {
    api<Order[]>("/api/orders").then((list) => {
      list.forEach(upsertOrder);
      setIds(list.map((o) => o.order_id));
    });
  }, [upsertOrder]);

  async function reorder(o: Order) {
    try {
      let first = true;
      for (const i of o.items.filter((x) => !x.added_by)) {
        setCart(await post<Cart>("/api/cart/items", { dish_id: i.dish_id, quantity: i.quantity, replace_cart: first }));
        first = false;
      }
      navigate("/cart");
    } catch (e) {
      toast((e as Error).message, "error");
    }
  }

  const list = (ids ?? []).map((id) => orders[id]).filter(Boolean);
  const active = list.filter((o) => !["DELIVERED", "CANCELLED"].includes(o.status));
  const past = list.filter((o) => ["DELIVERED", "CANCELLED"].includes(o.status));

  return (
    <div className="container page-pad">
      <h1 className="page-title">Your orders</h1>
      {ids === null && <div className="skeleton" style={{ height: 160 }} />}
      {ids !== null && list.length === 0 && (
        <EmptyState title="No orders yet" text="Your order history will show up here." action={<Link to="/" className="btn primary">Find something to eat</Link>} />
      )}
      {active.length > 0 && (
        <>
          <h3 className="list-head">On the way</h3>
          <div className="order-list">
            {active.map((o) => (
              <OrderRow key={o.order_id} o={o} onReorder={reorder} />
            ))}
          </div>
        </>
      )}
      {past.length > 0 && (
        <>
          <h3 className="list-head">Past orders</h3>
          <div className="order-list">
            {past.map((o) => (
              <OrderRow key={o.order_id} o={o} onReorder={reorder} />
            ))}
          </div>
        </>
      )}
    </div>
  );
}

function OrderRow({ o, onReorder }: { o: Order; onReorder: (o: Order) => void }) {
  const done = o.status === "DELIVERED";
  const cancelled = o.status === "CANCELLED";
  return (
    <article className="card order-row">
      <Link to={`/orders/${o.order_id}`} className="or-main">
        <span className="or-thumb">
          <RestaurantArt id={o.restaurant.restaurant_id} cuisine="" dishes={o.items.map((i) => i.name)} />
        </span>
        <span className="or-info">
          <strong>{o.restaurant.name}</strong>
          <span className="muted small">{o.items.map((i) => `${i.quantity}× ${i.name}`).join(", ")}</span>
          <span className="tiny muted">
            {dateOf(o.placed_at)} · {rupees(o.total)}
          </span>
        </span>
        <span className={`badge ${cancelled ? "red" : done ? "green" : "orange"}`}>{STATUS_LABEL[o.status]}</span>
      </Link>
      <div className="or-actions">
        <Link to={`/orders/${o.order_id}`} className="btn ghost sm">
          {done || cancelled ? "Details" : "Track"}
        </Link>
        <button className="btn soft sm" onClick={() => onReorder(o)}>
          Reorder
        </button>
      </div>
    </article>
  );
}
