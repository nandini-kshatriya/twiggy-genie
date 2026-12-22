import hashlib
import json

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import settings
from ..geo import eta_minutes
from ..guardrails import check_dish, normalize_allergens
from ..models import Cart, CartItem
from .catalog import catalog, distance_to, ensure_can_order, open_status
from .context import UserContext
from .errors import Conflict, DomainError
from .events import bus

MAX_CART_LINES = 30


def get_cart(session: Session, user_id: int, lock: bool = False) -> Cart:
    stmt = select(Cart).where(Cart.user_id == user_id)
    if lock and session.bind.dialect.name != "sqlite":
        stmt = stmt.with_for_update()
    cart = session.scalars(stmt).first()
    if cart is None:
        cart = Cart(user_id=user_id, version=0)
        session.add(cart)
        session.flush()
    return cart


def _bump(cart: Cart) -> None:
    cart.version = (cart.version or 0) + 1
    if not cart.items:
        cart.restaurant_id = None


def fingerprint(cart_view: dict, user: UserContext) -> str:
    payload = {
        "restaurant": cart_view["restaurant_id"],
        "items": sorted((i["dish_id"], i["quantity"], i["unit_price"], i["added_by"]) for i in cart_view["items"]),
        "address": user.address(),
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()


def view_cart(session: Session, user: UserContext, cart: Cart | None = None) -> dict:
    cart = cart or get_cart(session, user.user_id)
    items = []
    subtotal = 0
    max_prep = 0
    warnings: list[str] = []
    for line in cart.items:
        d = catalog.dish(line.dish_id)
        line_total = d.price * line.quantity
        subtotal += line_total
        max_prep = max(max_prep, d.prep_minutes)
        verdict = check_dish(d, user.effective_diet, user.avoid)
        if not verdict.ok:
            warnings.append(f"{d.name} is not safe for you ({'; '.join(verdict.reasons)}). Remove it before ordering.")
        items.append(
            {
                "dish_id": d.id,
                "name": d.name,
                "unit_price": d.price,
                "quantity": line.quantity,
                "line_total": line_total,
                "veg_type": d.veg_type,
                "spice_level": d.spice_level,
                "allergens": list(d.allergens),
                "added_by": line.added_by or "",
            }
        )
    restaurant = None
    eta = None
    if cart.restaurant_id and items:
        r = catalog.restaurant(cart.restaurant_id)
        can_order, why = open_status(r)
        if not can_order:
            warnings.append(f"{r.name} is {why}; this cart cannot be ordered.")
        eta = eta_minutes(max_prep, distance_to(user, r))
        restaurant = {"restaurant_id": r.id, "name": r.name, "cuisine": r.cuisine, "is_open": can_order}
    delivery_fee = 0
    total = subtotal + delivery_fee
    if items and total > user.budget:
        warnings.append(f"Total ₹{total} is above your default budget of ₹{user.budget}.")
    if total > settings.high_value_threshold:
        warnings.append(
            f"Total ₹{total} is above ₹{settings.high_value_threshold}; ordering needs an explicit amount confirmation."
        )
    return {
        "restaurant_id": cart.restaurant_id if items else None,
        "restaurant": restaurant,
        "items": items,
        "item_count": sum(i["quantity"] for i in items),
        "subtotal": subtotal,
        "delivery_fee": delivery_fee,
        "total": total,
        "eta_minutes": eta,
        "budget": user.budget,
        "share_code": cart.share_code,
        "version": cart.version,
        "warnings": warnings,
    }


def _publish(session: Session, user: UserContext, cart: Cart) -> dict:
    session.flush()
    session.refresh(cart)
    view = view_cart(session, user, cart)
    bus.publish(user.user_id, "cart", view)
    return view


def add_item(
    session: Session,
    user: UserContext,
    dish_id: str,
    quantity: int = 1,
    replace_cart: bool = False,
    added_by: str = "",
    guest_allergens: list[str] | None = None,
) -> dict:
    if quantity < 1 or quantity > settings.max_item_quantity:
        raise DomainError("INVALID_QUANTITY", f"Quantity must be between 1 and {settings.max_item_quantity}.")
    d = catalog.dish(dish_id)
    r = catalog.restaurant(d.restaurant_id)
    ensure_can_order(r)

    verdict = check_dish(d, user.effective_diet, user.avoid | set(normalize_allergens(guest_allergens)))
    if not verdict.ok:
        code = "ALLERGEN_BLOCKED" if verdict.allergen_hits else "DIET_BLOCKED"
        raise DomainError(
            code,
            f"Not added: {d.name} ({d.id}): {'; '.join(verdict.reasons)}. Pick a different dish.",
            dish_id=d.id,
            reasons=list(verdict.reasons),
        )

    cart = get_cart(session, user.user_id, lock=True)
    if cart.items and cart.restaurant_id and cart.restaurant_id != r.id:
        if not replace_cart:
            current = catalog.restaurant(cart.restaurant_id)
            raise Conflict(
                "CART_HAS_OTHER_RESTAURANT",
                f"Your cart has items from {current.name} ({current.id}). A cart holds one restaurant; "
                "call add_to_cart with replace_cart=true to start a new cart.",
                current_restaurant_id=current.id,
            )
        cart.items.clear()
        session.flush()

    existing = next((i for i in cart.items if i.dish_id == d.id and (i.added_by or "") == added_by), None)
    if existing:
        new_qty = existing.quantity + quantity
        if new_qty > settings.max_item_quantity:
            raise DomainError("INVALID_QUANTITY", f"At most {settings.max_item_quantity} of one dish per order.")
        existing.quantity = new_qty
    else:
        if len(cart.items) >= MAX_CART_LINES:
            raise DomainError("CART_FULL", "Cart is full.")
        cart.items.append(CartItem(dish_id=d.id, quantity=quantity, added_by=added_by))
    cart.restaurant_id = r.id
    _bump(cart)
    return _publish(session, user, cart)


def set_quantity(session: Session, user: UserContext, dish_id: str, quantity: int, added_by: str | None = None) -> dict:
    if quantity < 0 or quantity > settings.max_item_quantity:
        raise DomainError("INVALID_QUANTITY", f"Quantity must be between 0 and {settings.max_item_quantity}.")
    d = catalog.dish(dish_id)
    cart = get_cart(session, user.user_id, lock=True)
    lines = [i for i in cart.items if i.dish_id == d.id and (added_by is None or (i.added_by or "") == added_by)]
    if not lines:
        raise DomainError("NOT_IN_CART", f"{d.name} ({d.id}) is not in the cart.")
    if quantity == 0:
        for line in lines:
            cart.items.remove(line)
    else:
        lines[0].quantity = quantity
        for extra in lines[1:]:
            cart.items.remove(extra)
    _bump(cart)
    return _publish(session, user, cart)


def clear(session: Session, user: UserContext) -> dict:
    cart = get_cart(session, user.user_id, lock=True)
    cart.items.clear()
    _bump(cart)
    return _publish(session, user, cart)
