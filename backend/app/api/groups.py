"""Group orders: the host shares a link, friends add dishes to the host's cart, the host confirms and pays.

Guests are not signed in. Their items go through the same guardrails as the
host's (the host's diet and allergens, plus any allergens the guest declares),
and only the host can preview or place the order.
"""

import secrets

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import DB
from ..models import Cart, User
from ..services import cart as cart_svc
from ..services import catalog as catalog_svc
from ..services.context import UserContext, load_user_context
from ..services.errors import DomainError, NotFound
from .deps import current_ctx

router = APIRouter(prefix="/api/group")


@router.post("")
def start_group(*, user: UserContext = Depends(current_ctx), db: DB):
    cart = cart_svc.get_cart(db, user.user_id)
    if not cart.share_code:
        cart.share_code = secrets.token_urlsafe(6).replace("-", "x").replace("_", "y")
        db.flush()
    return {"share_code": cart.share_code, "path": f"/g/{cart.share_code}"}


@router.delete("")
def stop_group(*, user: UserContext = Depends(current_ctx), db: DB):
    cart = cart_svc.get_cart(db, user.user_id)
    cart.share_code = None
    return {"ok": True}


def _host(db: Session, code: str) -> tuple[Cart, User, UserContext]:
    cart = db.scalars(select(Cart).where(Cart.share_code == code)).first()
    if cart is None:
        raise NotFound("GROUP_NOT_FOUND", "This group order link has expired or was closed.")
    host = db.get(User, cart.user_id)
    return cart, host, load_user_context(db, host.id)


def _public_cart(view: dict) -> dict:
    return {k: view[k] for k in ("restaurant", "items", "item_count", "subtotal", "total", "eta_minutes")}


@router.get("/{code}")
def group_view(*, code: str, db: DB):
    cart, host, host_ctx = _host(db, code)
    view = cart_svc.view_cart(db, host_ctx, cart)
    out = {
        "host_name": (host.name or "Your friend").split(" (")[0],
        "city": host_ctx.city,
        "host_diet": host_ctx.diet,
        "host_allergens": list(host_ctx.allergens),
        "cart": _public_cart(view),
    }
    if view["restaurant_id"]:
        menu = catalog_svc.menu(host_ctx, view["restaurant_id"], include_unsafe=False)
        out["menu"] = menu["dishes"]
        out["restaurant"] = menu["restaurant"]
    return out


class GuestItemIn(BaseModel):
    guest_name: str = Field(min_length=1, max_length=40)
    dish_id: str
    quantity: int = Field(default=1, ge=1, le=10)
    allergens: list[str] = Field(default_factory=list)


@router.post("/{code}/items")
def guest_add(*, code: str, body: GuestItemIn, db: DB):
    cart, _host_user, host_ctx = _host(db, code)
    dish = catalog_svc.catalog.dish(body.dish_id)
    if cart.restaurant_id and dish.restaurant_id != cart.restaurant_id:
        raise DomainError("WRONG_RESTAURANT", "This group order is from a different restaurant.")
    if not cart.restaurant_id:
        raise DomainError("NO_RESTAURANT_YET", "The host hasn't picked a restaurant yet.")
    name = " ".join(body.guest_name.split())
    view = cart_svc.add_item(
        db,
        host_ctx,
        body.dish_id,
        body.quantity,
        added_by=name,
        guest_allergens=[a for a in body.allergens],
    )
    return _public_cart(view)


class GuestRemoveIn(BaseModel):
    guest_name: str
    dish_id: str


@router.post("/{code}/remove")
def guest_remove(*, code: str, body: GuestRemoveIn, db: DB):
    _cart, _host_user, host_ctx = _host(db, code)
    name = " ".join(body.guest_name.split())
    view = cart_svc.set_quantity(db, host_ctx, body.dish_id, 0, added_by=name)
    return _public_cart(view)
