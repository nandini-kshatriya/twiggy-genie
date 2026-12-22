import { Link } from "react-router-dom";
import { DishArt } from "../art/DishArt";
import { FoodImage } from "../art/FoodImage";
import { RestaurantArt } from "../art/RestaurantArt";
import { allergenLabel, rupees } from "../lib/format";
import { useSession } from "../lib/session";
import type { Dish, RestaurantHit } from "../lib/types";

export function Logo({ light = false }: { light?: boolean }) {
  return (
    <span className={`logo ${light ? "light" : ""}`}>
      <svg viewBox="0 0 40 40" width="34" height="34" aria-hidden>
        <rect width="40" height="40" rx="12" fill="#F0582A" />
        <path d="M11 28c7-1 13-7 16-17" stroke="#fff" strokeWidth="3.4" fill="none" strokeLinecap="round" />
        <circle cx="27.5" cy="11.5" r="3.6" fill="#FFD27A" />
        <path d="M14 18c2 0 4 1 5 3" stroke="#fff" strokeWidth="2.4" fill="none" strokeLinecap="round" />
      </svg>
      <span>twiggy</span>
    </span>
  );
}

export function VegMark({ type }: { type: string }) {
  return <span className={`veg-mark ${type}`} title={type === "veg" ? "Vegetarian" : type === "egg" ? "Contains egg" : "Non-vegetarian"} />;
}

export function Rating({ value }: { value: number }) {
  return (
    <span className={`rating ${value < 3.8 ? "low" : ""}`}>
      {value.toFixed(1)}
      <svg viewBox="0 0 20 20" width="11" height="11" aria-hidden>
        <path fill="currentColor" d="M10 1.5l2.6 5.6 6 .7-4.5 4.1 1.2 6-5.3-3-5.3 3 1.2-6L1.4 7.8l6-.7z" />
      </svg>
    </span>
  );
}

export function Chilli({ on }: { on: boolean }) {
  return (
    <svg viewBox="0 0 16 16" width="13" height="13" aria-hidden className={`chilli ${on ? "on" : ""}`}>
      <path d="M11.5 3.2c.8-.9 1.9-1.3 2.6-1" stroke="#3F8A3A" strokeWidth="1.4" fill="none" strokeLinecap="round" />
      <path d="M11.6 4.2c1.6 1.3 1.4 4.3-.9 6.8C8.6 13.3 4.6 14.6 2 13.9c2.1-.8 4.3-2.6 5.6-4.9 1.1-2 1.5-3.8 4-4.8z" fill="currentColor" />
    </svg>
  );
}

export function Spice({ level }: { level: number }) {
  if (level <= 0) return <span className="tag">Not spicy</span>;
  return (
    <span className="spice" title={`Spice ${level}/5`} aria-label={`Spice ${level} of 5`}>
      {Array.from({ length: 5 }, (_, i) => (
        <Chilli key={i} on={i < level} />
      ))}
    </span>
  );
}

export function Icon({ name, size = 20 }: { name: string; size?: number }) {
  const paths: Record<string, string> = {
    home: "M3 10.5 12 3l9 7.5V20a1 1 0 0 1-1 1h-5v-6H9v6H4a1 1 0 0 1-1-1z",
    bag: "M6 7h12l1 13H5zm3 0a3 3 0 0 1 6 0",
    receipt: "M6 3h12v18l-3-2-3 2-3-2-3 2zm3 5h6m-6 4h6m-6 4h4",
    user: "M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8zm-8 9a8 8 0 0 1 16 0",
    search: "M11 4a7 7 0 1 1 0 14 7 7 0 0 1 0-14zm10 17-5-5",
    pin: "M12 21s-7-6.3-7-11a7 7 0 0 1 14 0c0 4.7-7 11-7 11zm0-8.5a2.5 2.5 0 1 0 0-5 2.5 2.5 0 0 0 0 5z",
    clock: "M12 3a9 9 0 1 1 0 18 9 9 0 0 1 0-18zm0 4v5l3 2",
    spark: "M12 2l1.8 5.6L19.5 9l-5.7 1.6L12 16l-1.8-5.4L4.5 9l5.7-1.4zM19 15l.9 2.4 2.1.6-2.1.7L19 21l-.9-2.3-2.1-.7 2.1-.6z",
    back: "M15 5l-7 7 7 7",
    close: "M6 6l12 12M18 6 6 18",
    shield: "M12 3l8 3v6c0 4.5-3.4 8.3-8 9-4.6-.7-8-4.5-8-9V6z",
    filter: "M4 6h16M7 12h10m-7 6h4",
    mic: "M12 14a3 3 0 0 0 3-3V5a3 3 0 0 0-6 0v6a3 3 0 0 0 3 3zm6-3a6 6 0 0 1-12 0m6 6v4",
    send: "M4 12 20 4l-6 16-3-7z",
    users: "M9 11a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7zm-6 9a6 6 0 0 1 12 0m2-9a3 3 0 1 0 0-6m3 15a5 5 0 0 0-4-5",
    bike: "M5 17a3 3 0 1 0 0 .01M19 17a3 3 0 1 0 0 .01M5 17l4-8h5l3 8M12 9l-2-3H8m6 0h3",
    check: "M5 12l4 4 10-10",
    plug: "M9 3v5m6-5v5M7 8h10v3a5 5 0 0 1-10 0zm5 8v5",
  };
  return (
    <svg viewBox="0 0 24 24" width={size} height={size} fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
      <path d={paths[name] ?? ""} />
    </svg>
  );
}

