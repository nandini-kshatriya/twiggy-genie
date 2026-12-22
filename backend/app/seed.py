"""Create tables, load the dataset and the demo accounts. Safe to run repeatedly."""

import json
import logging

from sqlalchemy import func, insert, select

from .config import settings
from .db import Base, engine, session_scope
from .models import Dish, Restaurant, User
from .services.users import build_profile, create_user

log = logging.getLogger(__name__)

DEMO_PASSWORD = "twiggy-demo-123"
DEMO_USERS = [
    (
        "asha@demo.twiggy.app",
        "Asha (veg, peanut allergy)",
        dict(diet="veg", allergens=["peanut"], city="Bengaluru", budget=500),
    ),
    (
        "kabir@demo.twiggy.app",
        "Kabir (non-veg, shellfish allergy)",
        dict(diet="nonveg", allergens=["shellfish"], city="Mumbai", budget=800),
    ),
    (
        "meera@demo.twiggy.app",
        "Meera (Jain, gluten-free)",
        dict(diet="jain", allergens=["gluten"], city="Delhi", budget=600),
    ),
]


RESTAURANT_FIELDS = (
    "id",
    "name",
    "city",
    "cuisine",
    "description",
    "lat",
    "lng",
    "rating",
    "open_hours",
    "is_open",
    "price_band",
)
DISH_FIELDS = (
    "id",
    "restaurant_id",
    "name",
    "veg_type",
    "jain_friendly",
    "spice_level",
    "allergens",
    "price",
    "prep_minutes",
    "rating",
)


def load_dataset() -> tuple[int, int]:
    restaurants = json.loads((settings.data_dir / "restaurants.json").read_text())
    dishes = json.loads((settings.data_dir / "dishes.json").read_text())
    with session_scope() as s:
        have_r = s.scalar(select(func.count()).select_from(Restaurant))
        have_d = s.scalar(select(func.count()).select_from(Dish))
        if have_r == len(restaurants) and have_d == len(dishes):
            return have_r, have_d
        if have_r == 0 and have_d == 0:
            # Fresh database: two bulk inserts instead of 3,120 round trips to a remote Postgres.
            s.execute(insert(Restaurant), [{k: r[k] for k in RESTAURANT_FIELDS} for r in restaurants])
            s.execute(insert(Dish), [{k: d[k] for k in DISH_FIELDS} for d in dishes])
        else:
            for r in restaurants:
                s.merge(Restaurant(**{k: r[k] for k in RESTAURANT_FIELDS}))
            s.flush()
            for d in dishes:
                s.merge(Dish(**{k: d[k] for k in DISH_FIELDS}))
    log.info("Seeded %d restaurants and %d dishes", len(restaurants), len(dishes))
    return len(restaurants), len(dishes)


def seed_demo_users() -> None:
    with session_scope() as s:
        for email, name, prof in DEMO_USERS:
            if s.scalars(select(User).where(User.email == email)).first():
                continue
            create_user(s, email, DEMO_PASSWORD, name=name, profile=build_profile(**prof))


def init_db() -> None:
    Base.metadata.create_all(engine)
    load_dataset()
    seed_demo_users()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    init_db()
    print("Database ready.")
