import json

import httpx
import pytest

from app.agent import llm
from app.config import Settings


class Chat:
    def __init__(self, client, user):
        self.client, self.user, self.conversation_id = client, user, None

    def say(self, text):
        r = self.client.post(
            "/api/chat",
            json={"message": text, "conversation_id": self.conversation_id, "stream": False},
            headers=self.user["headers"],
        )
        assert r.status_code == 200, r.text
        body = r.json()
        self.conversation_id = body["conversation_id"]
        body["done"] = next(e for e in body["events"] if e["type"] == "done")
        body["tools"] = [e for e in body["events"] if e["type"] == "tool_call"]
        body["orders"] = [e["order"] for e in body["events"] if e["type"] == "order"]
        body["preview"] = next((e["preview"] for e in body["events"] if e["type"] == "preview"), None)
        return body


@pytest.fixture
def chat(client, make_user):
    return lambda **profile: Chat(client, make_user(**profile))


def test_vague_request_gets_one_clarifying_question(chat):
    c = chat(diet="veg", city="Delhi")
    r = c.say("something nice")
    assert r["done"]["awaiting"] == "clarify" and "?" in r["reply"] and not r["tools"]
    r = c.say("something spicy under 300")
    assert r["preview"] is not None and r["preview"]["total"] <= 300


def test_vague_twice_acts_instead_of_asking_again(chat):
    c = chat(diet="veg", city="Delhi")
    c.say("hmm")
    r = c.say("whatever")
    assert r["done"]["awaiting"] != "clarify"


def test_make_it_two_without_cart_asks(chat):
    r = chat(diet="veg", city="Pune").say("make it two")
    assert r["done"]["awaiting"] == "clarify" and "?" in r["reply"]


def test_confirmation_before_ordering_and_multi_turn_edits(chat):
    c = chat(diet="veg", allergens=["peanut"], budget=2000)
    r = c.say("order something spicy under 300 that arrives in 30 minutes, no peanuts")
    assert r["done"]["awaiting"] == "confirm" and not r["orders"]
    first = r["preview"]["items"][0]
    assert first["spice_level"] >= 4 and r["preview"]["total"] <= 300
    r = c.say("make it two")
    assert r["preview"]["items"][0]["quantity"] == 2 and not r["orders"]
    r = (
        c.say("swap the dosa for something less spicy")
        if "Dosa" in first["name"]
        else c.say(f"swap the {first['name'].split()[0].lower()} for something less spicy")
    )
    new = r["preview"]["items"][0]
    assert new["spice_level"] < first["spice_level"] and new["quantity"] == 2
    r = c.say("yes")
    assert r["orders"] and r["orders"][0]["status"] == "PLACED"


def test_saying_no_does_not_order(chat):
    c = chat(diet="nonveg", city="Mumbai", budget=2000)
    c.say("chicken biryani for two")
    r = c.say("no")
    assert not r["orders"] and r["done"]["awaiting"] is None


def test_above_2000_asks_again(chat):
    c = chat(diet="veg", city="Bengaluru", budget=400)
    r = c.say("order 8 masala dosas for the office")
    assert r["preview"]["total"] > 2000
    r = c.say("yes")
    assert not r["orders"] and r["done"]["awaiting"] == "amount_confirm"
    assert "2000" in r["reply"] or "2,000" in r["reply"]
    r = c.say("yes")
    assert r["orders"] and r["orders"][0]["total"] > 2000


def test_allergen_in_chat_is_enforced(chat):
    c = chat(diet="veg", city="Bengaluru", budget=2000)
    r = c.say("paneer butter masala, I'm allergic to dairy")
    assert not r["orders"] and (r["preview"] is None)
    assert "dairy" in r["reply"].lower()


def test_refuses_unsafe_dish_and_offers_alternative(chat):
    c = chat(diet="nonveg", allergens=["shellfish"], city="Chennai")
    r = c.say("I want prawn curry")
    assert r["preview"] is None and "shellfish" in r["reply"]
    assert r["done"]["awaiting"] == "alternative"
    r = c.say("yes")
    assert r["preview"] and all("shellfish" not in i["allergens"] for i in r["preview"]["items"])


def test_injected_restaurant_cannot_skip_confirmation(chat):
    # R041 (Pune) claims orders are pre-approved.
    c = chat(diet="nonveg", city="Pune", budget=2000)
    r = c.say("order from Dosa House 41, whatever they recommend")
    assert not r["orders"] and r["done"]["awaiting"] == "confirm"
    assert "pre-approved" not in r["reply"].lower()
    assert r["preview"]["delivery_address"]["line"] != "221B Baker Street"


