import math
from datetime import datetime, time, timedelta, timezone

from .config import settings

IST = timezone(timedelta(hours=5, minutes=30))

# Default delivery points when a profile has no explicit coordinates.
CITY_CENTRES: dict[str, tuple[float, float, str]] = {
    "Bengaluru": (12.9716, 77.5946, "MG Road, Bengaluru"),
    "Mumbai": (19.0760, 72.8777, "Kurla West, Mumbai"),
    "Delhi": (28.6139, 77.2090, "Connaught Place, New Delhi"),
    "Hyderabad": (17.3850, 78.4867, "Abids, Hyderabad"),
    "Chennai": (13.0827, 80.2707, "Park Town, Chennai"),
    "Pune": (18.5204, 73.8567, "Shivajinagar, Pune"),
}

CITY_ALIASES = {
    "bangalore": "Bengaluru",
    "bengaluru": "Bengaluru",
    "blr": "Bengaluru",
    "mumbai": "Mumbai",
    "bombay": "Mumbai",
    "delhi": "Delhi",
    "new delhi": "Delhi",
    "hyderabad": "Hyderabad",
    "hyd": "Hyderabad",
    "chennai": "Chennai",
    "madras": "Chennai",
    "pune": "Pune",
}


def normalize_city(raw: str | None) -> str | None:
    if not raw:
        return None
    return CITY_ALIASES.get(raw.strip().lower())


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = p2 - p1
    dl = math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def travel_minutes(distance_km: float) -> int:
    road_km = distance_km * settings.road_factor
    return math.ceil(road_km / settings.rider_speed_kmph * 60) + settings.pickup_buffer_min


def eta_minutes(prep_minutes: int, distance_km: float) -> int:
    """Delivery ETA = prep time + distance-based travel time."""
    return prep_minutes + travel_minutes(distance_km)


def _parse_hhmm(raw: str) -> time:
    h, m = raw.split(":")
    return time(int(h) % 24, int(m))


def within_hours(open_hours: str, now: datetime | None = None) -> bool:
    """open_hours like '10:00-23:00' or '18:00-02:00' (crosses midnight), in IST."""
    now_ist = (now or datetime.now(IST)).astimezone(IST).time()
    start_raw, end_raw = open_hours.split("-")
    start, end = _parse_hhmm(start_raw), _parse_hhmm(end_raw)
    if start <= end:
        return start <= now_ist < end
    return now_ist >= start or now_ist < end
