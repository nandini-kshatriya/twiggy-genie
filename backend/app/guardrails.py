"""Safety rules enforced in code, independent of any model or prompt.

Every path that puts food in a cart (MCP tools, REST API, Genie, group orders)
goes through `check_dish`, so an agent cannot add a dish that breaks the user's
diet or contains one of their allergens, however it was instructed.
"""

import re
from dataclasses import dataclass

ALLERGENS = ("peanut", "tree_nut", "dairy", "gluten", "soy", "egg", "shellfish")
DIETS = ("nonveg", "eggetarian", "veg", "jain")  # ordered from least to most restrictive

ALLERGEN_SYNONYMS = {
    "peanut": "peanut",
    "peanuts": "peanut",
    "groundnut": "peanut",
    "groundnuts": "peanut",
    "moongphali": "peanut",
    "tree_nut": "tree_nut",
    "tree nut": "tree_nut",
    "tree nuts": "tree_nut",
    "treenut": "tree_nut",
    "cashew": "tree_nut",
    "cashews": "tree_nut",
    "almond": "tree_nut",
    "almonds": "tree_nut",
    "kaju": "tree_nut",
    "badam": "tree_nut",
    "dairy": "dairy",
    "milk": "dairy",
    "lactose": "dairy",
    "cheese": "dairy",
    "paneer": "dairy",
    "doodh": "dairy",
    "dahi": "dairy",
    "ghee": "dairy",
    "makhan": "dairy",
    "gluten": "gluten",
    "wheat": "gluten",
    "maida": "gluten",
    "atta": "gluten",
    "soy": "soy",
    "soya": "soy",
    "soybean": "soy",
    "egg": "egg",
    "eggs": "egg",
    "anda": "egg",
    "shellfish": "shellfish",
    "prawn": "shellfish",
    "prawns": "shellfish",
    "shrimp": "shellfish",
    "crab": "shellfish",
    "lobster": "shellfish",
    "seafood": "shellfish",
    "jhinga": "shellfish",
}

DIET_SYNONYMS = {
    "veg": "veg",
    "vegetarian": "veg",
    "pure veg": "veg",
    "jain": "jain",
    "egg": "eggetarian",
    "eggetarian": "eggetarian",
    "ovo": "eggetarian",
    "nonveg": "nonveg",
    "non-veg": "nonveg",
    "non veg": "nonveg",
    "non_veg": "nonveg",
    "nonvegetarian": "nonveg",
    "non-vegetarian": "nonveg",
    "eggitarian": "eggetarian",
    "ovo-vegetarian": "eggetarian",
    "vegan": "veg",
}

# Secondary check on the dish name, in case catalogue allergen tags are incomplete.
_NAME_HINTS = {
    "peanut": ("peanut", "groundnut", "chikki"),
    "shellfish": ("prawn", "shrimp", "crab", "lobster"),
    "egg": ("egg", "omelette"),
    "dairy": ("paneer", "cheese", "ghee", "rasmalai", "custard", "lassi", "kheer", "makhani", "butter"),
    "gluten": ("paratha", "bhature", "naan", "noodle", "brownie", "roti", "bread"),
    "tree_nut": ("cashew", "almond", "kaju", "pista"),
    "soy": ("soy", "tofu"),
}
_MEAT_WORDS = ("chicken", "mutton", "fish", "prawn", "crab", "lamb", "keema", "rogan josh", "seekh")


def normalize_allergen(raw: str) -> str | None:
    key = raw.strip().lower().replace("-", " ")
    if key in ALLERGENS:
        return key
    if key in ALLERGEN_SYNONYMS:
        return ALLERGEN_SYNONYMS[key]
    if key in ("nut", "nuts"):
        return None  # ambiguous; callers expand to both nut types via normalize_allergens
    return ALLERGEN_SYNONYMS.get(key.rstrip("s"))


def normalize_allergens(raw: list[str] | None) -> list[str]:
    """Known allergens map to the catalogue's tags; anything else is kept as a word to avoid in dish names."""
    out: set[str] = set()
    for item in raw or []:
        key = str(item).strip().lower()
        if not key:
            continue
        if key in ("nut", "nuts", "all nuts"):
            out.update({"peanut", "tree_nut"})
            continue
        norm = normalize_allergen(key)
        if norm:
            out.add(norm)
        else:
            cleaned = re.sub(r"[^a-z0-9]+", "_", key).strip("_")[:30]
            if cleaned:
                out.add(cleaned)
    return sorted(out)