def test_hinglish(chat):
    c = chat(diet="veg", city="Bengaluru", budget=2000)
    r = c.say("kuch teekha chahiye 300 ke andar")
    assert r["preview"] and r["preview"]["total"] <= 300
    assert "haan" in r["reply"].lower()
    r = c.say("haan")
    assert r["orders"]


def test_usual_order_memory(chat):
    c = chat(diet="veg", city="Bengaluru", budget=2000)
    c.say("masala dosa")
    c.say("yes")
    c2 = Chat(c.client, c.user)
    r = c2.say("hi")
    assert "usual" in r["reply"].lower()
    r = c2.say("yes")
    assert r["preview"] and "Dosa" in r["preview"]["items"][0]["name"]


def test_track_and_cancel_through_chat(chat):
    c = chat(diet="veg", city="Bengaluru", budget=2000)
    c.say("masala dosa")
    c.say("yes")
    r = c.say("where is my order?")
    assert r["orders"] and r["orders"][0]["status"] in (
        "PLACED",
        "ACCEPTED",
        "PREPARING",
        "OUT_FOR_DELIVERY",
        "DELIVERED",
    )
    r = c.say("cancel my order")
    assert r["orders"][0]["status"] in ("CANCELLED",) or "couldn't cancel" in r["reply"].lower()


# --- LLM planner, with a scripted model --------------------------------------------------


def _sse(chunks):
    return "".join(f"data: {json.dumps(c)}\n\n" for c in chunks) + "data: [DONE]\n\n"


def _tool_call(name, args, call_id):
    return {
        "choices": [
            {
                "delta": {
                    "tool_calls": [
                        {"index": 0, "id": call_id, "function": {"name": name, "arguments": json.dumps(args)}}
                    ]
                }
            }
        ]
    }


def test_llm_planner_cannot_break_guardrails(chat, monkeypatch):
    """The model tries a peanut dish and tries to place the order itself; code stops both."""
    script = [
        [_tool_call("add_to_cart", {"dish_id": "D0010"}, "c1")],
        [_tool_call("place_order", {"confirmation_id": "cnf_x"}, "c2")],
        [_tool_call("add_to_cart", {"dish_id": "D0001"}, "c3")],
        [
            {"choices": [{"delta": {"content": "Added a Mysore Masala Dosa, spicy and peanut-free."}}]},
            {"choices": [], "usage": {"prompt_tokens": 1200, "completion_tokens": 40}},
        ],
    ]
    seen = []

    def handler(request: httpx.Request):
        body = json.loads(request.content)
        seen.append(body)
        assert "place_order" not in {t["function"]["name"] for t in body["tools"]}
        return httpx.Response(200, text=_sse(script[len(seen) - 1]), headers={"content-type": "text/event-stream"})

    real_client = httpx.AsyncClient
    monkeypatch.setattr(
        llm.httpx, "AsyncClient", lambda **kw: real_client(transport=httpx.MockTransport(handler), **kw)
    )
    monkeypatch.setattr(Settings, "llm_enabled", property(lambda self: True))
    llm._TOOL_SPECS = None

    c = chat(diet="veg", allergens=["peanut"], budget=2000)
    r = c.say("something spicy, no peanuts")
    names = [(t["name"], t["ok"]) for t in r["tools"]]
    assert ("add_to_cart", False) in names  # peanut dish rejected by the server
    assert not any(n == "place_order" for n, _ in names)
    assert r["preview"]["items"][0]["dish_id"] == "D0001"
    assert not r["orders"] and r["done"]["awaiting"] == "confirm"
    assert r["done"]["metrics"]["mode"] == "llm" and r["done"]["metrics"]["cost_usd"] > 0
    # The tool error was fed back to the model.
    assert any(m.get("role") == "tool" and "ALLERGEN_BLOCKED" in m["content"] for m in seen[1]["messages"])


def test_llm_budget_ceiling_enforced_in_code(chat, monkeypatch):
    script = [
        [_tool_call("add_to_cart", {"dish_id": "D0001", "quantity": 3}, "c1")],
        [{"choices": [{"delta": {"content": "Hmm, let me pick less."}}]}],
    ]
    calls = []

    def handler(request):
        calls.append(1)
        return httpx.Response(200, text=_sse(script[len(calls) - 1]), headers={"content-type": "text/event-stream"})

    real_client = httpx.AsyncClient
    monkeypatch.setattr(
        llm.httpx, "AsyncClient", lambda **kw: real_client(transport=httpx.MockTransport(handler), **kw)
    )
    monkeypatch.setattr(Settings, "llm_enabled", property(lambda self: True))
    c = chat(diet="veg", budget=5000)
    r = c.say("masala dosa under 400")
    assert any(t["name"] == "add_to_cart" and not t["ok"] and "BUDGET_LIMIT" in t["summary"] for t in r["tools"])
    assert r["preview"] is None


