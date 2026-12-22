import { useEffect, useMemo, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { CartBar } from "../components/Shell";
import { Chilli, CuisineTile, EmptyState, Icon, RestaurantCard } from "../components/ui";
import { api } from "../lib/api";
import { allergenLabel, CUISINES, DIET_LABEL } from "../lib/format";
import { useSession } from "../lib/session";
import type { SearchResult } from "../lib/types";

type Sort = "relevance" | "rating" | "eta" | "price";
const SORTS: { value: Sort; label: string }[] = [
  { value: "relevance", label: "Relevance" },
  { value: "rating", label: "Rating" },
  { value: "eta", label: "Delivery time" },
  { value: "price", label: "Cost: low to high" },
];

function greeting(name: string) {
  const h = new Date().getHours();
  const who = name ? `, ${name}` : "";
  if (h >= 5 && h < 11) return `Good morning${who}`;
  if (h >= 11 && h < 16) return `Good afternoon${who}`;
  if (h >= 16 && h < 22) return `Good evening${who}`;
  return `Hi${who}, up late?`;
}

export default function HomePage() {
  const { profile } = useSession();
  const navigate = useNavigate();
  const [params, setParams] = useSearchParams();
  const q = params.get("q") ?? "";
  const cuisine = params.get("cuisine") ?? "";
  const [sort, setSort] = useState<Sort>("relevance");
  const [vegOnly, setVegOnly] = useState(false);
  const [topRated, setTopRated] = useState(false);
  const [fast, setFast] = useState(false);
  const [budget, setBudget] = useState(false);
  const [spicy, setSpicy] = useState(false);
  const [showClosed, setShowClosed] = useState(false);
  const [data, setData] = useState<SearchResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [ask, setAsk] = useState("");
  const [prompts, setPrompts] = useState<string[]>([]);
  const [note, setNote] = useState<string | null>(null);

  const query = useMemo(() => {
    const p = new URLSearchParams({ sort, limit: "40" });
    if (q) p.set("q", q);
    if (cuisine) p.set("cuisine", cuisine);
    if (vegOnly) p.set("veg_only", "true");
    if (topRated) p.set("min_rating", "4");
    if (fast) p.set("max_eta", "30");
    if (budget) p.set("max_price", "250");
    if (spicy) p.set("min_spice", "4");
    if (showClosed) p.set("include_closed", "true");
    return p.toString();
  }, [q, cuisine, sort, vegOnly, topRated, fast, budget, spicy, showClosed]);

  useEffect(() => {
    let live = true;
    setData(null);
    setError(null);
    api<SearchResult>(`/api/restaurants?${query}`)
      .then((d) => live && setData(d))
      .catch((e) => live && setError(e.message));
    return () => {
      live = false;
    };
  }, [query]);

  useEffect(() => {
    api<{ prompts: string[]; note: string | null }>("/api/suggestions")
      .then((s) => {
        setPrompts(s.prompts);
        setNote(s.note);
      })
      .catch(() => {});
  }, []);

  const setCuisine = (c: string) => {
    const next = new URLSearchParams(params);
    if (c && c !== cuisine) next.set("cuisine", c);
    else next.delete("cuisine");
    setParams(next);
  };

  const firstName = (profile.name || "").split(" ")[0].replace(/\(.*/, "");
  const searching = Boolean(q);
  const filtersOn = vegOnly || topRated || fast || budget || spicy || showClosed || cuisine;

  return (
    <div className="home">
      <section className="container home-top">
        {!searching && (
          <div className="genie-hero">
            <div className="gh-copy">
              <p className="gh-hello">{greeting(firstName)}</p>
              <h1 className="gh-title">What would you like to eat?</h1>
              <form
                className="gh-ask"
                onSubmit={(e) => {
                  e.preventDefault();
                  if (ask.trim()) navigate(`/genie?q=${encodeURIComponent(ask.trim())}`);
                }}
              >
                <Icon name="spark" size={20} />
                <input value={ask} onChange={(e) => setAsk(e.target.value)} placeholder="Ask Genie: chicken biryani for two under ₹600" aria-label="Ask Genie" />
                <button className="btn genie">Ask</button>
              </form>
              <div className="chips scroll">
                {note && <span className="chip weather-chip">{note}</span>}
                {prompts.slice(0, 4).map((p) => (
                  <button key={p} className="chip" onClick={() => navigate(`/genie?q=${encodeURIComponent(p)}`)}>
                    {p}
                  </button>
                ))}
              </div>
            </div>
            <div className="gh-profile">
              <Icon name="shield" size={18} />
              <div>
                <strong>Ordering for your profile</strong>
                <span>
                  {DIET_LABEL[profile.diet]}
                  {profile.allergens.length ? ` · no ${profile.allergens.map(allergenLabel).join(", ")}` : " · no allergies set"} · budget ₹{profile.budget}
                </span>
              </div>
            </div>
          </div>
        )}

        {!searching && (
          <div className="section-head">
            <h2>What's on your mind?</h2>
          </div>
        )}
        {!searching && (
          <div className="cuisine-rail">
            {CUISINES.map((c) => (
              <CuisineTile key={c.name} name={c.name} dish={c.dish} active={cuisine === c.name} onClick={() => setCuisine(c.name)} />
            ))}
          </div>
        )}

        <div className="section-head">
          <h2>
            {searching ? (
              <>
                Results for “{q}”
                <button className="btn text sm" onClick={() => setParams({})}>
                  Clear
                </button>
              </>
            ) : cuisine ? (
              `${cuisine} near you`
            ) : (
              `Restaurants delivering to ${profile.address_line.split(",")[0]}`
            )}
          </h2>
        </div>

        <div className="filter-bar">
          <label className="chip select-chip">
            <Icon name="filter" size={15} />
            <select value={sort} onChange={(e) => setSort(e.target.value as Sort)} aria-label="Sort">
              {SORTS.map((s) => (
                <option key={s.value} value={s.value}>
                  Sort: {s.label}
                </option>
              ))}
            </select>
          </label>
          <div className="chips scroll">
            {cuisine && (
              <button className="chip on" onClick={() => setCuisine("")}>
                {cuisine} <span className="x">✕</span>
              </button>
            )}
            <button className={`chip ${vegOnly ? "on" : ""}`} onClick={() => setVegOnly(!vegOnly)}>
              <span className="veg-mark" /> Pure veg
            </button>
            <button className={`chip ${topRated ? "on" : ""}`} onClick={() => setTopRated(!topRated)}>
              Rating 4.0+
            </button>
            <button className={`chip ${fast ? "on" : ""}`} onClick={() => setFast(!fast)}>
              Under 30 min
            </button>
            <button className={`chip ${budget ? "on" : ""}`} onClick={() => setBudget(!budget)}>
              Dishes under ₹250
            </button>
            <button className={`chip ${spicy ? "on" : ""}`} onClick={() => setSpicy(!spicy)}>
              <Chilli on /> Spicy
            </button>
            <button className={`chip ${showClosed ? "on" : ""}`} onClick={() => setShowClosed(!showClosed)}>
              Show closed
            </button>
          </div>
        </div>
      </section>

      <section className="container">
        {error && <div className="notice danger">{error}</div>}
        {!data && !error && (
          <div className="rest-grid">
            {Array.from({ length: 8 }, (_, i) => (
              <div key={i} className="skeleton rest-skel" />
            ))}
          </div>
        )}
        {data && data.results.length === 0 && (
          <EmptyState
            title="Nothing matches yet"
            text={searching ? "Try another dish name, or ask Genie to find something close." : "Try removing a filter."}
            action={
              searching ? (
                <button className="btn genie" onClick={() => navigate(`/genie?q=${encodeURIComponent(q)}`)}>
                  Ask Genie about “{q}”
                </button>
              ) : filtersOn ? null : undefined
            }
          />
        )}
        {data && data.results.length > 0 && (
          <>
            <p className="muted small results-meta">
              {data.results.length} restaurant{data.results.length === 1 ? "" : "s"}
              {data.excluded_unsafe_dishes > 0 && (
                <>
                  {" "}
                  · <Icon name="shield" size={13} /> {data.excluded_unsafe_dishes} dishes hidden because they don't fit your diet or allergies
                </>
              )}
            </p>
            <div className="rest-grid">
              {data.results.map((r) => (
                <RestaurantCard key={r.restaurant_id} r={r} showMatches={searching} />
              ))}
            </div>
          </>
        )}
      </section>
      <CartBar />
    </div>
  );
}
