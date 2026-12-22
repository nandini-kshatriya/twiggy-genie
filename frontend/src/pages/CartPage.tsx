import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { FoodImage } from "../art/FoodImage";
import { RestaurantArt } from "../art/RestaurantArt";
import { EmptyState, Icon, VegMark } from "../components/ui";
import { placeOrder, post, previewOrder } from "../lib/api";
import { rupees } from "../lib/format";
import { useSession } from "../lib/session";
import type { Preview } from "../lib/types";

export default function CartPage() {
  const { cart, setQty, profile, upsertOrder, toast } = useSession();
  const navigate = useNavigate();
  const [preview, setPreview] = useState<Preview | null>(null);
  const [amountOk, setAmountOk] = useState(false);
  const [busy, setBusy] = useState(false);
  const [shareCode, setShareCode] = useState<string | null>(null);

  if (!cart || cart.items.length === 0) {
    return (
      <div className="container page-pad">
        <EmptyState
          title="Your cart is empty"
          text="Browse restaurants or ask Genie to put something together for you."
          action={
            <div className="row center-row">
              <Link to="/" className="btn primary">
                Browse restaurants
              </Link>
              <Link to="/genie" className="btn genie">
                <Icon name="spark" size={16} /> Ask Genie
              </Link>
            </div>
          }
        />
      </div>
    );
  }

  async function review() {
    setBusy(true);
    try {
      setAmountOk(false);
      setPreview(await previewOrder());
    } catch (e) {
      toast((e as Error).message, "error");
    } finally {
      setBusy(false);
    }
  }

  async function confirm() {
    if (!preview) return;
    setBusy(true);
    try {
      const order = await placeOrder(preview.confirmation_id, preview.requires_amount_confirmation ? preview.total : undefined);
      upsertOrder(order);
      setPreview(null);
      toast("Order placed!", "success");
      navigate(`/orders/${order.order_id}`);
    } catch (e) {
      toast((e as Error).message, "error");
    } finally {
      setBusy(false);
    }
  }

  async function share() {
    try {
      setShareCode((await post<{ share_code: string }>("/api/group")).share_code);
    } catch (e) {
      toast((e as Error).message, "error");
    }
  }

  const code = shareCode ?? cart.share_code ?? null;
  const shareUrl = code ? `${window.location.origin}/g/${code}` : null;
  const budgetPct = Math.min(100, Math.round((cart.total / Math.max(cart.budget, 1)) * 100));
  const r = cart.restaurant!;

  return (
    <div className="container page-pad cart-page">
      <h1 className="page-title">Checkout</h1>
      <div className="checkout">
        <div className="stack">
          <section className="card checkout-rest">
            <Link to={`/r/${r.restaurant_id}`} className="cr-head">
              <span className="cr-thumb">
                <RestaurantArt id={r.restaurant_id} cuisine={r.cuisine} dishes={cart.items.map((i) => i.name)} />
              </span>
              <span>
                <strong>{r.name}</strong>
                <small className="muted">
                  {r.cuisine} · {cart.eta_minutes ? `${cart.eta_minutes} min` : ""}
                </small>
              </span>
            </Link>
            <ul className="cart-items">
              {cart.items.map((i) => (
                <li key={i.dish_id + i.added_by}>
                  <span className="ci-img">
                    <FoodImage name={i.name} seed={i.dish_id} />
                  </span>
                  <div className="ci-info">
                    <div className="row tight">
                      <VegMark type={i.veg_type} />
                      <strong>{i.name}</strong>
                    </div>
                    {i.added_by && <span className="badge genie">Added by {i.added_by}</span>}
                    <span className="muted tiny">
                      {rupees(i.unit_price)} each{i.allergens.length ? ` · ${i.allergens.join(", ").replace(/_/g, " ")}` : ""}
                    </span>
                  </div>
                  <span className="add-ctl stepper sm">
                    <button onClick={() => setQty(i.dish_id, i.quantity - 1, i.added_by)} aria-label="Remove one">
                      −
                    </button>
                    <span>{i.quantity}</span>
                    <button onClick={() => setQty(i.dish_id, i.quantity + 1, i.added_by)} aria-label="Add one">
                      +
                    </button>
                  </span>
                  <span className="ci-total">{rupees(i.line_total)}</span>
                </li>
              ))}
            </ul>
            <Link to={`/r/${r.restaurant_id}`} className="btn text sm">
              + Add more items
            </Link>
          </section>

          <section className="card pad">
            <div className="row">
              <Icon name="users" />
              <div className="spacer">
                <strong>Order together</strong>
                <p className="muted small">Share a link; friends add dishes from {r.name}. You confirm and pay.</p>
              </div>
              {!shareUrl && (
                <button className="btn ghost sm" onClick={share}>
                  Create link
                </button>
              )}
            </div>
            {shareUrl && (
              <div className="share-row">
                <input readOnly value={shareUrl} onFocus={(e) => e.target.select()} />
                <button className="btn soft sm" onClick={() => navigator.clipboard?.writeText(shareUrl).then(() => toast("Link copied", "success"))}>
                  Copy
                </button>
              </div>
            )}
          </section>
        </div>

        <aside className="stack checkout-side">
          <section className="card pad">
            <div className="row">
              <Icon name="pin" />
              <div className="spacer">
                <strong>Deliver to</strong>
                <p className="muted small">{profile.address_line}</p>
              </div>
              <Link to="/profile" className="btn text sm">
                Change
              </Link>
            </div>
          </section>

          <section className="card pad bill">
            <h3>Bill details</h3>
            <div className="bill-line">
              <span>Item total</span>
              <span>{rupees(cart.subtotal)}</span>
            </div>
            <div className="bill-line">
              <span>Delivery fee</span>
              <span className="free">FREE</span>
            </div>
            <div className="bill-line total">
              <span>To pay</span>
              <span>{rupees(cart.total)}</span>
            </div>
            <div className="budget">
              <div className="budget-bar">
                <span style={{ width: `${budgetPct}%` }} className={cart.total > cart.budget ? "over" : ""} />
              </div>
              <span className="tiny muted">
                {cart.total > cart.budget ? `${rupees(cart.total - cart.budget)} over your ${rupees(cart.budget)} budget` : `${rupees(cart.budget - cart.total)} left of your ${rupees(cart.budget)} budget`}
              </span>
            </div>
            {cart.warnings.map((w) => (
              <div key={w} className="notice small">
                {w}
              </div>
            ))}
            <button className="btn primary lg block" disabled={busy} onClick={review}>
              Review & place order · {rupees(cart.total)}
            </button>
          </section>
        </aside>
      </div>

      {preview && (
        <div className="sheet-backdrop" onClick={() => setPreview(null)}>
          <div className="sheet" role="dialog" aria-modal onClick={(e) => e.stopPropagation()}>
            <h3>Confirm your order</h3>
            <p className="muted small">
              {preview.restaurant.name} · arriving in about {preview.eta_minutes} min · {preview.delivery_address.line}
            </p>
            <ul className="side-lines">
              {preview.items.map((i) => (
                <li key={i.dish_id + i.added_by}>
                  <span>
                    {i.quantity}× {i.name}
                  </span>
                  <span>{rupees(i.line_total)}</span>
                </li>
              ))}
            </ul>
            <div className="side-total">
              <span>Total</span>
              <strong>{rupees(preview.total)}</strong>
            </div>
            {preview.requires_amount_confirmation && (
              <label className="confirm-amount">
                <input type="checkbox" checked={amountOk} onChange={(e) => setAmountOk(e.target.checked)} />
                <span>
                  Yes, I want to spend <strong>{rupees(preview.total)}</strong> ({preview.amount_confirmation_reasons.join("; ").replace(/the user's/g, "my")}).
                </span>
              </label>
            )}
            <div className="sheet-actions">
              <button className="btn ghost" onClick={() => setPreview(null)}>
                Back
              </button>
              <button className="btn primary" disabled={busy || (preview.requires_amount_confirmation && !amountOk)} onClick={confirm}>
                Place order
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
