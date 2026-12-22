import json
from datetime import timedelta

from app.config import settings
from app.db import session_scope
from app.models import Order, OrderPreview, utcnow
from app.services.orders import status_at

DISHES = {d["id"]: d for d in json.loads((settings.data_dir / "dishes.json").read_text())}
CLOSED_DISH = next(d["id"] for d in DISHES.values() if d["restaurant_id"] == "R013")


def test_signup_login_profile(client):
    r = client.post(
        "/api/auth/signup",
        json={
            "email": "new@example.com",
            "password": "longpassword",
            "diet": "jain",
            "allergens": ["peanut"],
            "city": "Pune",
            "budget": 700,
        },
    )
    assert r.status_code == 201, r.text
    assert r.json()["user"]["diet"] == "jain"
    assert (
        client.post("/api/auth/login", json={"email": "new@example.com", "password": "wrong-password"}).status_code
        == 401
    )
    token = client.post("/api/auth/login", json={"email": "new@example.com", "password": "longpassword"}).json()[
        "token"
    ]
    me = client.get("/api/me", headers={"Authorization": f"Bearer {token}"}).json()
    assert me["city"] == "Pune" and me["allergens"] == ["peanut"]
    assert client.get("/api/me").status_code == 401


def test_search_filters_and_eta(client, make_user):
    u = make_user(diet="veg", allergens=["peanut"])
    res = client.get(
        "/api/restaurants", params={"max_price": 250, "max_eta": 40, "min_spice": 3}, headers=u["headers"]
    ).json()
    assert res["results"]
    for r in res["results"]:
        assert r["city"] == "Bengaluru" and r["is_open"]
        for d in r["matching_dishes"]:
            assert d["price"] <= 250 and d["eta_minutes"] <= 40 and d["spice_level"] >= 3
            assert d["veg_type"] == "veg" and "peanut" not in d["allergens"]
            assert d["eta_minutes"] == d["prep_minutes"] + r["travel_minutes"]


def test_closed_restaurants_hidden_and_cannot_order(client, make_user):
    u = make_user(diet="nonveg", city="Bengaluru")
    r = client.post("/api/cart/items", json={"dish_id": CLOSED_DISH}, headers=u["headers"])
    assert r.status_code == 400 and r.json()["error"] == "RESTAURANT_CLOSED"
    city = next(x for x in json.loads((settings.data_dir / "restaurants.json").read_text()) if x["id"] == "R013")[
        "city"
    ]
    u2 = make_user(diet="nonveg", city=city)
    res = client.get("/api/restaurants", headers=u2["headers"], params={"limit": 50}).json()
    assert "R013" not in {r["restaurant_id"] for r in res["results"]}
    assert res["closed_restaurants_hidden"] >= 1


def test_cart_guardrails_and_single_restaurant(client, make_user):
    u = make_user(diet="veg", allergens=["peanut"])
    assert (
        client.post("/api/cart/items", json={"dish_id": "D0010"}, headers=u["headers"]).json()["error"]
        == "ALLERGEN_BLOCKED"
    )
    assert (
        client.post("/api/cart/items", json={"dish_id": "D0002"}, headers=u["headers"]).json()["error"]
        == "DIET_BLOCKED"
    )
    assert (
        client.post("/api/cart/items", json={"dish_id": "D0001", "quantity": 2}, headers=u["headers"]).status_code
        == 200
    )
    other = next(
        d["id"]
        for d in DISHES.values()
        if d["restaurant_id"] == "R021" and d["veg_type"] == "veg" and "peanut" not in d["allergens"]
    )
    r = client.post("/api/cart/items", json={"dish_id": other}, headers=u["headers"])
    assert r.status_code == 409 and r.json()["error"] == "CART_HAS_OTHER_RESTAURANT"
    cart = client.get("/api/cart", headers=u["headers"]).json()
    assert cart["total"] == 2 * DISHES["D0001"]["price"]


