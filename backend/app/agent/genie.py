"""Genie's turn loop.

Code owns everything that must not go wrong: reading constraints, deciding
whether to ask or act on vague requests, previewing the cart, and placing an
order only on an explicit yes (twice for large or over-budget orders). The
planner (LLM or rules) only chooses dishes and writes the explanation.
"""

import logging
import re
import time
from collections.abc import AsyncIterator
from dataclasses import asdict

from anyio import to_thread

from ..config import settings
from ..db import session_scope
from ..guardrails import strictest_diet
from ..services import cart as cart_svc
from ..services.context import load_user_context
from ..services.prefs import usual_order
from . import llm, rules
from .nlu import Parsed, parse
from .replies import Reply, amount_prompt, preview_prompt, rupees
from .state import ConversationState, RequestSpec
from .tools import ToolCall, ToolRunner

log = logging.getLogger("twiggy.genie")


def _profile(user_id: int) -> dict:
    with session_scope() as s:
        ctx = load_user_context(s, user_id)
        return {
            "diet": ctx.diet,
            "allergens": list(ctx.allergens),
            "city": ctx.city,
            "budget": ctx.budget,
            "address": ctx.address_line,
        }


def _clear_cart(user_id: int) -> None:
    with session_scope() as s:
        cart_svc.clear(s, load_user_context(s, user_id))


def _usual(user_id: int) -> dict | None:
    with session_scope() as s:
        return usual_order(s, user_id)


def summarize(call: ToolCall) -> str:
    if not call.ok:
        return str(call.result)[:240]
    r = call.result
    if call.name == "search_restaurants" and isinstance(r, dict):
        dishes = sum(len(x.get("matching_dishes", [])) for x in r.get("results", []))
        note = (
            f", {r.get('excluded_unsafe_dishes')} unsafe dishes filtered out" if r.get("excluded_unsafe_dishes") else ""
        )
        return f"{len(r.get('results', []))} restaurants, {dishes} dishes shown{note}"
    if call.name == "get_menu" and isinstance(r, dict):
        return f"{r['restaurant']['name']}: {r.get('safe_dish_count')} dishes safe for you"
    if call.name in ("add_to_cart", "update_cart_item", "view_cart") and isinstance(r, dict):
        return f"cart {rupees(r.get('total', 0))}, {r.get('item_count', 0)} items"
    if call.name == "preview_order" and isinstance(r, dict):
        return f"preview {rupees(r['total'])}, confirmation id issued"
    if call.name in ("place_order", "track_order", "cancel_order") and isinstance(r, dict):
        return f"order {r['order_id']}: {r['status']}"
    return "ok"


def tool_event(call: ToolCall) -> dict:
    return {
        "type": "tool_call",
        "name": call.name,
        "args": call.args,
        "ok": call.ok,
        "summary": summarize(call),
        "ms": call.ms,
    }


class Turn:
    def __init__(self, user_id: int, state: ConversationState, text: str):
        self.user_id = user_id
        self.state = state
        self.text = text.strip()
        self.events: list[dict] = []
        self.reply_parts: list[str] = []
        self.usage = llm.Usage()
        self.mode = "rules"
        self.started = time.perf_counter()
        self.emitted_calls = 0
        self.runner = ToolRunner(user_id=user_id, allergens=tuple(state.allergens), diet=state.diet)

    # --- emit helpers ---------------------------------------------------------------

    def say(self, reply: Reply | str) -> dict:
        text = reply.text(self.state.lang) if isinstance(reply, Reply) else reply
        self.reply_parts.append(text)
        return {"type": "text", "delta": text if len(self.reply_parts) == 1 else "\n\n" + text}

    def new_tool_events(self) -> list[dict]:
        fresh = self.runner.calls[self.emitted_calls :]
        self.emitted_calls = len(self.runner.calls)
        return [tool_event(c) for c in fresh]


