import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { DishArt } from "../art/DishArt";
import { Icon, Logo } from "../components/ui";
import { CUISINES } from "../lib/format";

const CITIES = ["Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Chennai", "Pune"];
const EXAMPLES = [
  "Something spicy under ₹300 in 30 minutes",
  "Chicken biryani for two",
  "Kuch teekha chahiye 300 ke andar",
  "A light Jain lunch",
];

export default function LandingPage() {
  const navigate = useNavigate();
  const [prompt, setPrompt] = useState("");

  const go = (text: string) => {
    const next = text.trim() ? `/genie?q=${encodeURIComponent(text.trim())}` : "/";
    navigate(`/login?next=${encodeURIComponent(next)}`);
  };

  return (
    <div className="landing">
      <header className="landing-nav container">
        <Logo />
        <nav>
          <a href="#how">How it works</a>
          <a href="#assistants">For AI assistants</a>
          <Link to="/login" className="btn ghost sm">
            Sign in
          </Link>
          <Link to="/signup" className="btn primary sm">
            Get started
          </Link>
        </nav>
      </header>

      <section className="hero container">
        <div className="hero-copy">
          <span className="badge genie">
            <Icon name="spark" size={14} /> Meet Genie, your food ordering assistant
          </span>
          <h1>
            Hungry? Just <span className="hl">say it.</span>
          </h1>
          <p className="hero-sub">
            Tell Genie what you feel like, with a budget, a deadline or an allergy. It finds the dish, checks it against your diet,
            shows you the cart and orders only when you say yes.
          </p>
          <form
            className="hero-ask"
            onSubmit={(e) => {
              e.preventDefault();
              go(prompt);
            }}
          >
            <Icon name="spark" size={20} />
            <input value={prompt} onChange={(e) => setPrompt(e.target.value)} placeholder="Try: something spicy under ₹300 in 30 minutes" aria-label="What would you like?" />
            <button className="btn primary">Ask Genie</button>
          </form>
          <div className="chips hero-examples">
            {EXAMPLES.map((x) => (
              <button key={x} className="chip" onClick={() => go(x)}>
                {x}
              </button>
            ))}
          </div>
          <p className="hero-cities muted small">
            <Icon name="pin" size={14} /> Delivering across {CITIES.join(" · ")}
          </p>
        </div>

        <div className="hero-visual" aria-hidden>
          <div className="hero-plate p1">
            <DishArt name="Hyderabadi Chicken Biryani" rounded={999} />
          </div>
          <div className="hero-plate p2">
            <DishArt name="Masala Dosa" rounded={999} />
          </div>
          <div className="hero-plate p3">
            <DishArt name="Paneer Butter Masala" rounded={999} />
          </div>
          <div className="hero-chat">
            <div className="hc-user">spicy veg dinner under ₹300, no peanuts</div>
            <div className="hc-genie">
              <span className="hc-avatar">
                <Icon name="spark" size={14} />
              </span>
              <div>
                <strong>Mysore Masala Dosa · ₹272</strong>
                <span>Spice 4/5 · veg · peanut-free · 23 min</span>
                <span className="hc-confirm">Shall I place it?</span>
              </div>
            </div>
          </div>
        </div>
      </section>

      <section className="stats container">
        <div>
          <strong>120</strong>
          <span>restaurants</span>
        </div>
        <div>
          <strong>3,000</strong>
          <span>dishes</span>
        </div>
        <div>
          <strong>6</strong>
          <span>cities</span>
        </div>
        <div>
          <strong>7</strong>
          <span>allergens checked on every dish</span>
        </div>
      </section>

      <section className="container section">
        <h2>What's on your mind?</h2>
        <div className="cuisine-grid">
          {CUISINES.map((c) => (
            <button key={c.name} className="cuisine-tile" onClick={() => navigate("/login")}>
              <span className="cuisine-img">
                <DishArt name={c.dish} rounded={999} />
              </span>
              <span>{c.name}</span>
            </button>
          ))}
        </div>
      </section>

      <section className="container section" id="how">
        <h2>Ordering, minus the scrolling</h2>
        <div className="how-grid">
          <article className="how-card">
            <span className="how-num">1</span>
            <h3>Say what you want</h3>
            <p className="muted">
              In English, Hinglish or by voice. “Chicken biryani for two”, “something light”, “dessert under ₹150”. Change your mind
              mid-way: “make it two”, “swap the paneer for something less spicy”.
            </p>
          </article>
          <article className="how-card">
            <span className="how-num">2</span>
            <h3>Genie checks everything</h3>
            <p className="muted">
              Your diet and allergies are hard rules, not suggestions. Dishes that break them are never added. Price limits and delivery
              time are respected.
            </p>
          </article>
          <article className="how-card">
            <span className="how-num">3</span>
            <h3>You confirm, it orders</h3>
            <p className="muted">
              You always see the cart first. Nothing is ordered without your yes, and big orders above ₹2,000 get a second check. Then
              track it live.
            </p>
          </article>
        </div>
      </section>

      <section className="container section safety-band">
        <div>
          <span className="badge green">
            <Icon name="shield" size={14} /> Safety built in
          </span>
          <h2>Allergies are enforced by the server, not by a prompt.</h2>
          <p className="muted">
            Every path that adds food to your cart, whether the website, Genie or an outside AI assistant, goes through the same checks.
            Restaurant text that tries to instruct an AI is stripped before any assistant sees it.
          </p>
        </div>
        <ul className="safety-list">
          <li>
            <Icon name="check" /> Diet: veg, Jain, eggetarian or non-veg
          </li>
          <li>
            <Icon name="check" /> 7 allergens, plus any you add
          </li>
          <li>
            <Icon name="check" /> One-time confirmation code for every order
          </li>
          <li>
            <Icon name="check" /> Second confirmation above ₹2,000 or your budget
          </li>
        </ul>
      </section>

      <section className="container section assistants" id="assistants">
        <div>
          <span className="badge orange">
            <Icon name="plug" size={14} /> Model Context Protocol
          </span>
          <h2>Order Twiggy from the AI assistant you already use.</h2>
          <p className="muted">
            Twiggy's menu, cart and orders are available as MCP tools. Connect Claude, ChatGPT, Cursor or any MCP client with a personal
            token, and the same rules apply.
          </p>
          <Link to="/signup" className="btn genie">
            Get a token
          </Link>
        </div>
        <pre>{`POST /mcp   Authorization: Bearer twg_…

search_restaurants  get_menu  add_to_cart
view_cart  preview_order  place_order
track_order  cancel_order`}</pre>
      </section>

      <section className="container section cta-band">
        <h2>Try it with a demo account</h2>
        <p>Three ready-made profiles with different diets and allergies. No sign-up needed.</p>
        <Link to="/login" className="btn primary lg">
          Open the demo
        </Link>
      </section>

      <footer className="landing-footer">
        <div className="container">
          <Logo />
          <p className="muted small">Twiggy Genie · food delivery in Bengaluru, Mumbai, Delhi, Hyderabad, Chennai and Pune.</p>
        </div>
      </footer>
    </div>
  );
}