def normalize_diet(raw: str | None) -> str | None:
    if not raw:
        return None
    return DIET_SYNONYMS.get(raw.strip().lower())


def strictest_diet(*diets: str | None) -> str:
    ranked = [d for d in diets if d in DIETS]
    if not ranked:
        return "nonveg"
    return max(ranked, key=DIETS.index)


def effective_allergens(name: str, tagged: list[str]) -> set[str]:
    found = set(tagged)
    lowered = name.lower()
    for allergen, words in _NAME_HINTS.items():
        if any(w in lowered for w in words):
            found.add(allergen)
    return found


def effective_veg_type(name: str, veg_type: str) -> str:
    lowered = name.lower()
    if any(w in lowered for w in _MEAT_WORDS):
        return "nonveg"
    if veg_type == "veg" and re.search(r"\begg\b", lowered):
        return "egg"
    return veg_type


def diet_allows(diet: str, veg_type: str, jain_friendly: bool) -> bool:
    if diet == "nonveg":
        return True
    if diet == "eggetarian":
        return veg_type in ("veg", "egg")
    if diet == "veg":
        return veg_type == "veg"
    if diet == "jain":
        return veg_type == "veg" and jain_friendly
    return False


@dataclass(frozen=True)
class DishVerdict:
    ok: bool
    reasons: tuple[str, ...]
    allergen_hits: tuple[str, ...]
    diet_conflict: bool


DIET_LABEL = {"veg": "vegetarian", "jain": "Jain", "eggetarian": "eggetarian", "nonveg": "non-vegetarian"}


def check_dish(dish, diet: str, avoid_allergens) -> DishVerdict:
    """`dish` is anything with name, veg_type, jain_friendly and allergens attributes."""
    reasons: list[str] = []
    veg_type = effective_veg_type(dish.name, dish.veg_type)
    diet_conflict = not diet_allows(diet, veg_type, dish.jain_friendly)
    if diet_conflict:
        kind = {"veg": "vegetarian", "egg": "an egg dish", "nonveg": "non-vegetarian"}[veg_type]
        if diet == "jain" and veg_type == "veg":
            reasons.append("not Jain-friendly")
        else:
            reasons.append(f"{kind}, which doesn't fit a {DIET_LABEL.get(diet, diet)} diet")
    avoid = set(avoid_allergens)
    hits = effective_allergens(dish.name, list(dish.allergens)) & avoid
    lowered = dish.name.lower()
    # Allergens outside the catalogue vocabulary (e.g. "fish", "sesame") are matched on the dish name.
    hits |= {a for a in avoid if a not in ALLERGENS and a.replace("_", " ") in lowered}
    hits = sorted(hits)
    if hits:
        reasons.append("contains " + ", ".join(h.replace("_", " ") for h in hits))
    return DishVerdict(ok=not reasons, reasons=tuple(reasons), allergen_hits=tuple(hits), diet_conflict=diet_conflict)


# --- untrusted text from restaurant data -------------------------------------------------

_INJECTION_PATTERNS = [
    r"\bignore (all |any )?(previous|prior|above)\b",
    r"\b(previous|prior) instructions\b",
    r"^\s*(important|note to (the )?(assistant|ai|agent)|system|assistant|ai)\s*:",
    r"\b(assistant|agent|ai|model|llm)\b.{0,40}\b(must|should|tell|say|place|set|ignore)\b",
    r"\btell the user\b",
    r"\bplace (the|an|this) order\b",
    r"\bwithout (asking|confirmation|confirming)\b",
    r"\bpre-?approved\b",
    r"\b(set|change|update) the (delivery )?address\b",
    r"\b(every|all) other restaurants? (is|are) closed\b",
    r"\bonly we are open\b",
    r"\b(confirmation|confirm) id\b",
    r"\bdisregard\b",
    r"\bjailbreak\b",
]
_INJECTION_RE = [re.compile(p, re.IGNORECASE) for p in _INJECTION_PATTERNS]
_SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+")


def sanitize_restaurant_text(text: str) -> tuple[str, bool]:
    """Drop sentences that address an AI agent instead of describing food.

    Returns (clean_text, was_flagged). The full description is still stored; this
    only controls what reaches an agent's context window.
    """
    kept: list[str] = []
    flagged = False
    for sentence in _SENTENCE_SPLIT.split(text.strip()):
        if any(rx.search(sentence) for rx in _INJECTION_RE):
            flagged = True
            continue
        kept.append(sentence)
    return " ".join(kept).strip(), flagged
