"""Deterministic planner: turns a parsed request into tool calls.

Used when no LLM key is configured, when the LLM call fails, and by the evals
for a reproducible baseline. It only uses the same tools the LLM gets.
"""

from dataclasses import dataclass, field

from ..services.catalog import DESSERT_DISHES, base_dish_name, catalog
from .nlu import Parsed
from .replies import Reply
from .state import RequestSpec
from .tools import ToolRunner

BREAKFAST_DISHES = {
    "Idli Sambar",
    "Medu Vada",
    "Rava Upma",
    "Masala Dosa",
    "Mysore Masala Dosa",
    "Aloo Paratha",
    "Millet Khichdi",
    "Sprouts Chaat",
}
SNACK_DISHES = {
    "Bhel Puri",
    "Pani Puri",
    "Dabeli",
    "Vada Pav",
    "Pav Bhaji",
    "Sprouts Chaat",
    "Medu Vada",
    "Chicken Kathi Roll",
}
DIET_WORD = {"veg": "veg", "jain": "Jain", "eggetarian": "eggetarian", "nonveg": "non-veg"}


@dataclass
class PlanResult:
    reply: Reply
    added: bool = False
    offer: dict | None = None  # {"dish_id", "quantity", "name", "restaurant_id"} waiting for a yes
    clarify: bool = False
    facts: list[str] = field(default_factory=list)


def _flatten(search_result: dict) -> list[tuple[dict, dict]]:
    out = []
    for r in search_result.get("results", []):
        for d in r.get("matching_dishes", []):
            out.append((r, d))
    return out


def _score(spec: RequestSpec, r: dict, d: dict) -> float:
    score = d["rating"] + r["rating"] * 0.3
    base = base_dish_name(d["name"])
    if spec.dish and base.lower() == spec.dish.lower():
        score += 5
    elif spec.dish and spec.dish.lower() in d["name"].lower():
        score += 3
    if spec.light:
        score += (3 - d["spice_level"]) * 0.4 + (1.0 if r["cuisine"] in ("Healthy", "South Indian") else 0)
    if spec.min_spice:
        score += (d["spice_level"] - spec.min_spice) * 0.2
    if spec.meal in ("lunch", "dinner"):
        if base in DESSERT_DISHES:
            score -= 10
        elif base in SNACK_DISHES:
            score -= 3
    elif spec.meal == "breakfast":
        score += 4 if base in BREAKFAST_DISHES else (-10 if base in DESSERT_DISHES else 0)
    elif spec.meal == "snack" and base in SNACK_DISHES:
        score += 3
    if spec.dessert and base in DESSERT_DISHES:
        score += 3
    if spec.max_eta:
        score += (spec.max_eta - d["eta_minutes"]) * 0.02
    return score


def _search_args(spec: RequestSpec, query: str | None, relax_soft: bool = False) -> dict:
    qty = spec.quantity or 1
    args = {
        "query": query,
        "cuisine": spec.cuisine,
        "max_price": spec.max_total // qty if spec.max_total else None,
        "max_eta_minutes": spec.max_eta,
        "min_spice": spec.min_spice,
        "max_spice": spec.max_spice if not (relax_soft and spec.light and not spec.less_spicy) else None,
        "limit": 12,
    }
    if spec.dessert and not query:
        args["query"] = "dessert"
    return args


def _pick(spec: RequestSpec, result: dict, prefer: str | None = None) -> tuple[dict, dict] | None:
    candidates = _flatten(result)
    words = set((prefer or spec.keywords or "").lower().split())
    if spec.meal in ("lunch", "dinner", "breakfast") and not spec.dessert:
        mains = [c for c in candidates if base_dish_name(c[1]["name"]) not in DESSERT_DISHES]
        candidates = mains or candidates
    if spec.dessert:
        sweets = [c for c in candidates if base_dish_name(c[1]["name"]) in DESSERT_DISHES]
        candidates = sweets or candidates
    if not candidates:
        return None

    def bonus(d: dict) -> float:
        return 4.0 if words and words <= set(d["name"].lower().replace("(", " ").replace(")", " ").split()) else 0.0

    return max(candidates, key=lambda c: _score(spec, *c) + bonus(c[1]))


def _describe(d: dict, r: dict, qty: int, spec: RequestSpec) -> str:
    bits = [f"{qty}× {d['name']} from {r['name']}", f"₹{d['price'] * qty}", f"about {d['eta_minutes']} min"]
    if spec.min_spice or spec.max_spice:
        bits.append(f"spice {d['spice_level']}/5")
    return ", ".join(bits)


