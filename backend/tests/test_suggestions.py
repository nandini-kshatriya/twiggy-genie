from datetime import datetime

from app.geo import IST
from app.services.suggestions import WEEKEND_PROMPT, meal_slot, slot_prompts


def at(day: int, hour: int) -> datetime:
    # 21 Dec 2026 is a Monday, so day 26 is Saturday and 27 is Sunday.
    return datetime(2026, 12, day, hour, 0, tzinfo=IST)


def test_meal_slots_follow_ist_hours():
    assert meal_slot(at(21, 8)) == "breakfast"
    assert meal_slot(at(21, 13)) == "lunch"
    assert meal_slot(at(21, 17)) == "snacks"
    assert meal_slot(at(21, 20)) == "dinner"
    assert meal_slot(at(21, 1)) == "late night"


def test_weekend_treat_only_on_weekend_meals():
    assert slot_prompts(at(26, 13))[1][0] == WEEKEND_PROMPT
    assert slot_prompts(at(27, 20))[1][0] == WEEKEND_PROMPT
    assert WEEKEND_PROMPT not in slot_prompts(at(23, 13))[1]
    assert WEEKEND_PROMPT not in slot_prompts(at(26, 8))[1]
