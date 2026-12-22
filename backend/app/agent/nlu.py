"""Deterministic reading of a user message.

This runs on every turn, before and independently of the LLM. Anything that
protects the user (diet, allergens, a price ceiling, yes/no to an order) is
extracted here so it can be enforced in code.
"""

import re
from dataclasses import dataclass, field

from ..guardrails import ALLERGEN_SYNONYMS, DIET_SYNONYMS
from ..services.catalog import CUISINE_KEYWORDS, base_dish_name, catalog, detect_cuisine

NUMBER_WORDS = {
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
    "eleven": 11,
    "twelve": 12,
    "fifteen": 15,
    "twenty": 20,
    "a couple": 2,
    "couple": 2,
    "a dozen": 12,
    "dozen": 12,
    "ek": 1,
    "teen": 3,
    "char": 4,
    "chaar": 4,
    "paanch": 5,
    "panch": 5,
    "das": 10,
}
_NUM = r"(\d+|" + "|".join(sorted(map(re.escape, NUMBER_WORDS), key=len, reverse=True)) + r")"

HINGLISH_MARKERS = {
    "kuch",
    "chahiye",
    "karo",
    "kar",
    "mujhe",
    "mera",
    "meri",
    "bhai",
    "yaar",
    "mein",
    "andar",
    "wala",
    "wali",
    "haan",
    "nahi",
    "nahin",
    "accha",
    "acha",
    "teekha",
    "tikha",
    "khana",
    "bhejo",
    "dena",
    "de",
    "do",
    "ke",
    "ka",
    "ki",
    "hai",
    "hain",
    "aur",
    "bhi",
    "jaldi",
    "sasta",
    "kitna",
    "kab",
    "aayega",
    "thoda",
    "zyada",
    "kam",
    "bina",
    "rupaye",
    "rupay",
    "liye",
    "abhi",
    "batao",
    "mangao",
    "manga",
    "dedo",
    "chalega",
    "theek",
}

AFFIRM = re.compile(
    r"^\s*(yes+|yeah|yep|yup|ya|y|sure|ok(ay)?|okk|confirm(ed)?|go ahead|do it|place it|place (the )?order|"
    r"please do|sounds good|perfect|haan?|haa|han|ji|ji haan|theek hai|thik hai|kar do|kardo|done|"
    r"yes,? (please|place it|go ahead|confirm)|yes please|order it|book it|chalega|bilkul|"
    r"haan,? kar do|haan,? order kar do|order kar do|kar dijiye|order kar dijiye)"
    r"[\s.!,]*(please|pls|plz|ji|bhai|confirm(ed)?|go ahead|place it|place the order|₹?\s?\d+)?[\s.!]*$",
    re.IGNORECASE,
)
DENY = re.compile(
    r"^\s*(no+|nope|nah|not now|abhi nahi|abhi nahin|abhi mat|don'?t|do not|stop|wait|hold on|nahi|nahin|mat karo|rehne do|cancel( that| it)?|"
    r"never ?mind)\b",
    re.IGNORECASE,
)


@dataclass
class Parsed:
    text: str
    lowered: str
    affirm: bool = False
    deny: bool = False
    diet: str | None = None
    allergens: set[str] = field(default_factory=set)
    max_total: int | None = None
    max_eta: int | None = None
    quantity: int | None = None
    min_spice: int | None = None
    max_spice: int | None = None
    less_spicy: bool = False
    light: bool = False
    meal: str | None = None
    dessert: bool = False
    cuisine: str | None = None
    dish_names: list[str] = field(default_factory=list)
    keywords: list[str] = field(default_factory=list)
    restaurant_phrase: str | None = None
    recommend: bool = False
    delegate: bool = False
    set_quantity: int | None = None
    add_more: bool = False
    swap_target: str | None = None
    remove_target: str | None = None
    track: bool = False
    cancel_order: bool = False
    clear_cart: bool = False
    usual: bool = False
    show_cart: bool = False
    greeting: bool = False
    suggest: bool = False
    hinglish: bool = False

    @property
    def food_signal(self) -> bool:
        return bool(
            self.dish_names
            or self.keywords
            or self.cuisine
            or self.restaurant_phrase
            or self.min_spice
            or self.max_spice
            or self.light
            or self.meal
            or self.dessert
            or self.diet
            or self.allergens
            or self.max_total
            or self.delegate
            or self.suggest
        )

    @property
    def is_edit(self) -> bool:
        return bool(self.set_quantity or self.swap_target or self.remove_target or self.add_more)