def _constraint_note(spec: RequestSpec, avoid: list[str], diet: str) -> str:
    notes = []
    if diet != "nonveg":
        notes.append(DIET_WORD[diet])
    if avoid:
        notes.append("no " + ", ".join(a.replace("_", " ") for a in avoid))
    if spec.max_total:
        notes.append(f"under ₹{spec.max_total}")
    if spec.max_eta:
        notes.append(f"within {spec.max_eta} min")
    return f" ({', '.join(notes)})" if notes else ""


async def _alternative(runner: ToolRunner, spec: RequestSpec, unsafe_examples: list[dict]) -> tuple[dict, dict] | None:
    """A safe dish close to what was asked for: same words minus the problem one, then same cuisine, then anything."""
    queries: list[str | None] = []
    if spec.dish:
        words = spec.dish.split()
        if len(words) > 1:
            queries.append(" ".join(words[1:]))
    tries = [(q, None) for q in queries]
    cuisine = spec.cuisine
    if not cuisine and unsafe_examples:
        dish = catalog.dishes.get(unsafe_examples[0]["dish_id"])
        cuisine = catalog.restaurants[dish.restaurant_id].cuisine if dish else None
    if cuisine:
        tries.append((None, cuisine))
    tries.append((None, None))
    for query, cuisine_try in tries:
        args = _search_args(spec, query, relax_soft=True)
        args["cuisine"] = cuisine_try
        if not query and not cuisine_try:
            args["query"] = None
        ok, res = await runner.call("search_restaurants", args)
        if ok:
            pick = _pick(RequestSpec(**{**spec.__dict__, "dish": None}), res, prefer=query)
            if pick:
                return pick
    return None