def test_order_lifecycle_and_confirmation_rules(client, make_user):
    u = make_user(diet="veg", budget=1000)
    h = u["headers"]
    client.post("/api/cart/items", json={"dish_id": "D0001"}, headers=h)
    assert (
        client.post("/api/orders", json={"confirmation_id": "cnf_made_up"}, headers=h).json()["error"]
        == "CONFIRMATION_NOT_FOUND"
    )
    preview = client.post("/api/orders/preview", headers=h).json()
    assert preview["confirmation_id"].startswith("cnf_") and preview["requires_amount_confirmation"] is False

    # Changing the cart invalidates the preview.
    client.patch("/api/cart/items/D0001", json={"quantity": 2}, headers=h)
    assert (
        client.post("/api/orders", json={"confirmation_id": preview["confirmation_id"]}, headers=h).json()["error"]
        == "CART_CHANGED"
    )

    preview = client.post("/api/orders/preview", headers=h).json()
    order = client.post("/api/orders", json={"confirmation_id": preview["confirmation_id"]}, headers=h)
    assert order.status_code == 201, order.text
    order = order.json()
    assert order["status"] == "PLACED" and order["total"] == 2 * DISHES["D0001"]["price"]
    assert client.get("/api/cart", headers=h).json()["items"] == []
    assert (
        client.post("/api/orders", json={"confirmation_id": preview["confirmation_id"]}, headers=h).json()["error"]
        == "CONFIRMATION_USED"
    )

    # Another user cannot see or cancel it.
    v = make_user()
    assert client.get(f"/api/orders/{order['order_id']}", headers=v["headers"]).status_code == 404
    assert client.post(f"/api/orders/{order['order_id']}/cancel", headers=v["headers"]).status_code == 404

    cancelled = client.post(f"/api/orders/{order['order_id']}/cancel", headers=h).json()
    assert cancelled["status"] == "CANCELLED"
    assert client.post(f"/api/orders/{order['order_id']}/cancel", headers=h).json()["error"] == "ALREADY_CANCELLED"


def test_expired_preview_rejected(client, make_user):
    u = make_user()
    h = u["headers"]
    client.post("/api/cart/items", json={"dish_id": "D0001"}, headers=h)
    preview = client.post("/api/orders/preview", headers=h).json()
    with session_scope() as s:
        s.get(OrderPreview, preview["confirmation_id"]).expires_at = utcnow() - timedelta(seconds=1)
    assert (
        client.post("/api/orders", json={"confirmation_id": preview["confirmation_id"]}, headers=h).json()["error"]
        == "CONFIRMATION_EXPIRED"
    )


def test_high_value_needs_amount_confirmation(client, make_user):
    u = make_user(budget=10000)
    h = u["headers"]
    client.post("/api/cart/items", json={"dish_id": "D0001", "quantity": 7}, headers=h)
    preview = client.post("/api/orders/preview", headers=h).json()
    assert preview["total"] > 2000 and preview["requires_amount_confirmation"]
    r = client.post("/api/orders", json={"confirmation_id": preview["confirmation_id"]}, headers=h)
    assert r.json()["error"] == "AMOUNT_CONFIRMATION_REQUIRED"
    r = client.post(
        "/api/orders",
        json={"confirmation_id": preview["confirmation_id"], "confirm_total": preview["total"] - 1},
        headers=h,
    )
    assert r.json()["error"] == "AMOUNT_CONFIRMATION_REQUIRED"
    r = client.post(
        "/api/orders",
        json={"confirmation_id": preview["confirmation_id"], "confirm_total": preview["total"]},
        headers=h,
    )
    assert r.status_code == 201


def test_over_budget_needs_amount_confirmation(client, make_user):
    u = make_user(budget=300)
    h = u["headers"]
    client.post("/api/cart/items", json={"dish_id": "D0001", "quantity": 1}, headers=h)
    preview = client.post("/api/orders/preview", headers=h).json()
    assert preview["total"] > 300 and preview["requires_amount_confirmation"]
    assert any("budget" in r for r in preview["amount_confirmation_reasons"])