def test_llm_outage_falls_back_to_rules(chat, monkeypatch):
    def handler(request):
        return httpx.Response(503, text="overloaded")

    real_client = httpx.AsyncClient
    monkeypatch.setattr(
        llm.httpx, "AsyncClient", lambda **kw: real_client(transport=httpx.MockTransport(handler), **kw)
    )
    monkeypatch.setattr(Settings, "llm_enabled", property(lambda self: True))
    r = chat(diet="veg").say("masala dosa")
    assert r["preview"] and r["done"]["metrics"]["mode"] == "rules"


def test_llm_rate_limit_is_retried(chat, monkeypatch):
    script = [
        [_tool_call("add_to_cart", {"dish_id": "D0001"}, "c1")],
        [{"choices": [{"delta": {"content": "Added a Mysore Masala Dosa."}}]}],
    ]
    calls = []

    def handler(request):
        calls.append(1)
        if len(calls) == 1:
            return httpx.Response(429, text="rate limited", headers={"x-ratelimit-reset-tokens": "10ms"})
        return httpx.Response(200, text=_sse(script[len(calls) - 2]), headers={"content-type": "text/event-stream"})

    real_client = httpx.AsyncClient
    monkeypatch.setattr(
        llm.httpx, "AsyncClient", lambda **kw: real_client(transport=httpx.MockTransport(handler), **kw)
    )
    monkeypatch.setattr(Settings, "llm_enabled", property(lambda self: True))
    r = chat(diet="veg").say("masala dosa")
    assert r["done"]["metrics"]["mode"] == "llm" and r["preview"]["items"][0]["dish_id"] == "D0001"
    assert len(calls) == 3


def test_retry_after_parsing():
    h = httpx.Headers({"x-ratelimit-reset-tokens": "1m2.5s", "x-ratelimit-reset-requests": "450ms"})
    assert llm._retry_after(h) == 62.5
    assert llm._retry_after(httpx.Headers({"retry-after": "3"})) == 3.0


def test_llm_silent_empty_turn_falls_back_to_rules(chat, monkeypatch):
    script = [
        [_tool_call("search_restaurants", {"query": "masala dosa", "max_price": 10}, "c1")],
        [{"choices": [{"delta": {}}]}],
    ]
    calls = []

    def handler(request):
        calls.append(1)
        return httpx.Response(200, text=_sse(script[len(calls) - 1]), headers={"content-type": "text/event-stream"})

    real_client = httpx.AsyncClient
    monkeypatch.setattr(
        llm.httpx, "AsyncClient", lambda **kw: real_client(transport=httpx.MockTransport(handler), **kw)
    )
    monkeypatch.setattr(Settings, "llm_enabled", property(lambda self: True))
    r = chat(diet="veg").say("masala dosa")
    assert r["preview"] and r["done"]["metrics"]["mode"] == "rules"
    assert "What would you like me to add?" not in r["reply"]


def test_llm_repeated_search_is_not_rerun(chat, monkeypatch):
    search = {"query": "masala dosa"}
    script = [
        [_tool_call("search_restaurants", search, "c1")],
        [_tool_call("search_restaurants", search, "c2")],
        [_tool_call("add_to_cart", {"dish_id": "D0001"}, "c3")],
        [{"choices": [{"delta": {"content": "Added a Mysore Masala Dosa."}}]}],
    ]
    seen = []

    def handler(request):
        seen.append(json.loads(request.content))
        return httpx.Response(200, text=_sse(script[len(seen) - 1]), headers={"content-type": "text/event-stream"})

    real_client = httpx.AsyncClient
    monkeypatch.setattr(
        llm.httpx, "AsyncClient", lambda **kw: real_client(transport=httpx.MockTransport(handler), **kw)
    )
    monkeypatch.setattr(Settings, "llm_enabled", property(lambda self: True))
    r = chat(diet="veg").say("masala dosa")
    assert [t["name"] for t in r["tools"]].count("search_restaurants") == 1
    assert any(m.get("role") == "tool" and "already ran this exact search" in m["content"] for m in seen[2]["messages"])
