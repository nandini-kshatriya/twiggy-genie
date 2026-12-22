from dataclasses import dataclass, field

from sqlalchemy.orm import Session

from ..guardrails import normalize_allergens, strictest_diet
from ..models import Profile
from .errors import NotFound


@dataclass(frozen=True)
class UserContext:
    """Everything the commerce layer needs to know about the caller."""

    user_id: int
    diet: str
    allergens: tuple[str, ...]
    city: str
    lat: float
    lng: float
    budget: int
    address_line: str
    # Per-request tightening (a conversation can add allergens or a stricter diet, never relax them).
    extra_allergens: tuple[str, ...] = field(default_factory=tuple)
    diet_override: str | None = None

    @property
    def effective_diet(self) -> str:
        return strictest_diet(self.diet, self.diet_override)

    @property
    def avoid(self) -> set[str]:
        return set(self.allergens) | set(self.extra_allergens)

    def tightened(self, diet: str | None = None, allergens: list[str] | None = None) -> "UserContext":
        return UserContext(
            user_id=self.user_id,
            diet=self.diet,
            allergens=self.allergens,
            city=self.city,
            lat=self.lat,
            lng=self.lng,
            budget=self.budget,
            address_line=self.address_line,
            extra_allergens=tuple(sorted(set(self.extra_allergens) | set(normalize_allergens(allergens)))),
            diet_override=strictest_diet(self.diet_override, diet) if (diet or self.diet_override) else None,
        )

    def address(self) -> dict:
        return {"line": self.address_line, "city": self.city, "lat": self.lat, "lng": self.lng}


def load_user_context(session: Session, user_id: int) -> UserContext:
    profile = session.get(Profile, user_id)
    if profile is None:
        raise NotFound("USER_NOT_FOUND", "No profile for this user.")
    return UserContext(
        user_id=user_id,
        diet=profile.diet,
        allergens=tuple(normalize_allergens(profile.allergens)),
        city=profile.city,
        lat=profile.lat,
        lng=profile.lng,
        budget=profile.default_budget,
        address_line=profile.address_line,
    )