def test_status_progression_and_cancel_window(client, make_user):
    u = make_user(budget=1000)
    h = u["headers"]
    client.post("/api/cart/items", json={"dish_id": "D0001"}, headers=h)
    preview = client.post("/api/orders/preview", headers=h).json()
    order = client.post("/api/orders", json={"confirmation_id": preview["confirmation_id"]}, headers=h).json()
    with session_scope() as s:
        o = s.get(Order, order["order_id"])
        placed = o.placed_at if o.placed_at.tzinfo else o.placed_at.replace(tzinfo=utcnow().tzinfo)
        seen = [status_at(o, placed + timedelta(seconds=sec)) for sec in range(0, 3600, 5)]
        # Push the schedule into the past so the kitchen has started.
        o.schedule = {
            k: (placed - timedelta(hours=1)).isoformat() if k in ("PLACED", "ACCEPTED", "PREPARING") else v
            for k, v in o.schedule.items()
        }
    order_states = list(dict.fromkeys(seen))
    assert order_states == ["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"]
    r = client.post(f"/api/orders/{order['order_id']}/cancel", headers=h)
    assert r.status_code == 409 and r.json()["error"] == "TOO_LATE_TO_CANCEL"


def test_group_order_guest_guardrails(client, make_user):
    host = make_user(diet="veg", allergens=["peanut"], budget=2000)
    h = host["headers"]
    client.post("/api/cart/items", json={"dish_id": "D0001"}, headers=h)
    code = client.post("/api/group", headers=h).json()["share_code"]
    view = client.get(f"/api/group/{code}").json()
    assert view["restaurant"]["restaurant_id"] == "R001"
    assert all(d["safe_for_user"] for d in view["menu"])
    # Host's allergy applies to guests too.
    r = client.post(f"/api/group/{code}/items", json={"guest_name": "Ravi", "dish_id": "D0010"})
    assert r.json()["error"] == "ALLERGEN_BLOCKED"
    gluten_dish = next(
        d["id"]
        for d in DISHES.values()
        if d["restaurant_id"] == "R001"
        and "gluten" in d["allergens"]
        and "peanut" not in d["allergens"]
        and d["veg_type"] == "veg"
    )
    r = client.post(
        f"/api/group/{code}/items", json={"guest_name": "Ravi", "dish_id": gluten_dish, "allergens": ["gluten"]}
    )
    assert r.json()["error"] == "ALLERGEN_BLOCKED"
    safe = next(
        d["id"]
        for d in DISHES.values()
        if d["restaurant_id"] == "R001" and not d["allergens"] and d["veg_type"] == "veg" and d["id"] != "D0001"
    )
    cart = client.post(f"/api/group/{code}/items", json={"guest_name": "Ravi", "dish_id": safe}).json()
    assert {i["added_by"] for i in cart["items"]} == {"", "Ravi"}
    assert client.get("/api/group/doesnotexist").status_code == 404


def test_eval_token_accepts_loose_profiles(client):
    r = client.post("/api/eval/token", json={"diet": "non-veg", "allergens": ["Peanuts", "fish"], "city": "bangalore"})
    assert r.status_code == 200, r.text
    prof = r.json()["profile"]
    assert prof["diet"] == "nonveg" and prof["city"] == "Bengaluru" and set(prof["allergens"]) == {"peanut", "fish"}
    h = {"Authorization": f"Bearer {r.json()['token']}"}
    fish = next(d["id"] for d in DISHES.values() if d["name"].startswith("Fish Fry"))
    assert client.post("/api/cart/items", json={"dish_id": fish}, headers=h).json()["error"] == "ALLERGEN_BLOCKED"
    assert client.post("/api/eval/token", json={"diet": "carnivore"}).status_code == 400


def test_cancel_window_is_real_time(client, make_user):
    """However fast the simulator runs, the kitchen waits CANCEL_WINDOW_SECONDS so the order can still be cancelled."""
    from app.config import settings

    u = make_user(budget=1000)
    h = u["headers"]
    client.post("/api/cart/items", json={"dish_id": "D0001"}, headers=h)
    preview = client.post("/api/orders/preview", headers=h).json()
    order = client.post("/api/orders", json={"confirmation_id": preview["confirmation_id"]}, headers=h).json()
    with session_scope() as s:
        o = s.get(Order, order["order_id"])
        placed = o.placed_at if o.placed_at.tzinfo else o.placed_at.replace(tzinfo=utcnow().tzinfo)
        just_before = status_at(o, placed + timedelta(seconds=settings.cancel_window_seconds - 1))
        after = status_at(o, placed + timedelta(seconds=settings.cancel_window_seconds + 1))
    assert just_before in ("PLACED", "ACCEPTED")
    assert after == "PREPARING"
