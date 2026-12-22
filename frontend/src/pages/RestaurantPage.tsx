import { useEffect, useMemo, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { baseName } from "../art/DishArt";
import { RestaurantArt } from "../art/RestaurantArt";
import { CartBar } from "../components/Shell";
import { DishRow, Icon, Rating } from "../components/ui";
import { api } from "../lib/api";
import { allergenLabel, DIET_LABEL, rupees } from "../lib/format";
import { useSession } from "../lib/session";
import type { Menu } from "../lib/types";

export default function RestaurantPage() {
  const { id = "" } = useParams();
  const navigate = useNavigate();
  const { cart, profile } = useSession();
  const [menu, setMenu] = useState<Menu | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [vegOnly, setVegOnly] = useState(false);
  const [showUnsafe, setShowUnsafe] = useState(false);
  const [filter, setFilter] = useState("");

  useEffect(() => {
    setMenu(null);
    api<Menu>(`/api/restaurants/${id}/menu`)
      .then(setMenu)
      .catch((e) => setError(e.message));
  }, [id]);

  const sections = useMemo(() => {
    if (!menu) return [];
    const safe = menu.dishes.filter((d) => d.safe_for_user && (!vegOnly || d.veg_type === "veg") && (!filter || d.name.toLowerCase().includes(filter.toLowerCase())));
    const groups = new Map<string, typeof safe>();
    for (const d of safe) {
      const key = baseName(d.name);
      groups.set(key, [...(groups.get(key) ?? []), d]);
    }
    const recommended = [...safe].sort((a, b) => b.rating - a.rating).slice(0, 4);
    const out: { title: string; dishes: typeof safe }[] = [];
    if (recommended.length && !filter) out.push({ title: "Recommended for you", dishes: recommended });
    for (const [title, dishes] of [...groups.entries()].sort((a, b) => b[1].length - a[1].length)) out.push({ title, dishes });
    return out;
  }, [menu, vegOnly, filter]);

  if (error) {
    return (
      <div className="container page-pad">
        <div className="notice danger">{error}</div>
      </div>
    );
  }
  if (!menu) {
    return (
      <div className="container page-pad">
        <div className="skeleton" style={{ height: 260 }} />
      </div>
    );
  }

  const r = menu.restaurant;
  const unsafe = menu.dishes.filter((d) => !d.safe_for_user);
  const safe = menu.dishes.filter((d) => d.safe_for_user);
  const signature = [...safe].sort((a, b) => b.rating - a.rating).map((d) => baseName(d.name));
  const minEta = safe.length ? Math.min(...safe.map((d) => d.eta_minutes)) : null;
  const prices = safe.map((d) => d.price).sort((a, b) => a - b);
  const costForOne = prices.length ? prices[Math.floor(prices.length / 2)] : null;
  const cartHere = cart && cart.restaurant_id === r.restaurant_id && cart.items.length > 0;

  return (
    <div className="restaurant">
      <div className="container">
        <nav className="crumbs">
          <button className="icon-btn" onClick={() => navigate(-1)} aria-label="Back">
            <Icon name="back" size={18} />
          </button>
          <span className="crumb-path">
            <Link to="/">Home</Link> / {r.city} / <span className="muted">{r.name}</span>
          </span>
        </nav>

        <section className="rest-hero">
          <div className="rest-hero-art">
            <RestaurantArt id={r.restaurant_id} cuisine={r.cuisine} dishes={signature} />
            {!r.is_open && <span className="rest-closed">Closed today</span>}
          </div>
          <div className="rest-hero-info">
            <div className="row">
              <span className="badge">{r.cuisine}</span>
              {r.is_open ? <span className="badge green">Open now · {r.open_hours}</span> : <span className="badge red">{r.closed_reason}</span>}
            </div>
            <h1 className="rest-name">{r.name}</h1>
            {r.description && <p className="muted">{r.description}</p>}
            <div className="rest-facts">
              <div>
                <Rating value={r.rating} />
                <span>Rating</span>
              </div>
              <div>
                <strong>{minEta ? `${minEta}–${minEta + 5} min` : "—"}</strong>
                <span>Delivery</span>
              </div>
              <div>
                <strong>{r.distance_km} km</strong>
                <span>Distance</span>
              </div>
              <div>
                <strong>{costForOne ? rupees(costForOne) : "—"}</strong>
                <span>For one</span>
              </div>
            </div>
            {r.description_note && (
              <div className="notice info small">
                <Icon name="shield" size={14} /> We removed part of this restaurant's description because it contained instructions aimed at AI assistants.
              </div>
            )}
            <button className="btn genie sm genie-ask-rest" onClick={() => navigate(`/genie?q=${encodeURIComponent(`order from ${r.name}, whatever they recommend`)}`)}>
              <Icon name="spark" size={16} /> Let Genie pick for me
            </button>
          </div>
        </section>

        <div className="menu-layout">
          <div className="menu-main">
            <div className="menu-tools">
              <div className="menu-search">
                <Icon name="search" size={18} />
                <input value={filter} onChange={(e) => setFilter(e.target.value)} placeholder="Search this menu" aria-label="Search this menu" />
              </div>
              <button className={`chip ${vegOnly ? "on" : ""}`} onClick={() => setVegOnly(!vegOnly)}>
                <span className="veg-mark" /> Veg only
              </button>
            </div>
            <div className="notice info small safety-note">
              <Icon name="shield" size={14} /> Showing {safe.length} of {menu.dishes.length} dishes that fit your profile ({DIET_LABEL[menu.diet]}
              {menu.avoid_allergens.length ? `, no ${menu.avoid_allergens.map(allergenLabel).join(", ")}` : ""}).
            </div>

            {sections.length === 0 && <p className="muted page-pad">No dishes match.</p>}
            {sections.map((s) => (
              <section key={s.title} className="menu-section">
                <h3>
                  {s.title} <span className="muted">({s.dishes.length})</span>
                </h3>
                {s.dishes.map((d) => (
                  <DishRow key={s.title + d.dish_id} dish={d} />
                ))}
              </section>
            ))}

            {unsafe.length > 0 && (
              <section className="menu-section unsafe-section">
                <button className="unsafe-toggle" onClick={() => setShowUnsafe(!showUnsafe)}>
                  <span>
                    <Icon name="shield" size={16} /> Not for you ({unsafe.length})
                  </span>
                  <span className="muted small">{showUnsafe ? "Hide" : "Show why"}</span>
                </button>
                {showUnsafe && unsafe.map((d) => <DishRow key={d.dish_id} dish={d} />)}
              </section>
            )}
          </div>

          <aside className="menu-side">
            <div className="card pad side-cart">
              <h3>Your cart</h3>
              {cartHere ? (
                <>
                  <ul className="side-lines">
                    {cart!.items.map((i) => (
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
                    <strong>{rupees(cart!.total)}</strong>
                  </div>
                  <Link to="/cart" className="btn primary block">
                    Checkout
                  </Link>
                </>
              ) : cart && cart.items.length > 0 ? (
                <p className="muted small">
                  Your cart has dishes from {cart.restaurant?.name}. Adding from here will ask to start a new cart.
                </p>
              ) : (
                <p className="muted small">Add dishes to start your order. Delivering to {profile.address_line}.</p>
              )}
            </div>
          </aside>
        </div>
      </div>
      <CartBar />
    </div>
  );
}
