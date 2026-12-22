import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { FoodImage } from "../art/FoodImage";
import { RestaurantArt } from "../art/RestaurantArt";
import { ALLERGENS } from "../components/ProfileFields";
import { Logo, Spice, VegMark } from "../components/ui";
import { allergenLabel, rupees } from "../lib/format";
import type { CartLine, Dish } from "../lib/types";

interface GroupView {
  host_name: string;
  city: string;
  host_diet: string;
  host_allergens: string[];
  restaurant?: { restaurant_id: string; name: string; cuisine: string; rating: number };
  menu?: Dish[];
  cart: { items: CartLine[]; total: number; item_count: number };
}

async function call<T>(path: string, body?: unknown): Promise<T> {
  const res = await fetch(path, body ? { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) } : {});
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.message ?? data.detail ?? "Request failed");
  return data as T;
}

export default function GroupPage() {
  const { code } = useParams();
  const [view, setView] = useState<GroupView | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [name, setName] = useState(() => {
    try {
      return localStorage.getItem("twiggy.guest") ?? "";
    } catch {
      return "";
    }
  });
  const [allergens, setAllergens] = useState<string[]>([]);

  const load = useCallback(() => call<GroupView>(`/api/group/${code}`).then(setView).catch((e) => setError(e.message)), [code]);
  useEffect(() => {
    load();
    const t = setInterval(load, 5000);
    return () => clearInterval(t);
  }, [load]);

  async function add(dish: Dish) {
    setError(null);
    if (!name.trim()) {
      setError("Enter your name first so the host knows what's yours.");
      return;
    }
    try {
      localStorage.setItem("twiggy.guest", name.trim());
    } catch {
      /* ignore */
    }
    try {
      const cart = await call<GroupView["cart"]>(`/api/group/${code}/items`, { guest_name: name, dish_id: dish.dish_id, quantity: 1, allergens });
      setView((v) => (v ? { ...v, cart } : v));
    } catch (e) {
      setError((e as Error).message);
    }
  }

  async function remove(dish_id: string) {
    try {
      const cart = await call<GroupView["cart"]>(`/api/group/${code}/remove`, { guest_name: name, dish_id });
      setView((v) => (v ? { ...v, cart } : v));
    } catch (e) {
      setError((e as Error).message);
    }
  }

  if (!view) {
    return (
      <div className="splash">
        {error ? (
          <div className="stack center">
            <p>{error}</p>
            <Link to="/" className="btn primary">
              Go to Twiggy
            </Link>
          </div>
        ) : (
          <div className="splash-dot" />
        )}
      </div>
    );
  }

  const mine = view.cart.items.filter((i) => i.added_by === name.trim());

  return (
    <div className="group-page">
      <header className="group-top">
        <div className="container row">
          <Link to="/">
            <Logo />
          </Link>
          <span className="spacer" />
          <span className="badge genie">Group order</span>
        </div>
      </header>
      <div className="container page-pad">
        <section className="group-hero card">
          {view.restaurant && (
            <span className="gh-art">
              <RestaurantArt id={view.restaurant.restaurant_id} cuisine={view.restaurant.cuisine} dishes={view.menu?.map((d) => d.name) ?? []} />
            </span>
          )}
          <div>
            <h1 className="page-title">
              {view.host_name}'s order{view.restaurant ? ` from ${view.restaurant.name}` : ""}
            </h1>
            <p className="muted">
              Add what you'd like; {view.host_name} reviews and places the order. Only dishes that fit the host's diet ({view.host_diet}
              {view.host_allergens.length ? `, no ${view.host_allergens.map(allergenLabel).join(", ")}` : ""}) are shown.
            </p>
          </div>
        </section>

        <section className="card pad guest-box">
          <label className="field">
            Your name
            <input value={name} onChange={(e) => setName(e.target.value)} maxLength={40} placeholder="e.g. Ravi" />
          </label>
          <fieldset>
            <legend>Your allergies (we'll block dishes that contain them)</legend>
            <div className="chips">
              {ALLERGENS.map((a) => (
                <button
                  type="button"
                  key={a}
                  className={`chip ${allergens.includes(a) ? "on danger" : ""}`}
                  onClick={() => setAllergens(allergens.includes(a) ? allergens.filter((x) => x !== a) : [...allergens, a])}
                >
                  {allergenLabel(a)}
                </button>
              ))}
            </div>
          </fieldset>
        </section>
        {error && <div className="notice danger">{error}</div>}

        <div className="group-grid">
          <section>
            <h3 className="list-head">Menu</h3>
            {!view.menu ? (
              <p className="muted">The host hasn't picked a restaurant yet.</p>
            ) : (
              <div className="group-menu">
                {view.menu.map((d) => {
                  const blocked = d.allergens.filter((a) => allergens.includes(a));
                  return (
                    <article key={d.dish_id} className={`dish-row ${blocked.length ? "unsafe" : ""}`}>
                      <div className="dish-info">
                        <VegMark type={d.veg_type} />
                        <h4>{d.name}</h4>
                        <div className="price">{rupees(d.price)}</div>
                        <div className="dish-meta">
                          <Spice level={d.spice_level} />
                          {d.allergens.map((a) => (
                            <span key={a} className={`tag ${blocked.includes(a) ? "warn" : ""}`}>
                              {allergenLabel(a)}
                            </span>
                          ))}
                        </div>
                      </div>
                      <div className="dish-visual">
                        <FoodImage name={d.name} seed={d.dish_id} className="dish-img" />
                        {blocked.length ? (
                          <span className="add-ctl blocked">Not for you</span>
                        ) : (
                          <button className="add-ctl" onClick={() => add(d)}>
                            ADD<span className="plus">+</span>
                          </button>
                        )}
                      </div>
                    </article>
                  );
                })}
              </div>
            )}
          </section>
          <aside>
            <section className="card pad group-cart">
              <h3>In the cart</h3>
              <ul className="side-lines">
                {view.cart.items.map((i) => (
                  <li key={i.dish_id + i.added_by}>
                    <span>
                      {i.quantity}× {i.name} <em className="muted tiny">· {i.added_by || view.host_name}</em>
                    </span>
                    <span>{rupees(i.line_total)}</span>
                  </li>
                ))}
              </ul>
              <div className="side-total">
                <span>Total</span>
                <strong>{rupees(view.cart.total)}</strong>
              </div>
              {mine.length > 0 && (
                <div className="chips">
                  {mine.map((i) => (
                    <button key={i.dish_id} className="chip" onClick={() => remove(i.dish_id)}>
                      Remove {i.name} ✕
                    </button>
                  ))}
                </div>
              )}
            </section>
          </aside>
        </div>
      </div>
    </div>
  );
}
