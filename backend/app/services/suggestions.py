"""Time-of-day and weather nudges for the chat's suggestion chips."""

import time
from datetime import datetime

import httpx

from ..config import settings
from ..geo import CITY_CENTRES, IST

_WEATHER_CACHE: dict[str, tuple[float, dict | None]] = {}
_CACHE_SECONDS = 1800


def meal_slot(now: datetime | None = None) -> str:
    hour = (now or datetime.now(IST)).astimezone(IST).hour
    if 6 <= hour < 11:
        return "breakfast"
    if 11 <= hour < 16:
        return "lunch"
    if 16 <= hour < 19:
        return "snacks"
    if 19 <= hour < 23:
        return "dinner"
    return "late night"


async def fetch_weather(city: str) -> dict | None:
    if not settings.weather_enabled or city not in CITY_CENTRES:
        return None
    cached = _WEATHER_CACHE.get(city)
    if cached and time.time() - cached[0] < _CACHE_SECONDS:
        return cached[1]
    lat, lng, _ = CITY_CENTRES[city]
    weather = None
    try:
        async with httpx.AsyncClient(timeout=3) as client:
            r = await client.get(
                "https://api.open-meteo.com/v1/forecast",
                params={"latitude": lat, "longitude": lng, "current": "temperature_2m,precipitation,weather_code"},
            )
            r.raise_for_status()
            cur = r.json().get("current", {})
            weather = {
                "temperature_c": cur.get("temperature_2m"),
                "raining": (cur.get("precipitation") or 0) > 0.1 or 51 <= (cur.get("weather_code") or 0) <= 82,
            }
    except (httpx.HTTPError, ValueError):
        weather = None
    _WEATHER_CACHE[city] = (time.time(), weather)
    return weather


SLOT_PROMPTS = {
    "breakfast": [
        "Idli or dosa for breakfast",
        "A light breakfast under ₹200",
        "Rava upma or medu vada, something quick",
    ],
    "lunch": ["A veg thali for lunch", "Biryani for lunch under ₹400", "A light lunch in 30 minutes"],
    "snacks": ["Some chaat for the evening", "A quick snack under ₹150", "Vada pav or pav bhaji"],
    "dinner": ["Something spicy for dinner", "Dal makhani and jeera rice", "Kadai paneer for two"],
    "late night": ["What's open late right now?", "A dessert under ₹200", "Something light before bed"],
}
WEEKEND_PROMPT = "Weekend treat: biryani for the family"


def slot_prompts(now: datetime | None = None) -> tuple[str, list[str]]:
    """The meal slot and its prompts. Saturday and Sunday lunch and dinner lead with a weekend treat."""
    now = (now or datetime.now(IST)).astimezone(IST)
    slot = meal_slot(now)
    prompts = list(SLOT_PROMPTS[slot])
    if now.weekday() >= 5 and slot in ("lunch", "dinner"):
        prompts.insert(0, WEEKEND_PROMPT)
    return slot, prompts


async def suggestions(city: str, now: datetime | None = None) -> dict:
    slot, prompts = slot_prompts(now)
    weather = await fetch_weather(city)
    note = None
    if weather:
        temp = weather.get("temperature_c")
        if weather.get("raining"):
            prompts.insert(0, "Rainy day: hot pakoda-style street food")
            note = f"It's raining in {city}"
        elif temp is not None and temp >= 33:
            prompts.insert(0, "Something cool: rasmalai or fruit custard")
            note = f"It's {round(temp)}°C in {city}"
        elif temp is not None and temp <= 18:
            prompts.insert(0, "Something warm and spicy")
            note = f"It's {round(temp)}°C in {city}"
    return {"slot": slot, "weather": weather, "note": note, "prompts": prompts[:4]}
