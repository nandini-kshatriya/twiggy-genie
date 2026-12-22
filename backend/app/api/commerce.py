import asyncio
import json
from typing import Literal

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from ..db import DB
from ..guardrails import ALLERGENS, DIETS
from ..models import User
from ..services import cart as cart_svc
from ..services import catalog as catalog_svc
from ..services import orders as order_svc
from ..services.context import UserContext
from ..services.events import bus
from .deps import current_ctx, current_user

router = APIRouter(prefix="/api")


@router.get("/meta")
def meta():
    return {
        "cities": catalog_svc.catalog.cities,
        "cuisines": catalog_svc.catalog.cuisines,
        "allergens": list(ALLERGENS),
        "diets": list(DIETS),
    }


@router.get("/restaurants")
def search_restaurants(
    *,
    q: str | None = None,
    city: str | None = None,
    cuisine: str | None = None,
    veg_only: bool = False,
    max_price: int | None = Query(default=None, ge=1),
    min_rating: float | None = Query(default=None, ge=0, le=5),
    max_eta: int | None = Query(default=None, ge=1),
    min_spice: int | None = Query(default=None, ge=0, le=5),
    max_spice: int | None = Query(default=None, ge=0, le=5),
    include_closed: bool = False,
    sort: Literal["relevance", "rating", "eta", "price"] = "relevance",
    limit: int = Query(default=12, ge=1, le=50),
    user: UserContext = Depends(current_ctx),
):
    result = catalog_svc.search(
        user,
        query=q,
        city=city,
        cuisine=cuisine,
        veg_only=veg_only,
        max_price=max_price,
        min_rating=min_rating,
        max_eta_minutes=max_eta,
        min_spice=min_spice,
        max_spice=max_spice,
        include_closed=include_closed,
        limit=50 if sort != "relevance" else limit,
    )
    keys = {
        "rating": lambda r: (-r["rating"], r.get("min_eta_minutes") or 999),
        "eta": lambda r: (r.get("min_eta_minutes") or 999, -r["rating"]),
        "price": lambda r: (r.get("cost_for_one") or 9999, -r["rating"]),
    }
    if sort in keys:
        result["results"] = sorted(result["results"], key=keys[sort])[:limit]
    # Closed restaurants (only present when asked for) stay visible but go last.
    result["results"].sort(key=lambda r: not r["is_open"])
    return result


@router.get("/restaurants/{restaurant_id}/menu")
def restaurant_menu(*, restaurant_id: str, include_unsafe: bool = True, user: UserContext = Depends(current_ctx)):
    return catalog_svc.menu(user, restaurant_id, include_unsafe=include_unsafe)


@router.get("/cart")
def get_cart(*, user: UserContext = Depends(current_ctx), db: DB):
    return cart_svc.view_cart(db, user)


class AddItemIn(BaseModel):
    dish_id: str
    quantity: int = Field(default=1, ge=1, le=20)
    replace_cart: bool = False


class SetQtyIn(BaseModel):
    quantity: int = Field(ge=0, le=20)
    added_by: str | None = None


@router.post("/cart/items")
def add_item(*, body: AddItemIn, user: UserContext = Depends(current_ctx), db: DB):
    return cart_svc.add_item(db, user, body.dish_id, body.quantity, replace_cart=body.replace_cart)


@router.patch("/cart/items/{dish_id}")
def set_item(*, dish_id: str, body: SetQtyIn, user: UserContext = Depends(current_ctx), db: DB):
    return cart_svc.set_quantity(db, user, dish_id, body.quantity, added_by=body.added_by)


@router.delete("/cart")
def clear_cart(*, user: UserContext = Depends(current_ctx), db: DB):
    return cart_svc.clear(db, user)


@router.post("/orders/preview")
def preview(*, user: UserContext = Depends(current_ctx), db: DB):
    return order_svc.preview_order(db, user)


class PlaceIn(BaseModel):
    confirmation_id: str
    confirm_total: int | None = None


@router.post("/orders", status_code=201)
def place(*, body: PlaceIn, user: UserContext = Depends(current_ctx), db: DB):
    return order_svc.place_order(db, user, body.confirmation_id, body.confirm_total)


@router.get("/orders")
def orders(*, user: UserContext = Depends(current_ctx), db: DB):
    return order_svc.list_orders(db, user)


@router.get("/orders/{order_id}")
def track(*, order_id: str, user: UserContext = Depends(current_ctx), db: DB):
    return order_svc.track_order(db, user, order_id)


@router.post("/orders/{order_id}/cancel")
def cancel(*, order_id: str, user: UserContext = Depends(current_ctx), db: DB):
    return order_svc.cancel_order(db, user, order_id)


@router.get("/events")
async def events(*, request: Request, user: User = Depends(current_user)):
    """Server-sent events: live cart and order updates for this user (from the web app, Genie or MCP clients)."""
    queue = bus.subscribe(user.id)

    async def stream():
        try:
            yield "event: ready\ndata: {}\n\n"
            while True:
                if await request.is_disconnected():
                    break
                try:
                    event = await asyncio.wait_for(queue.get(), timeout=15)
                except TimeoutError:
                    yield ": keep-alive\n\n"
                    continue
                yield f"event: {event['type']}\ndata: {json.dumps(event['data'], default=str)}\n\n"
        finally:
            bus.unsubscribe(user.id, queue)

    return StreamingResponse(
        stream(), media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}
    )