def _num(raw: str) -> int | None:
    raw = raw.strip().lower()
    if raw.isdigit():
        return int(raw)
    return NUMBER_WORDS.get(raw)


_DISH_NAMES: list[tuple[str, set[str]]] = []
_GENERIC = {"veg", "special", "regular", "large", "combo"}


def _dish_names() -> list[tuple[str, set[str]]]:
    global _DISH_NAMES
    if not _DISH_NAMES and catalog.dishes:
        names = sorted({base_dish_name(d.name) for d in catalog.dishes.values()})
        _DISH_NAMES = [(n, {_singular(t) for t in re.findall(r"[a-z]+", n.lower())}) for n in names]
    return _DISH_NAMES


def _singular(t: str) -> str:
    return t[:-1] if len(t) > 3 and t.endswith("s") and not t.endswith("ss") else t


def find_dishes(lowered: str) -> list[str]:
    """Dish names the message refers to, best match first.

    A name matches when the message contains all of it, or at least two of its words
    ("chicken biryani" → Hyderabadi Chicken Biryani, not Mutton Biryani).
    """
    words = {_singular(w) for w in re.findall(r"[a-z]+", lowered)}
    scored = []
    for name, tokens in _dish_names():
        significant = tokens - _GENERIC or tokens
        overlap = words & significant
        if overlap and (overlap == significant or len(overlap) >= 2):
            scored.append((len(overlap) / len(significant), len(overlap), name))
    scored.sort(reverse=True)
    out: list[str] = []
    for _cov, _n, name in scored:
        if not any(set(name.lower().split()) <= set(o.lower().split()) for o in out):
            out.append(name)
    return out


def dish_keywords(lowered: str) -> list[str]:
    """Words that appear in dish names ("chicken", "paneer"), for searches that name no full dish."""
    vocab = set().union(*(t for _, t in _dish_names())) - _GENERIC if _dish_names() else set()
    excluded = set(ALLERGEN_SYNONYMS) | {_singular(a) for a in ALLERGEN_SYNONYMS} | set(DIET_SYNONYMS) | {"egg"}
    return [
        w
        for w in dict.fromkeys(_singular(x) for x in re.findall(r"[a-z]+", lowered))
        if w in vocab and w not in excluded
    ]


_ALLERGEN_WORDS = sorted(ALLERGEN_SYNONYMS, key=len, reverse=True) + ["nuts", "nut"]
_ALLERGEN_ALT = "|".join(re.escape(w) for w in _ALLERGEN_WORDS)


def _allergens(lowered: str) -> set[str]:
    found: set[str] = set()
    patterns = [
        rf"\b(?:no|without|avoid|avoiding|skip|minus|bina|except)\s+(?:any\s+)?({_ALLERGEN_ALT})\b",
        rf"\ballergic\s+to\s+((?:{_ALLERGEN_ALT})(?:\s*(?:,|and|&|or)\s*(?:{_ALLERGEN_ALT}))*)",
        rf"\b({_ALLERGEN_ALT})[\s-]*(?:free|allergy|allergic|intolerant|intolerance)\b",
        rf"\b(?:can'?t|cannot|don'?t)\s+(?:eat|have)\s+({_ALLERGEN_ALT})\b",
        # Hinglish: "badam se allergy hai", "jhinga mat dalna", "anda nahi khata"
        rf"\b({_ALLERGEN_ALT})\s+se\s+(?:allergy|allergic)\b",
        rf"\b({_ALLERGEN_ALT})\s+(?:mat|nahi|nahin)\s+(?:dalna|daalna|dalo|daalo|chahiye|khata|khati|kha\s+sakt[ai])\b",
    ]
    for p in patterns:
        for m in re.finditer(p, lowered):
            for word in re.split(r"\s*(?:,|&|\band\b|\bor\b)\s*", m.group(1)):
                word = word.strip()
                if word in ("nut", "nuts"):
                    found.update({"peanut", "tree_nut"})
                elif word in ALLERGEN_SYNONYMS:
                    found.add(ALLERGEN_SYNONYMS[word])
    if re.search(r"\b(lactose intolerant|vegan)\b", lowered):
        found.add("dairy")
    if "vegan" in lowered:
        found.add("egg")
    return found


