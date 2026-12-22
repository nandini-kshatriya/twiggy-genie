import secrets

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..geo import CITY_CENTRES, normalize_city
from ..guardrails import normalize_allergens, normalize_diet
from ..models import Profile, User
from ..security import hash_password
from .errors import Conflict, DomainError


def build_profile(
    diet: str | None,
    allergens: list[str] | None,
    city: str | None,
    budget: int | None,
    address_line: str | None = None,
    lat: float | None = None,
    lng: float | None = None,
) -> dict:
    norm_diet = normalize_diet(diet) if diet else "nonveg"
    if norm_diet is None:
        raise DomainError("INVALID_DIET", "diet must be one of veg, jain, eggetarian, nonveg.")
    norm_city = normalize_city(city) if city else "Bengaluru"
    if norm_city is None:
        raise DomainError("UNKNOWN_CITY", f"city must be one of {', '.join(CITY_CENTRES)}.")
    allergen_list = list(allergens or [])
    if diet and diet.strip().lower() == "vegan":
        allergen_list += ["dairy", "egg"]
    if budget is not None and (budget < 50 or budget > 100000):
        raise DomainError("INVALID_BUDGET", "budget must be between 50 and 100000.")
    c_lat, c_lng, c_line = CITY_CENTRES[norm_city]
    return {
        "diet": norm_diet,
        "allergens": normalize_allergens(allergen_list),
        "city": norm_city,
        "default_budget": int(budget) if budget is not None else 500,
        "address_line": (address_line or "").strip() or c_line,
        "lat": lat if lat is not None else c_lat,
        "lng": lng if lng is not None else c_lng,
    }


def create_user(
    session: Session,
    email: str,
    password: str | None,
    name: str = "",
    profile: dict | None = None,
    is_eval: bool = False,
) -> User:
    email = email.strip().lower()
    if session.scalars(select(User).where(User.email == email)).first():
        raise Conflict("EMAIL_TAKEN", "An account with this email already exists.")
    user = User(
        email=email,
        name=name.strip()[:120],
        password_hash=hash_password(password) if password else None,
        is_eval=is_eval,
    )
    user.profile = Profile(**(profile or build_profile(None, None, None, None)))
    session.add(user)
    session.flush()
    return user


def create_eval_user(session: Session, profile: dict) -> User:
    email = f"eval-{secrets.token_hex(8)}@eval.twiggy.local"
    return create_user(session, email, None, name="Eval user", profile=profile, is_eval=True)


def profile_dict(user: User) -> dict:
    p = user.profile
    return {
        "user_id": user.id,
        "email": user.email,
        "name": user.name,
        "diet": p.diet,
        "allergens": list(p.allergens or []),
        "city": p.city,
        "address_line": p.address_line,
        "lat": p.lat,
        "lng": p.lng,
        "budget": p.default_budget,
    }