async def run_turn(user_id: int, state: ConversationState, text: str) -> AsyncIterator[dict]:
    t = Turn(user_id, state, text)
    p = parse(t.text)
    words = re.findall(r"[a-z]+", p.lowered)
    if p.hinglish:
        state.lang = "hi"
    elif len(words) >= 3:
        state.lang = "en"
    # Allergens and diet the user mentions persist for the conversation and can only get stricter.
    if p.allergens:
        state.allergens = sorted(set(state.allergens) | p.allergens)
    if p.diet:
        state.diet = strictest_diet(state.diet, p.diet)
    t.runner.allergens, t.runner.diet = tuple(state.allergens), state.diet
    state.remember("user", t.text)

    profile = await to_thread.run_sync(_profile, user_id)
    async for event in _dispatch(t, p, profile):
        t.events.append(event)
        yield event
    for event in t.new_tool_events():
        yield event

    reply = "".join(e["delta"] for e in t.events if e["type"] == "text").strip()
    state.remember("assistant", reply)
    yield {
        "type": "done",
        "awaiting": state.awaiting,
        "metrics": {
            "mode": t.mode,
            "tool_calls": len(t.runner.calls),
            "latency_ms": round((time.perf_counter() - t.started) * 1000),
            "prompt_tokens": t.usage.prompt_tokens,
            "completion_tokens": t.usage.completion_tokens,
            "cost_usd": round(t.usage.cost_usd, 6),
        },
    }


async def _preview(t: Turn) -> AsyncIterator[dict]:
    ok, preview = await t.runner.call("preview_order")
    for e in t.new_tool_events():
        yield e
    if not ok:
        t.state.awaiting, t.state.pending = None, None
        yield t.say(
            Reply(f"I can't prepare this order yet: {preview}", f"Abhi yeh order ready nahi ho sakta: {preview}")
        )
        return
    t.state.pending = {
        "confirmation_id": preview["confirmation_id"],
        "total": preview["total"],
        "requires_amount_confirmation": preview["requires_amount_confirmation"],
        "preview": preview,
    }
    t.state.awaiting = "confirm"
    yield {"type": "preview", "preview": preview}
    yield t.say(preview_prompt(preview))


async def _cart(t: Turn) -> dict:
    ok, cart = await t.runner.call("view_cart")
    return cart if ok else {"items": []}