def _diet(lowered: str) -> str | None:
    if re.search(r"\bjain\b", lowered):
        return "jain"
    if re.search(r"\b(non[- ]?veg|nonvegetarian|non-vegetarian)\b", lowered):
        return None  # a request for meat never relaxes the profile diet; nothing to tighten
    if re.search(r"\b(eggetarian|egg is fine|eggs are fine|only eggs?)\b", lowered):
        return "eggetarian"
    if re.search(r"\b(vegetarian|veg only|pure veg|i am veg|i'm veg|im veg|no meat|vegan|shakahari|veggie)\b", lowered):
        return "veg"
    if re.search(r"^\s*veg\b|\bveg (food|meal|dinner|lunch|thali|options?|dish(es)?)\b", lowered):
        return "veg"
    return None


def parse(text: str) -> Parsed:
    lowered = " ".join(text.lower().replace("₹", " rs ").split())
    p = Parsed(text=text, lowered=lowered)
    words = set(re.findall(r"[a-z]+", lowered))
    p.hinglish = len(words & HINGLISH_MARKERS) >= 2 or bool(
        words & {"chahiye", "haan", "nahi", "teekha", "mangao", "karo", "kuch"}
    )

    p.affirm = bool(AFFIRM.match(lowered))
    p.deny = not p.affirm and bool(DENY.match(lowered))
    p.greeting = bool(
        re.fullmatch(r"(hi+|hello|hey+|namaste|hola|yo|good (morning|afternoon|evening))[\s!.]*", lowered)
    )

    p.diet = _diet(lowered)
    p.allergens = _allergens(lowered)

    m = re.search(
        r"\b(?:under|below|less than|within|upto|up to|max(?:imum)?|budget(?: of| is)?|not more than|no more than|"
        r"at most|cheaper than)\s*(?:rs\.?|inr|rupees)?\s*(\d{2,5})\b",
        lowered,
    ) or re.search(r"\b(\d{2,5})\s*(?:rs|rupees|rupaye|inr)?\s*(?:ke andar|tak|se kam|ke neeche|max)\b", lowered)
    if m:
        p.max_total = int(m.group(1))

    m = re.search(r"\b(?:in|within|under|less than|by)\s*(\d{1,3})\s*(?:min|mins|minutes)\b", lowered) or re.search(
        r"\b(\d{1,3})\s*(?:min|mins|minute|minutes)\s*(?:mein|me|tak|or less|max)\b", lowered
    )
    if m:
        p.max_eta = int(m.group(1))
        if p.max_total == p.max_eta:
            p.max_total = None

    m = re.search(
        rf"\b(?:make|change|update) (?:it|that|them|this|the order)\s*(?:to\s*)?{_NUM}\b", lowered
    ) or re.search(rf"^\s*{_NUM}\s*(?:of them|please|pls)?\s*(?:kar do|karo)?\s*$", lowered)
    if m:
        p.set_quantity = _num(m.group(1))

    if re.search(r"\b(one more|another one|add (one )?more|ek aur|aur ek)\b", lowered):
        p.add_more = True
    if re.search(r"\b(also add|add also|plus|as well|along with|aur bhi|bhi add)\b", lowered) or lowered.startswith(
        "add "
    ):
        p.add_more = True

    m = re.search(r"\b(?:swap|replace|change)\s+(?:the\s+|my\s+)?([a-z ]+?)\s+(?:for|with|to)\b", lowered)
    if m:
        p.swap_target = m.group(1).strip()
    m = re.search(
        r"\b(?:remove|drop|delete|take out|hata do|hatao)\s+(?:the\s+|my\s+)?([a-z ]+?)(?:\s+from.*)?$", lowered
    )
    if m and m.group(1).strip() not in ("it", "everything", "all"):
        p.remove_target = m.group(1).strip()

    m = re.search(rf"\bfor\s+{_NUM}\b(?!\s*(?:rs|rupees|min))", lowered) or re.search(
        rf"\b{_NUM}\s+(?:plates?|portions?|servings?|people|persons?|of us|log|logon)\b", lowered
    )
    if m and _num(m.group(1)):
        p.quantity = _num(m.group(1))
    if p.quantity is None:
        m = re.search(rf"\b(?:order|get|want|need|send|mangao|bhejo)?\s*{_NUM}\s+([a-z]+)", lowered)
        if m and _num(m.group(1)) and not re.match(r"(min|mins|minutes|rs|rupees|km|of)\b", m.group(2)):
            n = _num(m.group(1))
            if (m.group(1) != "do" or p.hinglish) and n and n <= 50:
                p.quantity = n
    if p.set_quantity and p.quantity == p.set_quantity:
        p.quantity = None

    if re.search(
        r"\b(less spicy|not (too |very |that )?spicy|mild|milder|kam teekha|kam tikha|no spice|bland)\b", lowered
    ):
        p.less_spicy = True
        p.max_spice = 2
    elif re.search(r"\b(spicy|spicier|teekha|tikha|hot and spicy|fiery|extra spicy)\b", lowered):
        p.min_spice = 4
    if re.search(r"\b(light|halka|healthy|not heavy)\b", lowered):
        p.light = True
    m = re.search(r"\b(breakfast|lunch|dinner|snack|snacks|supper|nashta)\b", lowered)
    if m:
        p.meal = {"supper": "dinner", "snacks": "snack", "nashta": "breakfast"}.get(m.group(1), m.group(1))
    if re.search(r"\b(dessert|desserts|sweet|sweets|mithai|meetha)\b", lowered):
        p.dessert = True

    cuisine = detect_cuisine(lowered)
    if cuisine and cuisine != "Healthy" and not (cuisine == "Desserts" and p.dessert):
        p.cuisine = cuisine
    if cuisine == "Healthy" and not p.light:
        p.cuisine = cuisine

    p.dish_names = find_dishes(lowered)
    if not p.dish_names:
        found = dish_keywords(lowered)
        p.keywords = [k for k in found if k not in {"rice", "masala", "curry"} or len(found) == 1]
    named = " ".join(p.dish_names).lower()
    if p.cuisine and any(k in named for k, v in CUISINE_KEYWORDS.items() if v == p.cuisine):
        p.cuisine = None  # "paneer biryani" names a dish; the cuisine word is part of it

    m = re.search(
        r"\b(?:from|at)\s+([a-z0-9 '&-]+?)(?=\s*(?:[,.?!;]|$|\bwhatever\b|\banything\b|\bsomething\b|\bplease\b|\bpls\b|\band\b|\border\b))",
        lowered,
    )
    if m and not re.match(
        r"(home|work|office|the office|my place|last time|night|lunch|dinner|\d)", m.group(1).strip()
    ):
        p.restaurant_phrase = m.group(1).strip()

    p.recommend = bool(
        re.search(
            r"\b(whatever (they|you) recommend|recommend|their best|best seller|bestseller|signature|popular)\b",
            lowered,
        )
    )
    p.delegate = bool(
        re.search(
            r"\b(surprise me|anything( is fine| works)?|you (choose|pick|decide)|up to you|dealer'?s choice|kuch bhi|aap dekh lo)\b",
            lowered,
        )
    )
    p.suggest = bool(
        re.search(r"\b(suggest|suggestion|what should i (eat|order|have)|kya khaun|kya mangau|ideas?)\b", lowered)
    )

    p.track = bool(
        re.search(
            r"\b(track|where is my|where's my|status of|order status|kab aayega|kitna time|eta of my|how long)\b",
            lowered,
        )
    )
    p.cancel_order = bool(re.search(r"\b(cancel (my |the |this )?order|order cancel)\b", lowered))
    p.clear_cart = bool(re.search(r"\b(clear|empty|reset) (the |my )?cart\b|\bstart over\b", lowered))
    p.usual = bool(
        re.search(
            r"\b(the usual|my usual|same as (last time|before)|repeat (my )?(last )?order|order again|wahi purana)\b",
            lowered,
        )
    )
    p.show_cart = bool(re.search(r"\b(show|what'?s in|view|see) (my |the )?cart\b", lowered))
    return p
