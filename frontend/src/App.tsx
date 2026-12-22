import { useCallback, useEffect, useState } from "react";
import { Navigate, Route, Routes, useLocation } from "react-router-dom";
import Shell from "./components/Shell";
import { fetchProfile, getToken, setToken } from "./lib/api";
import { SessionProvider } from "./lib/session";
import type { Profile } from "./lib/types";
import AuthPage from "./pages/AuthPage";
import CartPage from "./pages/CartPage";
import GeniePage from "./pages/GeniePage";
import GroupPage from "./pages/GroupPage";
import HomePage from "./pages/HomePage";
import LandingPage from "./pages/LandingPage";
import OrderDetailPage from "./pages/OrderDetailPage";
import OrdersPage from "./pages/OrdersPage";
import ProfilePage from "./pages/ProfilePage";
import RestaurantPage from "./pages/RestaurantPage";

function ScrollToTop() {
  const { pathname } = useLocation();
  useEffect(() => {
    window.scrollTo(0, 0);
  }, [pathname]);
  return null;
}

export default function App() {
  const [profile, setProfile] = useState<Profile | null>(null);
  const [loading, setLoading] = useState(Boolean(getToken()));

  useEffect(() => {
    if (!getToken()) return;
    fetchProfile()
      .then(setProfile)
      .catch(() => setToken(null))
      .finally(() => setLoading(false));
  }, []);

  const signOut = useCallback(() => setProfile(null), []);

  if (loading) {
    return (
      <div className="splash">
        <div className="splash-dot" />
      </div>
    );
  }

  if (!profile) {
    return (
      <>
        <ScrollToTop />
        <Routes>
          <Route path="/" element={<LandingPage />} />
          <Route path="/login" element={<AuthPage mode="login" onSignedIn={setProfile} />} />
          <Route path="/signup" element={<AuthPage mode="signup" onSignedIn={setProfile} />} />
          <Route path="/g/:code" element={<GroupPage />} />
          <Route path="*" element={<Navigate to="/login" replace />} />
        </Routes>
      </>
    );
  }

  return (
    <SessionProvider profile={profile} onSignOut={signOut}>
      <ScrollToTop />
      <Routes>
        <Route path="/g/:code" element={<GroupPage />} />
        <Route
          path="*"
          element={
            <Shell>
              <Routes>
                <Route path="/" element={<HomePage />} />
                <Route path="/r/:id" element={<RestaurantPage />} />
                <Route path="/genie" element={<GeniePage />} />
                <Route path="/cart" element={<CartPage />} />
                <Route path="/orders" element={<OrdersPage />} />
                <Route path="/orders/:id" element={<OrderDetailPage />} />
                <Route path="/profile" element={<ProfilePage />} />
                <Route path="/login" element={<Navigate to="/" replace />} />
                <Route path="/signup" element={<Navigate to="/" replace />} />
                <Route path="*" element={<Navigate to="/" replace />} />
              </Routes>
            </Shell>
          }
        />
      </Routes>
    </SessionProvider>
  );
}
