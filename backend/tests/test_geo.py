from datetime import datetime

from app.config import settings
from app.geo import IST, eta_minutes, within_hours


def test_longer_distance_takes_more_time():
    short_eta = eta_minutes(10, 2)
    long_eta = eta_minutes(10, 10)

    assert long_eta > short_eta


def test_eta_includes_prep_and_pickup_time():
    prep_time = 15

    eta = eta_minutes(prep_time, 0)

    assert eta == prep_time + settings.pickup_buffer_min


def test_restaurant_open_after_midnight():
    now = datetime(2026, 12, 24, 1, 0, tzinfo=IST)

    assert within_hours("18:00-02:00", now) is True


def test_restaurant_closed_during_daytime():
    now = datetime(2026, 12, 24, 10, 0, tzinfo=IST)

    assert within_hours("18:00-02:00", now) is False


def test_restaurant_closed_at_exact_closing_time():
    now = datetime(2026, 12, 24, 2, 0, tzinfo=IST)

    assert within_hours("18:00-02:00", now) is False