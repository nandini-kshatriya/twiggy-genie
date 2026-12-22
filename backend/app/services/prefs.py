"""Preference memory: the user's "usual", learned from past orders."""

from collections import Counter

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Order
from .catalog import catalog


def usual_order(session: Session, user_id: int, lookback: int = 15) -> dict | None:
    orders = session.scalars(
        select(Order)
        .where(Order.user_id == user_id, Order.status != "CANCELLED")
        .order_by(Order.placed_at.desc())
        .limit(lookback)
    ).all()
    if not orders:
        return None
    by_restaurant = Counter(o.restaurant_id for o in orders)
    restaurant_id, count = by_restaurant.most_common(1)[0]
    dishes: Counter = Counter()
    latest_qty: dict[str, int] = {}
    for o in orders:
        if o.restaurant_id != restaurant_id:
            continue
        for item in o.items:
            if item.added_by:
                continue
            dishes[item.dish_id] += 1
            latest_qty.setdefault(item.dish_id, item.quantity)
    if not dishes:
        return None
    top = [d for d, _ in dishes.most_common(3)]
    r = catalog.restaurants.get(restaurant_id)
    return {
        "restaurant_id": restaurant_id,
        "restaurant_name": r.name if r else restaurant_id,
        "times_ordered": count,
        "items": [
            {"dish_id": d, "name": catalog.dishes[d].name, "quantity": latest_qty[d]}
            for d in top
            if d in catalog.dishes
        ],
    }