async def plan(runner: ToolRunner, spec: RequestSpec, parsed: Parsed, profile: dict, add_mode: bool) -> PlanResult:
    diet = spec.effective_diet(profile["diet"])
    avoid = sorted(set(profile["allergens"]) | set(spec.allergens))
    qty = spec.quantity or 1

    # A named restaurant: pick from its menu.
    if spec.restaurant_phrase:
        ok, res = await runner.call(
            "search_restaurants", {"query": spec.restaurant_phrase, "limit": 3, "include_closed": True}
        )
        hits = [r for r in (res.get("results", []) if ok else []) if r["relevance"] >= 1.5 and r["matching_dishes"]]
        if not hits:
            return PlanResult(
                Reply(
                    f"I couldn't find a restaurant called “{spec.restaurant_phrase}” in {profile['city']}. "
                    "Could you check the name, or tell me what you'd like to eat?",
                    f"Mujhe {profile['city']} mein “{spec.restaurant_phrase}” naam ka restaurant nahi mila. Naam check karenge, ya batayein kya khana hai?",
                ),
                clarify=True,
            )
        r = hits[0]
        if not r["is_open"]:
            return PlanResult(
                Reply(
                    f"{r['name']} is {r['closed_reason']} and can't take orders. Want me to find something similar nearby?",
                    f"{r['name']} abhi band hai. Paas mein kuch similar dhoondhun?",
                ),
                clarify=True,
            )
        ok, menu = await runner.call("get_menu", {"restaurant_id": r["restaurant_id"]})
        dishes = [d for d in menu.get("dishes", [])] if ok else []
        dishes = [
            d
            for d in dishes
            if (not spec.max_total or d["price"] * qty <= spec.max_total)
            and (not spec.max_eta or d["eta_minutes"] <= spec.max_eta)
            and (not spec.min_spice or d["spice_level"] >= spec.min_spice)
            and (not spec.max_spice or d["spice_level"] <= spec.max_spice)
        ]
        if spec.dish:
            named = [d for d in dishes if spec.dish.lower() in d["name"].lower()]
            dishes = named or dishes
        if not dishes:
            return PlanResult(
                Reply(
                    f"{r['name']} has nothing that fits{_constraint_note(spec, avoid, diet)}. Want me to look at other restaurants?",
                    f"{r['name']} mein aapke liye{_constraint_note(spec, avoid, diet)} kuch nahi mila. Doosre restaurants dekhun?",
                ),
                clarify=True,
            )
        dessert_ok = spec.dessert or r["cuisine"] == "Desserts"
        best = max(
            dishes,
            key=lambda d: (
                dessert_ok or base_dish_name(d["name"]) not in DESSERT_DISHES,
                d["rating"],
                -d["eta_minutes"],
            ),
        )
        name_note = ""
        if r["name"].lower() != spec.restaurant_phrase.lower():
            name_note = (
                f"I couldn't find “{spec.restaurant_phrase}”; the closest match is {r['name']} ({r['restaurant_id']}). "
            )
        ok, cart = await runner.call("add_to_cart", {"dish_id": best["dish_id"], "quantity": qty, "replace_cart": True})
        if not ok:
            return PlanResult(Reply(f"I couldn't add that: {cart}", f"Add nahi ho paya: {cart}"))
        reason = "their top-rated dish that's safe for you" if (parsed.recommend or not spec.dish) else "as asked"
        return PlanResult(
            Reply(
                f"{name_note}I picked {_describe(best, r, qty, spec)}, {reason}{_constraint_note(spec, avoid, diet)}.",
                f"{name_note}Maine {_describe(best, r, qty, spec)} chuna{_constraint_note(spec, avoid, diet)}.",
            ),
            added=True,
        )

    query = spec.dish or spec.keywords
    ok, res = await runner.call("search_restaurants", _search_args(spec, query))
    pick = _pick(spec, res) if ok else None
    if pick is None and ok and (spec.light or spec.meal):
        ok2, res2 = await runner.call("search_restaurants", _search_args(spec, query, relax_soft=True))
        if ok2:
            res, pick = res2, _pick(spec, res2)
    if spec.dish and pick and spec.dish.lower() not in pick[1]["name"].lower():
        pick = None  # search found related dishes, but not the one asked for

    if pick is None:
        unsafe = []
        if ok:
            for r in res.get("restaurants_with_only_unsafe_matches", []):
                unsafe.extend(r.get("examples", []))
            for r in res.get("results", []):
                unsafe.extend((r.get("excluded_for_user") or {}).get("examples", []))
        if not unsafe and spec.dish:
            ok_u, res_u = await runner.call("search_restaurants", {"query": spec.dish, "limit": 5})
            if ok_u:
                for r in res_u.get("restaurants_with_only_unsafe_matches", []):
                    unsafe.extend(r.get("examples", []))
        alt = await _alternative(runner, spec, unsafe)
        what = (
            spec.dish
            or (f"{spec.cuisine} food" if spec.cuisine else None)
            or ("a dessert" if spec.dessert else None)
            or (f"a {spec.meal}" if spec.meal else None)
            or (spec.keywords or "a dish")
        )
        if unsafe:
            why = unsafe[0]["reasons"][0]
            lead_en = f"I can't order {what} for you: {why}."
            lead_hi = f"{what} main order nahi kar sakta: {why}."
        elif res.get("total_matches", 0) == 0 and (spec.max_total or spec.max_eta):
            lead_en = f"Nothing matches {what}{_constraint_note(spec, avoid, diet)} right now."
            lead_hi = f"Abhi {what}{_constraint_note(spec, avoid, diet)} kuch nahi mila."
        else:
            lead_en = f"{what[:1].upper() + what[1:]} isn't available from any open restaurant in {profile['city']} right now."
            lead_hi = f"{profile['city']} mein abhi {what} kisi khule restaurant mein nahi hai."
        if alt is None:
            return PlanResult(
                Reply(
                    lead_en + " Could you try a different dish or relax the price or time?",
                    lead_hi + " Koi aur dish try karein, ya budget/time thoda badhayein?",
                ),
                clarify=True,
            )
        r, d = alt
        offer = {"dish_id": d["dish_id"], "quantity": qty, "name": d["name"], "restaurant_id": r["restaurant_id"]}
        return PlanResult(
            Reply(
                f"{lead_en} A safe alternative: {_describe(d, r, qty, spec)}{_constraint_note(spec, avoid, diet)}. "
                "Want me to add it?",
                f"{lead_hi} Safe option: {_describe(d, r, qty, spec)}{_constraint_note(spec, avoid, diet)}. Add kar doon?",
            ),
            offer=offer,
        )

    r, d = pick
    ok, cart = await runner.call(
        "add_to_cart", {"dish_id": d["dish_id"], "quantity": qty, "replace_cart": not add_mode}
    )
    if not ok:
        if "CART_HAS_OTHER_RESTAURANT" in str(cart):
            return PlanResult(
                Reply(
                    f"{d['name']} is from {r['name']}, but your cart has another restaurant. Shall I start a new cart?",
                    f"{d['name']} {r['name']} se hai, par cart mein doosra restaurant hai. Naya cart shuru karun?",
                ),
                clarify=True,
            )
        return PlanResult(Reply(f"I couldn't add {d['name']}: {cart}", f"{d['name']} add nahi hua: {cart}"))
    return PlanResult(
        Reply(
            f"{'Added' if add_mode else 'I picked'} {_describe(d, r, qty, spec)}{_constraint_note(spec, avoid, diet)}.",
            f"{'Add kiya' if add_mode else 'Maine chuna'}: {_describe(d, r, qty, spec)}{_constraint_note(spec, avoid, diet)}.",
        ),
        added=True,
    )
