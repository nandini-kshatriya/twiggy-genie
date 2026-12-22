import { useEffect, useState, type ReactNode } from "react";
import { Link, NavLink, useLocation, useNavigate } from "react-router-dom";
import { rupees } from "../lib/format";
import { useSession } from "../lib/session";
import { Icon, Logo } from "./ui";

function Header() {
  const { profile, cart } = useSession();
  const navigate = useNavigate();
  const location = useLocation();
  const [q, setQ] = useState("");
  useEffect(() => {
    setQ(location.pathname === "/" ? (new URLSearchParams(location.search).get("q") ?? "") : "");
  }, [location.pathname, location.search]);
  const count = cart?.item_count ?? 0;
  const initials = (profile.name || profile.email).replace(/\(.*\)/, "").trim().slice(0, 1).toUpperCase();

  return (
    <header className="site-header">
      <div className="container header-inner">
        <Link to="/" className="header-logo" aria-label="Twiggy home">
          <Logo />
        </Link>
        <Link to="/profile" className="header-location" title="Delivery address">
          <Icon name="pin" size={18} />
          <span>
            <strong>{profile.address_line.split(",")[0]}</strong>
            <small>{profile.city}</small>
          </span>
        </Link>
        <form
          className="header-search"
          onSubmit={(e) => {
            e.preventDefault();
            navigate(q.trim() ? `/?q=${encodeURIComponent(q.trim())}` : "/");
          }}
        >
          <Icon name="search" size={18} />
          <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search for a dish or restaurant" aria-label="Search" />
        </form>
        <nav className="header-nav">
          <NavLink to="/genie" className="nav-genie">
            <Icon name="spark" size={18} /> Ask Genie
          </NavLink>
          <NavLink to="/orders">
            <Icon name="receipt" size={18} /> Orders
          </NavLink>
          <NavLink to="/cart" className="nav-cart">
            <Icon name="bag" size={18} /> Cart
            {count > 0 && <span className="count">{count}</span>}
          </NavLink>
          <NavLink to="/profile" className="avatar" aria-label="Account">
            {initials}
          </NavLink>
        </nav>
      </div>
    </header>
  );
}

function BottomNav() {
  const { cart } = useSession();
  const count = cart?.item_count ?? 0;
  const items = [
    { to: "/", label: "Home", icon: "home", end: true },
    { to: "/genie", label: "Genie", icon: "spark" },
    { to: "/cart", label: "Cart", icon: "bag", badge: count },
    { to: "/orders", label: "Orders", icon: "receipt" },
    { to: "/profile", label: "Account", icon: "user" },
  ];
  return (
    <nav className="bottom-nav" aria-label="Main">
      {items.map((i) => (
        <NavLink key={i.to} to={i.to} end={i.end} className={i.to === "/genie" ? "bn-genie" : ""}>
          <span className="bn-icon">
            <Icon name={i.icon} size={22} />
            {i.badge ? <span className="count">{i.badge}</span> : null}
          </span>
          <span>{i.label}</span>
        </NavLink>
      ))}
    </nav>
  );
}

/** Floating cart bar for mobile on browse pages. */
export function CartBar() {
  const { cart } = useSession();
  if (!cart || cart.item_count === 0) return null;
  return (
    <Link to="/cart" className="cart-bar">
      <span>
        <strong>
          {cart.item_count} item{cart.item_count === 1 ? "" : "s"} · {rupees(cart.total)}
        </strong>
        <small>from {cart.restaurant?.name}</small>
      </span>
      <span className="cart-bar-cta">
        View cart <Icon name="bag" size={18} />
      </span>
    </Link>
  );
}

export default function Shell({ children }: { children: ReactNode }) {
  const location = useLocation();
  const immersive = location.pathname.startsWith("/genie");
  return (
    <div className={`app ${immersive ? "immersive" : ""}`}>
      <Header />
      <main className="app-main">{children}</main>
      <BottomNav />
    </div>
  );
}
