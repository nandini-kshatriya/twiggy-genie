import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { api, ApiError, fetchCart, post, setToken, subscribeLive } from "./api";
import type { Cart, Order, Profile } from "./types";

type ToastKind = "info" | "error" | "success";
interface Toast {
  id: number;
  text: string;
  kind: ToastKind;
}

interface PendingSwitch {
  dish_id: string;
  quantity: number;
  name: string;
}

export interface SessionValue {
  profile: Profile;
  setProfile: (p: Profile) => void;
  cart: Cart | null;
  setCart: (c: Cart) => void;
  orders: Record<string, Order>;
  upsertOrder: (o: Order) => void;
  qtyOf: (dishId: string) => number;
  addDish: (dish: { dish_id: string; name: string }, quantity?: number) => Promise<boolean>;
  setQty: (dishId: string, quantity: number, addedBy?: string) => Promise<void>;
  toast: (text: string, kind?: ToastKind) => void;
  signOut: () => void;
}

const Ctx = createContext<SessionValue | null>(null);

export function useSession() {
  const v = useContext(Ctx);
  if (!v) throw new Error("useSession outside SessionProvider");
  return v;
}

export function SessionProvider({ profile: initial, onSignOut, children }: { profile: Profile; onSignOut: () => void; children: ReactNode }) {
  const [profile, setProfile] = useState(initial);
  const [cart, setCart] = useState<Cart | null>(null);
  const [orders, setOrders] = useState<Record<string, Order>>({});
  const [toasts, setToasts] = useState<Toast[]>([]);
  const [pendingSwitch, setPendingSwitch] = useState<PendingSwitch | null>(null);
  const nextToast = useRef(1);

  const toast = useCallback((text: string, kind: ToastKind = "info") => {
    const id = nextToast.current++;
    setToasts((t) => [...t, { id, text, kind }]);
    setTimeout(() => setToasts((t) => t.filter((x) => x.id !== id)), 4200);
  }, []);

  const upsertOrder = useCallback((o: Order) => setOrders((prev) => ({ ...prev, [o.order_id]: o })), []);

  useEffect(() => {
    fetchCart().then(setCart).catch(() => {});
    return subscribeLive((e) => {
      if (e.type === "cart") setCart(e.data);
      else upsertOrder(e.data);
    });
  }, [upsertOrder]);

  const qtyOf = useCallback(
    (dishId: string) => cart?.items.filter((i) => i.dish_id === dishId && !i.added_by).reduce((n, i) => n + i.quantity, 0) ?? 0,
    [cart],
  );

  const addDish = useCallback(
    async (dish: { dish_id: string; name: string }, quantity = 1, replace = false) => {
      try {
        setCart(await post<Cart>("/api/cart/items", { dish_id: dish.dish_id, quantity, replace_cart: replace }));
        return true;
      } catch (e) {
        const err = e as ApiError;
        if (err.code === "CART_HAS_OTHER_RESTAURANT") {
          setPendingSwitch({ dish_id: dish.dish_id, quantity, name: dish.name });
        } else {
          toast(err.message, "error");
        }
        return false;
      }
    },
    [toast],
  );

  const setQty = useCallback(
    async (dishId: string, quantity: number, addedBy = "") => {
      try {
        setCart(await api<Cart>(`/api/cart/items/${dishId}`, { method: "PATCH", body: JSON.stringify({ quantity, added_by: addedBy }) }));
      } catch (e) {
        toast((e as Error).message, "error");
      }
    },
    [toast],
  );

  const signOut = useCallback(() => {
    setToken(null);
    onSignOut();
  }, [onSignOut]);

  const value = useMemo<SessionValue>(
    () => ({ profile, setProfile, cart, setCart, orders, upsertOrder, qtyOf, addDish: (d, q) => addDish(d, q), setQty, toast, signOut }),
    [profile, cart, orders, upsertOrder, qtyOf, addDish, setQty, toast, signOut],
  );

  return (
    <Ctx.Provider value={value}>
      {children}
      <div className="toasts" aria-live="polite">
        {toasts.map((t) => (
          <div key={t.id} className={`toast ${t.kind}`}>
            {t.text}
          </div>
        ))}
      </div>
      {pendingSwitch && (
        <div className="sheet-backdrop" onClick={() => setPendingSwitch(null)}>
          <div className="sheet" role="dialog" aria-modal onClick={(e) => e.stopPropagation()}>
            <h3>Start a new cart?</h3>
            <p className="muted">
              Your cart has dishes from {cart?.restaurant?.name}. A cart holds one restaurant, so adding {pendingSwitch.name} will clear it.
            </p>
            <div className="sheet-actions">
              <button className="btn ghost" onClick={() => setPendingSwitch(null)}>Keep current cart</button>
              <button
                className="btn primary"
                onClick={async () => {
                  const p = pendingSwitch;
                  setPendingSwitch(null);
                  if (await addDish({ dish_id: p.dish_id, name: p.name }, p.quantity, true)) toast(`Started a new cart with ${p.name}`, "success");
                }}
              >
                Start new cart
              </button>
            </div>
          </div>
        </div>
      )}
    </Ctx.Provider>
  );
}
