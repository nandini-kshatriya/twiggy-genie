"""Preview → place → track → cancel.

The confirmation id is the only way to place an order. It is minted by
`preview_order`, bound to the exact cart contents and delivery address it was
shown for, expires after PREVIEW_TTL_SECONDS and can be used once. None of
this depends on an agent following its prompt.
"""

import secrets
from datetime import datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from ..config import settings
from ..guardrails import check_dish
from ..models import Order, OrderEvent, OrderItem, OrderPreview, as_utc, utcnow
from .cart import fingerprint, get_cart, view_cart
from .catalog import catalog, ensure_can_order
from .context import UserContext
from .errors import Conflict, DomainError, NotFound
from .events import bus

LIFECYCLE = ["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"]
TERMINAL = {"DELIVERED", "CANCELLED"}
CANCELLABLE = {"PLACED", "ACCEPTED"}


def _assert_orderable(cart_view: dict, user: UserContext) -> None:
    if not cart_view["items"]:
        raise DomainError("CART_EMPTY", "The cart is empty. Add dishes with add_to_cart first.")
    ensure_can_order(catalog.restaurant(cart_view["restaurant_id"]))
    for item in cart_view["items"]:
        verdict = check_dish(catalog.dish(item["dish_id"]), user.effective_diet, user.avoid)
        if not verdict.ok:
            raise DomainError(
                "UNSAFE_ITEM_IN_CART",
                f"{item['name']}: {'; '.join(verdict.reasons)}. Remove it before ordering.",
                dish_id=item["dish_id"],
            )


def _amount_checks(total: int, user: UserContext) -> list[str]:
    reasons = []
    if total > settings.high_value_threshold:
        reasons.append(f"total ₹{total} is above ₹{settings.high_value_threshold}")
    if total > user.budget:
        reasons.append(f"total ₹{total} is above the user's budget of ₹{user.budget}")
    return reasons


def preview_order(session: Session, user: UserContext) -> dict:
    cart = get_cart(session, user.user_id)
    view = view_cart(session, user, cart)
    _assert_orderable(view, user)

    reasons = _amount_checks(view["total"], user)
    now = utcnow()
    preview = OrderPreview(
        id="cnf_" + secrets.token_urlsafe(18),
        user_id=user.user_id,
        restaurant_id=view["restaurant_id"],
        fingerprint=fingerprint(view, user),
        snapshot=view,
        total=view["total"],
        requires_amount_confirmation=bool(reasons),
        created_at=now,
        expires_at=now + timedelta(seconds=settings.preview_ttl_seconds),
    )
    session.add(preview)
    session.flush()

    if reasons:
        next_step = (
            "Show this preview to the user and ask them to confirm the exact amount "
            f"(₹{view['total']}) because the {' and '.join(reasons)}. Only after they confirm, call place_order "
            f"with confirmation_id and confirm_total={view['total']}."
        )
    else:
        next_step = (
            "Show this preview to the user and ask for an explicit yes. Only after they say yes, "
            "call place_order with this confirmation_id."
        )
    return {
        "confirmation_id": preview.id,
        "expires_at": preview.expires_at.isoformat(),
        "expires_in_seconds": settings.preview_ttl_seconds,
        "restaurant": view["restaurant"],
        "items": view["items"],
        "subtotal": view["subtotal"],
        "delivery_fee": view["delivery_fee"],
        "total": view["total"],
        "eta_minutes": view["eta_minutes"],
        "delivery_address": user.address(),
        "requires_amount_confirmation": bool(reasons),
        "amount_confirmation_reasons": reasons,
        "next_step": next_step,
    }


def _schedule(placed_at: datetime, prep_minutes: int, eta: int) -> dict:
    """When the order reaches each status.

    Simulated minutes are compressed by SIM_TIME_SCALE, but the kitchen never starts before
    CANCEL_WINDOW_SECONDS of real time, so a person (or an assistant) always has time to cancel.
    """
    scale = max(settings.sim_time_scale, 0.01)

    def at(sim_minutes: float) -> datetime:
        return placed_at + timedelta(seconds=sim_minutes * 60 / scale)

    accepted = at(1)
    preparing = max(at(2), placed_at + timedelta(seconds=settings.cancel_window_seconds))
    out_for_delivery = max(at(prep_minutes), preparing + timedelta(seconds=60 / scale))
    delivered = max(at(eta), out_for_delivery + timedelta(seconds=60 / scale))
    return {
        "PLACED": placed_at.isoformat(),
        "ACCEPTED": accepted.isoformat(),
        "PREPARING": preparing.isoformat(),
        "OUT_FOR_DELIVERY": out_for_delivery.isoformat(),
        "DELIVERED": delivered.isoformat(),
    }


