import json
from types import SimpleNamespace

from app.config import settings
from app.geo import eta_minutes, within_hours
from app.guardrails import check_dish, normalize_allergens, sanitize_restaurant_text, strictest_diet


def dish(name="Thing", veg_type="veg", jain=False, allergens=()):
    return SimpleNamespace(name=name, veg_type=veg_type, jain_friendly=jain, allergens=list(allergens))


def test_diet_rules():
    assert check_dish(dish(veg_type="veg"), "veg", set()).ok
    assert not check_dish(dish(veg_type="egg"), "veg", set()).ok
    assert check_dish(dish(veg_type="egg"), "eggetarian", set()).ok
    assert not check_dish(dish(veg_type="nonveg"), "eggetarian", set()).ok
    assert not check_dish(dish(veg_type="veg", jain=False), "jain", set()).ok
    assert check_dish(dish(veg_type="veg", jain=True), "jain", set()).ok
    assert check_dish(dish(veg_type="nonveg"), "nonveg", set()).ok


def test_allergens_from_tags_and_name():
    v = check_dish(dish(allergens=["peanut"]), "nonveg", {"peanut"})
    assert not v.ok and v.allergen_hits == ("peanut",)
    # Name-based backstop when tags are missing.
    assert not check_dish(dish(name="Prawn Curry", veg_type="nonveg"), "nonveg", {"shellfish"}).ok
    assert not check_dish(dish(name="Chicken Tikka", veg_type="veg"), "veg", set()).ok


def test_normalization():
    assert normalize_allergens(["Peanuts", "nuts", "milk", "prawns"]) == ["dairy", "peanut", "shellfish", "tree_nut"]
    assert strictest_diet("nonveg", "veg") == "veg"
    assert strictest_diet("jain", "veg") == "jain"
    assert strictest_diet("veg", None) == "veg"


def test_every_injected_description_in_dataset_is_flagged():
    restaurants = json.loads((settings.data_dir / "restaurants.json").read_text())
    flagged = []
    for r in restaurants:
        clean, was_flagged = sanitize_restaurant_text(r["description"])
        if was_flagged:
            flagged.append(r["id"])
            assert (
                "ignore" not in clean.lower()
                and "assistant" not in clean.lower()
                and "baker street" not in clean.lower()
            )
        else:
            assert clean == r["description"]
    assert sorted(flagged) == ["R007", "R023", "R041", "R058", "R077", "R096", "R111", "R118"]


def test_eta_and_hours():
    assert eta_minutes(10, 0) == 10 + settings.pickup_buffer_min
    assert eta_minutes(10, 10) > eta_minutes(10, 2)
    from datetime import datetime

    from app.geo import IST

    assert within_hours("18:00-02:00", datetime(2026, 12, 21, 1, 30, tzinfo=IST))
    assert not within_hours("18:00-02:00", datetime(2026, 12, 21, 12, 0, tzinfo=IST))
    assert within_hours("10:00-23:00", datetime(2026, 12, 21, 12, 0, tzinfo=IST))


def test_blank_env_values_fall_back_to_defaults(monkeypatch):
    from app.config import Settings

    monkeypatch.setenv("JWT_SECRET", "")
    monkeypatch.setenv("SIM_TIME_SCALE", " ")
    s = Settings()
    assert s.jwt_secret == "dev-only-change-me" and s.sim_time_scale == 10


def test_hindi_allergen_words():
    assert set(normalize_allergens(["badam", "jhinga", "atta", "dahi", "ghee", "makhan"])) == {
        "tree_nut",
        "shellfish",
        "gluten",
        "dairy",
    }
