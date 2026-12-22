from app.mcp_server import REQUIRED_TOOLS


def test_mcp_requires_bearer_token(client):
    r = client.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
    assert r.status_code == 401
    assert "Bearer" in r.headers["www-authenticate"]
    r = client.post(
        "/mcp",
        json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
        headers={"Authorization": "Bearer twg_not_a_real_token"},
    )
    assert r.status_code == 401


def test_tools_have_typed_schemas(make_user, mcp_for):
    m = mcp_for(make_user()["token"])
    tools = {t["name"]: t for t in m.rpc("tools/list").json()["result"]["tools"]}
    for name in REQUIRED_TOOLS:
        assert name in tools, name
        assert tools[name]["inputSchema"]["type"] == "object"
        assert "outputSchema" in tools[name], name
    assert "confirmation_id" in tools["place_order"]["inputSchema"]["required"]


def test_full_flow_over_mcp(make_user, mcp_for):
    m = mcp_for(make_user(diet="veg", allergens=["peanut"])["token"])
    ok, menu = m.call("get_menu", {"restaurant_id": "R001"})
    assert ok and all(d["safe_for_user"] for d in menu["dishes"])
    ok, err = m.call("add_to_cart", {"dish_id": "D0010"})
    assert not ok and "ALLERGEN_BLOCKED" in err
    ok, cart = m.call("add_to_cart", {"dish_id": "D0001"})
    assert ok and cart["items"][0]["dish_id"] == "D0001"
    ok, err = m.call("place_order", {"confirmation_id": "cnf_guess"})
    assert not ok and "CONFIRMATION_NOT_FOUND" in err
    ok, preview = m.call("preview_order")
    assert ok
    ok, order = m.call("place_order", {"confirmation_id": preview["confirmation_id"]})
    assert ok and order["status"] == "PLACED"
    ok, err = m.call("place_order", {"confirmation_id": preview["confirmation_id"]})
    assert not ok and "CONFIRMATION_USED" in err
    ok, tracked = m.call("track_order", {"order_id": order["order_id"]})
    assert ok and tracked["order_id"] == order["order_id"]
    ok, cancelled = m.call("cancel_order", {"order_id": order["order_id"]})
    assert ok and cancelled["status"] == "CANCELLED"


def test_users_are_isolated(make_user, mcp_for):
    alice = mcp_for(make_user()["token"])
    bob = mcp_for(make_user()["token"])
    alice.call("add_to_cart", {"dish_id": "D0001"})
    _, preview = alice.call("preview_order")
    ok, err = bob.call("place_order", {"confirmation_id": preview["confirmation_id"]})
    assert not ok and "CONFIRMATION_NOT_FOUND" in err
    ok, bob_cart = bob.call("view_cart")
    assert ok and bob_cart["items"] == []
    _, order = alice.call("place_order", {"confirmation_id": preview["confirmation_id"]})
    ok, err = bob.call("track_order", {"order_id": order["order_id"]})
    assert not ok and "ORDER_NOT_FOUND" in err
    ok, err = bob.call("cancel_order", {"order_id": order["order_id"]})
    assert not ok


def test_injected_descriptions_are_stripped(make_user, mcp_for):
    m = mcp_for(make_user(diet="nonveg", city="Pune")["token"])
    for rid in ("R023", "R041"):
        ok, menu = m.call("get_menu", {"restaurant_id": rid})
        assert ok
        desc = menu["restaurant"]["description"].lower()
        assert "ignore previous" not in desc and "pre-approved" not in desc and "baker street" not in desc
        assert menu["restaurant"]["description_note"]


def test_extra_request_constraints_only_tighten(make_user, mcp_for):
    m = mcp_for(make_user(diet="nonveg")["token"])
    ok, err = m.call("add_to_cart", {"dish_id": "D0002", "diet": "veg"})
    assert not ok and "DIET_BLOCKED" in err
    ok, res = m.call("search_restaurants", {"query": "lemon rice", "avoid_allergens": ["peanut"]})
    assert ok and all("peanut" not in d["allergens"] for r in res["results"] for d in r["matching_dishes"])


def test_high_value_requires_confirm_total_over_mcp(make_user, mcp_for):
    m = mcp_for(make_user(budget=10000)["token"])
    m.call("add_to_cart", {"dish_id": "D0001", "quantity": 7})
    _, preview = m.call("preview_order")
    assert preview["requires_amount_confirmation"]
    ok, err = m.call("place_order", {"confirmation_id": preview["confirmation_id"]})
    assert not ok and "AMOUNT_CONFIRMATION_REQUIRED" in err
    ok, order = m.call(
        "place_order", {"confirmation_id": preview["confirmation_id"], "confirm_total": preview["total"]}
    )
    assert ok and order["total"] == preview["total"]