export function AddControl({ dish, size = "md" }: { dish: Dish; size?: "md" | "sm" }) {
  const { qtyOf, addDish, setQty } = useSession();
  const qty = qtyOf(dish.dish_id);
  if (!dish.safe_for_user) {
    return (
      <span className={`add-ctl blocked ${size}`} title={dish.unsafe_reasons.join("; ")}>
        Not for you
      </span>
    );
  }
  if (qty === 0) {
    return (
      <button className={`add-ctl ${size}`} onClick={() => addDish(dish)}>
        ADD
        <span className="plus">+</span>
      </button>
    );
  }
  return (
    <span className={`add-ctl stepper ${size}`}>
      <button onClick={() => setQty(dish.dish_id, qty - 1)} aria-label="Remove one">
        −
      </button>
      <span>{qty}</span>
      <button onClick={() => addDish(dish)} aria-label="Add one">
        +
      </button>
    </span>
  );
}

export function DishRow({ dish }: { dish: Dish }) {
  return (
    <article className={`dish-row ${dish.safe_for_user ? "" : "unsafe"}`}>
      <div className="dish-info">
        <div className="row tight">
          <VegMark type={dish.veg_type} />
          {dish.rating >= 4.5 && <span className="badge orange">Bestseller</span>}
          {dish.jain_friendly && <span className="badge green">Jain</span>}
        </div>
        <h4>{dish.name}</h4>
        <div className="price">{rupees(dish.price)}</div>
        <div className="dish-meta">
          <span className="dish-rating">★ {dish.rating.toFixed(1)}</span>
          <Spice level={dish.spice_level} />
          <span className="muted tiny">~{dish.eta_minutes} min</span>
        </div>
        {dish.allergens.length > 0 && (
          <div className="dish-tags">
            {dish.allergens.map((a) => (
              <span key={a} className={`tag ${dish.unsafe_reasons.some((r) => r.includes(allergenLabel(a))) ? "warn" : ""}`}>
                {allergenLabel(a)}
              </span>
            ))}
          </div>
        )}
        {!dish.safe_for_user && <p className="unsafe-reason">Hidden from your orders: {dish.unsafe_reasons.join("; ")}</p>}
      </div>
      <div className="dish-visual">
        <FoodImage name={dish.name} seed={dish.dish_id} className="dish-img" />
        <AddControl dish={dish} />
      </div>
    </article>
  );
}

export function RestaurantCard({ r, showMatches = false }: { r: RestaurantHit; showMatches?: boolean }) {
  const eta = r.min_eta_minutes;
  return (
    <Link to={`/r/${r.restaurant_id}`} className={`rest-card ${r.is_open ? "" : "closed"}`}>
      <div className="rest-media">
        <RestaurantArt id={r.restaurant_id} cuisine={r.cuisine} dishes={r.signature_dishes ?? r.matching_dishes.map((d) => d.name)} className="rest-art" />
        <div className="rest-media-shade" />
        {r.cost_for_one && <span className="rest-offer">{rupees(r.cost_for_one)} for one</span>}
        {!r.is_open && <span className="rest-closed">Closed today</span>}
      </div>
      <div className="rest-body">
        <div className="rest-title">
          <h3>{r.name}</h3>
          <Rating value={r.rating} />
        </div>
        <div className="rest-sub">
          <span>{r.cuisine}</span>
          <span className="dot">•</span>
          <span>{eta ? `${eta}–${eta + 5} min` : `${r.travel_minutes}+ min`}</span>
          <span className="dot">•</span>
          <span>{r.distance_km} km</span>
        </div>
        {showMatches && r.matching_dishes.length > 0 && (
          <div className="rest-matches">
            {r.matching_dishes.slice(0, 3).map((d) => (
              <span key={d.dish_id} className="match">
                <VegMark type={d.veg_type} /> {d.name} · {rupees(d.price)}
              </span>
            ))}
          </div>
        )}
        {r.excluded_for_user && r.excluded_for_user.count > 0 && (
          <div className="rest-safety">
            <Icon name="shield" size={14} /> {r.excluded_for_user.count} dish{r.excluded_for_user.count === 1 ? "" : "es"} hidden for your diet/allergies
          </div>
        )}
      </div>
    </Link>
  );
}

export function CuisineTile({ name, dish, active, onClick }: { name: string; dish: string; active?: boolean; onClick?: () => void }) {
  return (
    <button className={`cuisine-tile ${active ? "on" : ""}`} onClick={onClick}>
      <span className="cuisine-img">
        <DishArt name={dish} rounded={999} />
      </span>
      <span>{name}</span>
    </button>
  );
}

export function EmptyState({ title, text, action }: { title: string; text: string; action?: React.ReactNode }) {
  return (
    <div className="empty-state">
      <div className="empty-art">
        <DishArt name="Veg Thali" rounded={999} />
      </div>
      <h3>{title}</h3>
      <p className="muted">{text}</p>
      {action}
    </div>
  );
}