def place_order(session: Session, user: UserContext, confirmation_id: str, confirm_total: int | None = None) -> dict:
    if not confirmation_id or not confirmation_id.startswith("cnf_"):
        raise DomainError("CONFIRMATION_REQUIRED", "place_order needs the confirmation_id returned by preview_order.")
    stmt = select(OrderPreview).where(OrderPreview.id == confirmation_id)
    if session.bind.dialect.name != "sqlite":
        stmt = stmt.with_for_update()
    preview = session.scalars(stmt).first()
    if preview is None or preview.user_id != user.user_id:
        raise NotFound("CONFIRMATION_NOT_FOUND", "Unknown confirmation_id. Call preview_order to get a new one.")
    if preview.used_at is not None:
        raise Conflict(
            "CONFIRMATION_USED", "This confirmation_id was already used. Each preview places at most one order."
        )
    if as_utc(preview.expires_at) <= utcnow():
        raise DomainError(
            "CONFIRMATION_EXPIRED",
            "This confirmation_id has expired. Call preview_order again and re-confirm with the user.",
        )

    cart = get_cart(session, user.user_id, lock=True)
    view = view_cart(session, user, cart)
    if fingerprint(view, user) != preview.fingerprint:
        raise Conflict(
            "CART_CHANGED",
            "The cart or delivery address changed after the preview. Call preview_order again and show the user the new preview.",
        )
    _assert_orderable(view, user)
    if preview.requires_amount_confirmation and confirm_total != preview.total:
        raise DomainError(
            "AMOUNT_CONFIRMATION_REQUIRED",
            f"This order needs the user to confirm the exact amount ({'; '.join(_amount_checks(preview.total, user))}). "
            f"Ask the user, then call place_order again with confirm_total={preview.total}.",
            total=preview.total,
        )

    # Single use, enforced by the database: only one caller can flip used_at.
    now = utcnow()
    claimed = session.execute(
        update(OrderPreview).where(OrderPreview.id == preview.id, OrderPreview.used_at.is_(None)).values(used_at=now)
    ).rowcount
    if claimed != 1:
        raise Conflict("CONFIRMATION_USED", "This confirmation_id was already used.")

    max_prep = max(catalog.dish(i["dish_id"]).prep_minutes for i in view["items"])
    order = Order(
        id="ord_" + secrets.token_hex(6),
        user_id=user.user_id,
        restaurant_id=view["restaurant_id"],
        confirmation_id=preview.id,
        status="PLACED",
        items_total=view["subtotal"],
        delivery_fee=view["delivery_fee"],
        total=view["total"],
        delivery_address=user.address(),
        eta_minutes=view["eta_minutes"],
        schedule=_schedule(now, max_prep, view["eta_minutes"]),
        placed_at=now,
    )
    for item in view["items"]:
        order.items.append(
            OrderItem(
                dish_id=item["dish_id"],
                name=item["name"],
                unit_price=item["unit_price"],
                quantity=item["quantity"],
                added_by=item["added_by"],
            )
        )
    order.events.append(OrderEvent(status="PLACED", at=now))
    session.add(order)
    cart.items.clear()
    cart.restaurant_id = None
    cart.share_code = None
    cart.version = (cart.version or 0) + 1
    session.flush()

    result = order_view(order)
    bus.publish(user.user_id, "order", result)
    bus.publish(user.user_id, "cart", view_cart(session, user, cart))
    return result


# --- lifecycle ---------------------------------------------------------------------------


def status_at(order: Order, now: datetime | None = None) -> str:
    if order.status == "CANCELLED":
        return "CANCELLED"
    now = now or utcnow()
    current = "PLACED"
    for status in LIFECYCLE:
        if datetime.fromisoformat(order.schedule[status]) <= now:
            current = status
    return current


