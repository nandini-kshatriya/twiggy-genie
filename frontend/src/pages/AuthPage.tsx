import { useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { DishArt } from "../art/DishArt";
import ProfileFields, { type ProfileDraft } from "../components/ProfileFields";
import { Logo } from "../components/ui";
import { post, setToken } from "../lib/api";
import type { Profile } from "../lib/types";

const DEMOS = [
  { email: "asha@demo.twiggy.app", name: "Asha", detail: "Vegetarian · peanut allergy · Bengaluru", dish: "Masala Dosa" },
  { email: "kabir@demo.twiggy.app", name: "Kabir", detail: "Non-veg · shellfish allergy · Mumbai", dish: "Butter Chicken" },
  { email: "meera@demo.twiggy.app", name: "Meera", detail: "Jain · gluten-free · Delhi", dish: "Millet Khichdi" },
];
const DEMO_PASSWORD = "twiggy-demo-123";

export default function AuthPage({ mode, onSignedIn }: { mode: "login" | "signup"; onSignedIn: (p: Profile) => void }) {
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const next = params.get("next") || "/";
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [name, setName] = useState("");
  const [draft, setDraft] = useState<ProfileDraft>({ diet: "veg", allergens: [], city: "Bengaluru", budget: 500, address_line: "" });
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(override?: { email: string; password: string }) {
    setBusy(true);
    setError(null);
    try {
      const creds = override ?? { email, password };
      const res =
        mode === "signup" && !override
          ? await post<{ token: string; user: Profile }>("/api/auth/signup", { ...creds, name, ...draft })
          : await post<{ token: string; user: Profile }>("/api/auth/login", creds);
      setToken(res.token);
      onSignedIn(res.user);
      navigate(next.startsWith("/") ? next : "/", { replace: true });
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  const keep = next !== "/" ? `?next=${encodeURIComponent(next)}` : "";

  return (
    <div className="auth">
      <aside className="auth-art" aria-hidden>
        <Link to="/" className="auth-logo">
          <Logo light />
        </Link>
        <div className="auth-plates">
          <DishArt name="Hyderabadi Chicken Biryani" rounded={999} className="ap a1" />
          <DishArt name="Gulab Jamun" rounded={999} className="ap a2" />
          <DishArt name="Pani Puri" rounded={999} className="ap a3" />
        </div>
        <div className="auth-quote">
          <h2>Your cravings, understood.</h2>
          <p>Diet and allergies checked on every dish, every time.</p>
        </div>
      </aside>

      <section className="auth-panel">
        <div className="auth-box">
          <Link to="/" className="auth-mobile-logo">
            <Logo />
          </Link>
          <h1 className="auth-title">{mode === "login" ? "Welcome back" : "Create your account"}</h1>
          <p className="muted">
            {mode === "login" ? (
              <>
                New to Twiggy? <Link to={`/signup${keep}`} className="link">Create an account</Link>
              </>
            ) : (
              <>
                Already have one? <Link to={`/login${keep}`} className="link">Sign in</Link>
              </>
            )}
          </p>

          {mode === "login" && (
            <div className="demo-list">
              <p className="small strong">Continue with a demo profile</p>
              {DEMOS.map((d) => (
                <button key={d.email} className="demo-card" disabled={busy} onClick={() => submit({ email: d.email, password: DEMO_PASSWORD })}>
                  <span className="demo-img">
                    <DishArt name={d.dish} rounded={999} />
                  </span>
                  <span>
                    <strong>{d.name}</strong>
                    <small>{d.detail}</small>
                  </span>
                  <span className="demo-go">→</span>
                </button>
              ))}
              <div className="or">
                <span>or with email</span>
              </div>
            </div>
          )}

          <form
            className="form-grid"
            onSubmit={(e) => {
              e.preventDefault();
              submit();
            }}
          >
            {mode === "signup" && (
              <label className="field">
                Name
                <input value={name} onChange={(e) => setName(e.target.value)} autoComplete="name" />
              </label>
            )}
            <label className="field">
              Email
              <input type="email" required value={email} onChange={(e) => setEmail(e.target.value)} autoComplete="email" />
            </label>
            <label className="field">
              Password
              <input
                type="password"
                required
                minLength={mode === "signup" ? 8 : 1}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                autoComplete={mode === "signup" ? "new-password" : "current-password"}
              />
            </label>
            {mode === "signup" && <ProfileFields value={draft} onChange={setDraft} />}
            {error && <p className="error-text">{error}</p>}
            <button className="btn primary lg block" disabled={busy}>
              {busy ? "Please wait…" : mode === "signup" ? "Create account" : "Sign in"}
            </button>
          </form>
        </div>
      </section>
    </div>
  );
}