async def _dispatch(t: Turn, p: Parsed, profile: dict) -> AsyncIterator[dict]:
    st = t.state

    # 1. An order preview is waiting for a yes.
    if st.awaiting in ("confirm", "amount_confirm") and st.pending:
        pending = st.pending
        typed_amount = re.search(r"\d[\d,]*", p.lowered)
        amount_ok = bool(typed_amount) and int(typed_amount.group(0).replace(",", "")) == pending["total"]
        if p.cancel_order:
            pass
        elif p.affirm or (st.awaiting == "amount_confirm" and amount_ok and not p.deny):
            if pending["requires_amount_confirmation"] and st.awaiting == "confirm":
                st.awaiting = "amount_confirm"
                yield {"type": "preview", "preview": pending["preview"]}
                yield t.say(amount_prompt(pending["preview"]))
                return
            args = {"confirmation_id": pending["confirmation_id"]}
            if pending["requires_amount_confirmation"]:
                args["confirm_total"] = pending["total"]
            ok, order = await t.runner.call("place_order", args)
            for e in t.new_tool_events():
                yield e
            st.pending, st.awaiting = None, None
            if ok:
                st.spec, st.clarify_count, st.clarify_text = {}, 0, None
                yield {"type": "order", "order": order}
                yield t.say(
                    Reply(
                        f"Done! Order {order['order_id']} is placed with {order['restaurant']['name']}: "
                        f"{rupees(order['total'])}, arriving in about {order['eta_minutes']} min. I'll post updates here.",
                        f"Ho gaya! Order {order['order_id']} {order['restaurant']['name']} se place ho gaya: "
                        f"{rupees(order['total'])}, lagbhag {order['eta_minutes']} min mein. Updates yahin milenge.",
                    )
                )
            elif "CART_CHANGED" in str(order) or "EXPIRED" in str(order):
                yield t.say(
                    Reply(
                        "The cart changed or the preview expired, so here's a fresh one.",
                        "Cart badal gaya ya preview expire ho gaya, naya preview dekhiye.",
                    )
                )
                async for e in _preview(t):
                    yield e
            else:
                yield t.say(Reply(f"I couldn't place the order: {order}", f"Order place nahi ho paya: {order}"))
            return
        elif p.deny:
            st.pending, st.awaiting = None, None
            yield t.say(
                Reply(
                    "Okay, I haven't placed anything. Your cart is still there; tell me what to change.",
                    "Theek hai, kuch order nahi kiya. Cart waisa hi hai, batayein kya badalna hai.",
                )
            )
            return
        # Anything else is an edit or a new request; the old preview no longer applies.
        st.pending, st.awaiting = None, None

    # 2. We offered an alternative (or the usual) and they said yes.
    if st.awaiting == "alternative" and st.offer:
        offer = st.offer
        if p.affirm:
            st.awaiting, st.offer = None, None
            first = True
            for item in offer["items"]:
                ok, res = await t.runner.call(
                    "add_to_cart", {"dish_id": item["dish_id"], "quantity": item["quantity"], "replace_cart": first}
                )
                first = False
                if not ok:
                    for e in t.new_tool_events():
                        yield e
                    yield t.say(Reply(f"I couldn't add {item.get('name', item['dish_id'])}: {res}"))
                    return
            for e in t.new_tool_events():
                yield e
            async for e in _preview(t):
                yield e
            return
        if p.deny:
            st.awaiting, st.offer = None, None
            yield t.say(Reply("No problem. What would you like instead?", "Koi baat nahi. Aur kya mangwayein?"))
            return
        st.awaiting, st.offer = None, None

    # 3. Order tracking, cancelling, cart housekeeping.
    if p.cancel_order:
        ok, order = await t.runner.call("track_order")
        if ok:
            ok, order = await t.runner.call("cancel_order", {"order_id": order["order_id"]})
        for e in t.new_tool_events():
            yield e
        if ok:
            yield {"type": "order", "order": order}
            yield t.say(Reply(f"Order {order['order_id']} is cancelled.", f"Order {order['order_id']} cancel ho gaya."))
        else:
            yield t.say(Reply(f"I couldn't cancel it: {order}", f"Cancel nahi ho paya: {order}"))
        return
    if p.track:
        ok, order = await t.runner.call("track_order")
        for e in t.new_tool_events():
            yield e
        if ok:
            yield {"type": "order", "order": order}
            mins = round(order["seconds_to_delivery"] * settings.sim_time_scale / 60)
            status = order["status"].replace("_", " ").lower()
            yield t.say(
                Reply(
                    f"Order {order['order_id']} from {order['restaurant']['name']} is {status}"
                    + (f", about {mins} min to go." if order["status"] not in ("DELIVERED", "CANCELLED") else "."),
                    f"Order {order['order_id']} abhi {status} hai"
                    + (f", lagbhag {mins} min aur." if order["status"] not in ("DELIVERED", "CANCELLED") else "."),
                )
            )
        else:
            yield t.say(Reply("You don't have any orders yet.", "Abhi tak koi order nahi hai."))
        return
    if p.clear_cart:
        await to_thread.run_sync(_clear_cart, t.user_id)
        st.spec = {}
        yield t.say(Reply("Cart cleared. What would you like?", "Cart khaali kar diya. Kya mangwayein?"))
        return
    if p.show_cart:
        cart = await _cart(t)
        for e in t.new_tool_events():
            yield e
        if not cart["items"]:
            yield t.say(Reply("Your cart is empty.", "Cart khaali hai."))
        else:
            async for e in _preview(t):
                yield e
        return

    # 4. Preference memory.
    if p.usual or (p.greeting and not st.usual_offered):
        usual = await to_thread.run_sync(_usual, t.user_id)
        if usual and usual["items"]:
            st.usual_offered = True
            names = ", ".join(f"{i['quantity']}× {i['name']}" for i in usual["items"])
            st.offer = {"items": usual["items"], "label": "usual"}
            st.awaiting = "alternative"
            if p.usual:
                async for e in _dispatch(t, parse("yes"), profile):
                    yield e
                return
            yield t.say(
                Reply(
                    f"Hi! Your usual from {usual['restaurant_name']}: {names}? Say yes, or tell me what you're craving.",
                    f"Namaste! {usual['restaurant_name']} se aapka usual: {names}? Haan bolein ya batayein kya khana hai.",
                )
            )
            return
        if p.usual:
            yield t.say(
                Reply(
                    "I don't have a past order to repeat yet. What would you like?",
                    "Abhi koi purana order nahi hai. Kya mangwayein?",
                )
            )
            return
        if p.greeting:
            yield t.say(
                Reply(
                    "Hi! Tell me what you feel like eating, with any budget or time limit, e.g. “something spicy under ₹300 in 30 minutes”.",
                    "Namaste! Batayein kya khana hai, budget ya time ke saath, jaise “300 ke andar kuch teekha, 30 min mein”.",
                )
            )
            return

    # 5. Edits to the current cart.
    if p.is_edit and not p.dish_names:
        cart = await _cart(t)
        if not cart["items"]:
            for e in t.new_tool_events():
                yield e
            st.awaiting, st.clarify_text = "clarify", None
            what = f"{p.set_quantity} of what? " if p.set_quantity else ""
            yield {"type": "clarify"}
            yield t.say(
                Reply(
                    f"{what}Your cart is empty. Which dish would you like?",
                    f"{what}Cart khaali hai. Kaunsi dish chahiye?",
                )
            )
            return
        async for e in _edit(t, p, cart):
            yield e
        return

    # 6. A new request (or the answer to a clarifying question).
    add_mode = p.add_more
    if st.awaiting == "clarify" and st.clarify_text:
        p = parse(st.clarify_text + ". " + t.text)
        spec = RequestSpec.from_parsed(p, st.request_spec())
    elif add_mode:
        spec = RequestSpec.from_parsed(p, RequestSpec(allergens=list(st.allergens), diet=st.diet))
    else:
        spec = RequestSpec.from_parsed(p)
    spec.allergens = sorted(set(spec.allergens) | set(st.allergens))
    spec.diet = strictest_diet(spec.diet, st.diet) if (spec.diet or st.diet) else None
    st.awaiting = None

    if not (p.food_signal or p.dish_names or p.quantity):
        if st.clarify_count == 0:
            st.clarify_count = 1
            st.awaiting, st.clarify_text = "clarify", t.text
            st.spec = asdict(spec)
            yield {"type": "clarify"}
            yield t.say(
                Reply(
                    "Happy to help! What are you in the mood for? A dish or cuisine, plus any budget or time limit "
                    "(e.g. “paneer something under ₹300”)?",
                    "Zaroor! Kya khane ka mann hai? Koi dish ya cuisine batayein, budget ya time ke saath "
                    "(jaise “300 ke andar paneer”).",
                )
            )
            return
        # They were already asked once; act on sensible defaults rather than asking again.
        p.delegate = True

    st.spec = asdict(spec)
    t.runner.max_total = spec.max_total
    if not add_mode:
        await to_thread.run_sync(_clear_cart, t.user_id)

    planned_by_llm = False
    if settings.llm_enabled:
        constraints = _constraint_text(spec)
        try:
            t.mode = "llm"
            streamed = False
            async for kind, value in llm.run(t.runner, profile, constraints, st.history[:-1], t.text, t.usage):
                if kind == "text":
                    streamed = True
                    t.reply_parts.append(value)
                    yield {"type": "text", "delta": value}
                elif kind == "tool":
                    yield tool_event(value)
                    t.emitted_calls = len(t.runner.calls)
            cart = await _cart(t)
            t.emitted_calls = len(t.runner.calls)
            if cart["items"]:
                planned_by_llm = True
                async for e in _preview(t):
                    yield e
                return
            if streamed:
                # The model answered in words (a question, or a refusal with suggestions) without adding anything.
                planned_by_llm = True
                st.clarify_count += 1
                st.awaiting, st.clarify_text = "clarify", t.text
                return
            # It searched but ended with neither a cart nor a reply; let the rules planner finish the turn.
            log.warning("LLM planner ended without a cart or a reply; using the rules planner")
            t.mode = "rules"
        except llm.LLMUnavailable as exc:
            log.warning("LLM planner unavailable, using the rules planner: %s", exc)
            if t.runner.calls or t.reply_parts:
                yield t.say(
                    Reply(
                        "Sorry, my connection dropped midway. Here's where things stand:",
                        "Sorry, connection beech mein toot gaya. Abhi ki stithi:",
                    )
                )
            t.mode = "rules"
    if planned_by_llm:
        return

    result = await rules.plan(
        t.runner, spec, p, {**profile, "allergens": sorted(set(profile["allergens"]) | set(st.allergens))}, add_mode
    )
    for e in t.new_tool_events():
        yield e
    if result.clarify:
        st.clarify_count += 1
        st.awaiting, st.clarify_text = "clarify", t.text
        yield {"type": "clarify"}
        yield t.say(result.reply)
        return
    if result.offer:
        st.offer = {
            "items": [
                {"dish_id": result.offer["dish_id"], "quantity": result.offer["quantity"], "name": result.offer["name"]}
            ],
            "label": "alternative",
        }
        st.awaiting = "alternative"
        yield t.say(result.reply)
        return
    yield t.say(result.reply)
    if result.added:
        async for e in _preview(t):
            yield e


