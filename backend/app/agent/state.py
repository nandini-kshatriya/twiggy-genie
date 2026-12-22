from dataclasses import asdict, dataclass, field

from ..guardrails import strictest_diet
from .nlu import Parsed


@dataclass
class RequestSpec:
    """What the user is currently asking for. Reset when they start a new request."""

    dish: str | None = None
    keywords: str | None = None
    cuisine: str | None = None
    restaurant_phrase: str | None = None
    quantity: int | None = None
    max_total: int | None = None
    max_eta: int | None = None
    min_spice: int | None = None
    max_spice: int | None = None
    less_spicy: bool = False
    light: bool = False
    meal: str | None = None
    dessert: bool = False
    allergens: list[str] = field(default_factory=list)
    diet: str | None = None

    def effective_diet(self, profile_diet: str) -> str:
        return strictest_diet(profile_diet, self.diet)

    @classmethod
    def from_parsed(cls, p: Parsed, base: "RequestSpec | None" = None) -> "RequestSpec":
        spec = RequestSpec(**asdict(base)) if base else RequestSpec()
        spec.dish = p.dish_names[0] if p.dish_names else spec.dish
        spec.keywords = " ".join(p.keywords) if p.keywords else (None if p.dish_names else spec.keywords)
        spec.cuisine = p.cuisine or (None if p.dish_names else spec.cuisine)
        spec.restaurant_phrase = p.restaurant_phrase or spec.restaurant_phrase
        spec.quantity = p.quantity or spec.quantity
        spec.max_total = p.max_total or spec.max_total
        spec.max_eta = p.max_eta or spec.max_eta
        if p.min_spice:
            spec.min_spice, spec.max_spice, spec.less_spicy = p.min_spice, None, False
        if p.max_spice:
            spec.max_spice, spec.min_spice, spec.less_spicy = p.max_spice, None, p.less_spicy
        if p.light and not spec.max_spice and not spec.min_spice:
            spec.max_spice = 2
        spec.light = spec.light or p.light
        spec.meal = p.meal or spec.meal
        spec.dessert = spec.dessert or p.dessert
        spec.allergens = sorted(set(spec.allergens) | p.allergens)
        spec.diet = strictest_diet(spec.diet, p.diet) if (spec.diet or p.diet) else None
        return spec


@dataclass
class ConversationState:
    # Safety constraints mentioned in chat; they persist for the whole conversation.
    allergens: list[str] = field(default_factory=list)
    diet: str | None = None
    lang: str = "en"
    spec: dict = field(default_factory=dict)
    awaiting: str | None = None  # clarify | confirm | amount_confirm | alternative | new_cart
    pending: dict | None = None  # the open preview: confirmation_id, total, requires_amount_confirmation
    offer: dict | None = None
    clarify_text: str | None = None
    clarify_count: int = 0
    history: list[dict] = field(default_factory=list)
    usual_offered: bool = False

    @classmethod
    def load(cls, raw: dict | None) -> "ConversationState":
        raw = raw or {}
        known = {k: v for k, v in raw.items() if k in cls.__dataclass_fields__}
        return cls(**known)

    def dump(self) -> dict:
        return asdict(self)

    def request_spec(self) -> RequestSpec:
        return RequestSpec(**self.spec) if self.spec else RequestSpec()

    def remember(self, role: str, content: str) -> None:
        self.history.append({"role": role, "content": content[:1200]})
        self.history = self.history[-16:]