def sync_order(order: Order, now: datetime | None = None) -> bool:
    """Advance a stored order to the status its schedule says it has reached."""
    if order.status in TERMINAL:
        return False
    target = status_at(order, now)
    if target == order.status:
        return False
    seen = {e.status for e in order.events}
    for status in LIFECYCLE[LIFECYCLE.index(order.status) + 1 : LIFECYCLE.index(target) + 1]:
        if status not in seen:
            order.events.append(OrderEvent(status=status, at=datetime.fromisoformat(order.schedule[status])))
    order.status = target
    return True


def order_view(order: Order) -> dict:
    r = catalog.restaurants.get(order.restaurant_id)
    delivered_at = datetime.fromisoformat(order.schedule["DELIVERED"])
    now = utcnow()
    remaining_real = max(0.0, (delivered_at - now).total_seconds())
    timeline = []
    reached = {e.status: e.at for e in order.events}
    for status in LIFECYCLE:
        at = reached.get(status)
        timeline.append(
            {
                "status": status,
                "reached": status in reached,
                "at": as_utc(at).isoformat() if at else None,
                "expected_at": order.schedule[status],
            }
        )
    if order.status == "CANCELLED":
        timeline.append(
            {"status": "CANCELLED", "reached": True, "at": as_utc(order.cancelled_at).isoformat(), "expected_at": None}
        )
    return {
        "order_id": order.id,
        "status": order.status,
        "restaurant": {"restaurant_id": order.restaurant_id, "name": r.name if r else order.restaurant_id},
        "items": [
            {
                "dish_id": i.dish_id,
                "name": i.name,
                "unit_price": i.unit_price,
                "quantity": i.quantity,
                "added_by": i.added_by,
            }
            for i in order.items
        ],
        "items_total": order.items_total,
        "delivery_fee": order.delivery_fee,
        "total": order.total,
        "delivery_address": order.delivery_address,
        "eta_minutes": order.eta_minutes,
        "placed_at": as_utc(order.placed_at).isoformat(),
        "expected_delivery_at": order.schedule["DELIVERED"],
        "seconds_to_delivery": 0 if order.status in TERMINAL else round(remaining_real),
        "can_cancel": order.status in CANCELLABLE,
        "timeline": timeline,
    }


def _get_order(session: Session, user: UserContext, order_id: str | None) -> Order:
    if order_id:
        order = session.get(Order, order_id.strip())
        if order is None or order.user_id != user.user_id:
            raise NotFound("ORDER_NOT_FOUND", f"No order {order_id} for this user.")
        return order
    order = session.scalars(
        select(Order).where(Order.user_id == user.user_id).order_by(Order.placed_at.desc()).limit(1)
    ).first()
    if order is None:
        raise NotFound("ORDER_NOT_FOUND", "This user has no orders yet.")
    return order


def track_order(session: Session, user: UserContext, order_id: str | None = None) -> dict:
    order = _get_order(session, user, order_id)
    if sync_order(order):
        session.flush()
        bus.publish(user.user_id, "order", order_view(order))
    return order_view(order)


def cancel_order(session: Session, user: UserContext, order_id: str | None = None) -> dict:
    order = _get_order(session, user, order_id)
    sync_order(order)
    if order.status == "CANCELLED":
        raise Conflict("ALREADY_CANCELLED", f"Order {order.id} is already cancelled.")
    if order.status not in CANCELLABLE:
        session.flush()
        raise Conflict(
            "TOO_LATE_TO_CANCEL",
            f"Order {order.id} is {order.status}; orders can only be cancelled before the restaurant starts preparing.",
            status=order.status,
        )
    now = utcnow()
    order.status = "CANCELLED"
    order.cancelled_at = now
    order.events.append(OrderEvent(status="CANCELLED", at=now))
    session.flush()
    view = order_view(order)
    bus.publish(user.user_id, "order", view)
    return view


def list_orders(session: Session, user: UserContext, limit: int = 20) -> list[dict]:
    orders = session.scalars(
        select(Order).where(Order.user_id == user.user_id).order_by(Order.placed_at.desc()).limit(limit)
    ).all()
    out = []
    for o in orders:
        sync_order(o)
        out.append(order_view(o))
    session.flush()
    return out


def advance_active_orders(session: Session) -> list[tuple[int, dict]]:
    """Called by the simulator loop. Returns (user_id, order_view) for orders that moved."""
    changed = []
    for order in session.scalars(select(Order).where(Order.status.not_in(TERMINAL))).all():
        if sync_order(order):
            changed.append((order.user_id, order_view(order)))
    session.flush()
    return changed