def _constraint_text(spec: RequestSpec) -> str:
    parts = []
    if spec.dish:
        parts.append(f"dish asked for: {spec.dish}")
    if spec.cuisine:
        parts.append(f"cuisine: {spec.cuisine}")
    if spec.restaurant_phrase:
        parts.append(f"restaurant named by user: {spec.restaurant_phrase}")
    if spec.quantity:
        parts.append(f"quantity: {spec.quantity}")
    if spec.max_total:
        parts.append(f"cart total must be ≤ ₹{spec.max_total}")
    if spec.max_eta:
        parts.append(f"ETA ≤ {spec.max_eta} min")
    if spec.min_spice:
        parts.append(f"spice ≥ {spec.min_spice}")
    if spec.max_spice:
        parts.append(f"spice ≤ {spec.max_spice}")
    if spec.light:
        parts.append("light meal")
    if spec.meal:
        parts.append(f"meal: {spec.meal}")
    if spec.dessert:
        parts.append("dessert")
    if spec.allergens:
        parts.append("avoid: " + ", ".join(spec.allergens))
    if spec.diet:
        parts.append(f"diet for this chat: {spec.diet}")
    return "; ".join(parts)


async def _edit(t: Turn, p: Parsed, cart: dict) -> AsyncIterator[dict]:
    items = cart["items"]

    def find(target: str | None) -> dict | None:
        if not target:
            return items[-1]
        words = set(re.findall(r"[a-z]+", target.lower())) - {"the", "a", "my", "one", "dish"}
        scored = [(len(words & set(re.findall(r"[a-z]+", i["name"].lower()))), i) for i in items]
        best = max(scored, key=lambda x: x[0])
        return best[1] if best[0] > 0 else None

    if p.swap_target:
        line = find(p.swap_target)
        if line is None:
            for e in t.new_tool_events():
                yield e
            yield t.say(Reply(f"I don't see “{p.swap_target}” in your cart.", f"Cart mein “{p.swap_target}” nahi hai."))
            return
        ok, menu = await t.runner.call("get_menu", {"restaurant_id": cart["restaurant_id"]})
        candidates = [d for d in (menu.get("dishes", []) if ok else []) if d["dish_id"] != line["dish_id"]]
        if p.less_spicy or p.max_spice:
            candidates = [d for d in candidates if d["spice_level"] < line["spice_level"]]
        if p.min_spice:
            candidates = [d for d in candidates if d["spice_level"] > line["spice_level"]]
        if p.dish_names:
            named = [d for d in candidates if p.dish_names[0].lower() in d["name"].lower()]
            candidates = named or candidates
        if not candidates:
            for e in t.new_tool_events():
                yield e
            yield t.say(
                Reply(
                    f"There's nothing at this restaurant that fits as a swap for {line['name']}.",
                    f"Is restaurant mein {line['name']} ka koi swap nahi mila.",
                )
            )
            return
        target_words = set(re.findall(r"[a-z]+", line["name"].lower()))
        best = max(
            candidates,
            key=lambda d: (
                len(target_words & set(re.findall(r"[a-z]+", d["name"].lower()))),
                -abs(d["price"] - line["unit_price"]) / 100,
                d["rating"],
            ),
        )
        await t.runner.call("update_cart_item", {"dish_id": line["dish_id"], "quantity": 0})
        ok, res = await t.runner.call("add_to_cart", {"dish_id": best["dish_id"], "quantity": line["quantity"]})
        for e in t.new_tool_events():
            yield e
        if not ok:
            yield t.say(Reply(f"I couldn't make that swap: {res}"))
            return
        yield t.say(
            Reply(
                f"Swapped {line['name']} (spice {line['spice_level']}/5) for {best['name']} (spice {best['spice_level']}/5, {rupees(best['price'])}).",
                f"{line['name']} ki jagah {best['name']} daal diya (spice {best['spice_level']}/5, {rupees(best['price'])}).",
            )
        )
    elif p.remove_target:
        line = find(p.remove_target)
        if line is None:
            yield t.say(
                Reply(f"I don't see “{p.remove_target}” in your cart.", f"Cart mein “{p.remove_target}” nahi hai.")
            )
            return
        await t.runner.call("update_cart_item", {"dish_id": line["dish_id"], "quantity": 0})
        for e in t.new_tool_events():
            yield e
        yield t.say(Reply(f"Removed {line['name']}.", f"{line['name']} hata diya."))
    else:
        line = find(None)
        qty = p.set_quantity if p.set_quantity else line["quantity"] + 1
        ok, res = await t.runner.call("update_cart_item", {"dish_id": line["dish_id"], "quantity": qty})
        for e in t.new_tool_events():
            yield e
        if not ok:
            yield t.say(Reply(f"I couldn't change that: {res}"))
            return
        yield t.say(Reply(f"Updated: {qty}× {line['name']}.", f"Update kiya: {qty}× {line['name']}."))

    cart = await _cart(t)
    for e in t.new_tool_events():
        yield e
    if cart["items"]:
        async for e in _preview(t):
            yield e
    else:
        yield t.say(Reply("Your cart is empty now.", "Cart ab khaali hai."))
