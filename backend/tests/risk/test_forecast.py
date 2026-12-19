from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from routing.risk import nearest_forecast_hour

START = datetime(2026, 12, 19, 0, 0, tzinfo=UTC)
HOURS = [START + timedelta(hours=h) for h in range(72)]


@pytest.mark.parametrize(
    ("minutes_after_start", "expected"),
    [
        (0, 0),
        (29, 0),
        (30, 1),  # exactly halfway takes the later hour
        (31, 1),
        (90, 2),
        (71 * 60, 71),
        (71 * 60 + 29, 71),
        (-30, 0),
    ],
)
def test_nearest_hour(minutes_after_start, expected):
    eta = START + timedelta(minutes=minutes_after_start)
    assert nearest_forecast_hour(eta, HOURS) == expected


@pytest.mark.parametrize("minutes_after_start", [71 * 60 + 30, 80 * 60, -31])
def test_eta_outside_forecast_returns_none(minutes_after_start):
    eta = START + timedelta(minutes=minutes_after_start)
    assert nearest_forecast_hour(eta, HOURS) is None


def test_other_time_zones_compare_by_instant():
    chicago = datetime(2026, 12, 18, 20, 0, tzinfo=ZoneInfo("America/Chicago"))
    assert nearest_forecast_hour(chicago, HOURS) == 2  # 20:00 CST = 02:00 UTC


def test_empty_forecast():
    assert nearest_forecast_hour(START, []) is None


def test_naive_datetime_rejected():
    with pytest.raises(ValueError):
        nearest_forecast_hour(datetime(2026, 12, 19), HOURS)
