import json
from datetime import UTC, datetime
from pathlib import Path

import pytest
from django.core.cache import cache

from routing.clients.http import ExternalServiceError, HttpClient
from routing.clients.open_meteo import OpenMeteoClient
from routing.geo import cumulative_m, haversine_m, interpolate_at, offset_point, simplify, slice_path
from routing.heatmap import corridor_grid
from routing.risk import RiskLevel, assess_checkpoint

from .fakes import FakeResponse, FakeSession

NOW = datetime.now(UTC).replace(minute=0, second=0, microsecond=0)


def test_single_point_forecast_object_is_parsed_and_rain_includes_showers():
    session = FakeSession(weather=lambda lat, lon, h: (12.0, 0.05, 0.07, 0.2))
    series = OpenMeteoClient(HttpClient(session), cache, NOW).hourly([(41.234, -87.66)])
    assert list(series) == [(41.2, -87.7)]
    weather = series[(41.2, -87.7)].weather_at(0)
    assert weather.wind_mph == 12.0
    assert weather.rain_in_hr == pytest.approx(0.12)
    assert weather.snow_in_hr == 0.2
    _, params = session.calls("open-meteo")[0]
    assert params["wind_speed_unit"] == "mph"
    assert params["precipitation_unit"] == "inch"
    assert params["forecast_days"] == 7


def test_null_forecast_values_mean_no_weather():
    session = FakeSession(weather=lambda lat, lon, h: (None, 0, 0, 0))
    series = OpenMeteoClient(HttpClient(session), cache, NOW).hourly([(41.0, -87.0)])
    assert series[(41.0, -87.0)].weather_at(0) is None


def test_open_meteo_error_reason_is_reported():
    class ErrorSession(FakeSession):
        def get(self, url, params, timeout):
            return FakeResponse(400, {"error": True, "reason": "Latitude must be in range"})

    with pytest.raises(ExternalServiceError, match="Latitude must be in range"):
        OpenMeteoClient(HttpClient(ErrorSession()), cache, NOW).hourly([(41.0, -87.0)])


def test_slice_and_interpolate_follow_the_path():
    points = [(0.0, 0.0), (0.0, 1.0), (0.0, 2.0)]
    cumulative = cumulative_m(points)
    half = interpolate_at(points, cumulative, cumulative[-1] / 2)
    assert half == pytest.approx((0.0, 1.0))
    part = slice_path(points, cumulative, cumulative[1] / 2, cumulative[-1])
    assert part[0] == pytest.approx((0.0, 0.5)) and part[1:] == [(0.0, 1.0), (0.0, 2.0)]


def test_cumulative_is_scaled_to_reported_length():
    points = [(0.0, 0.0), (0.0, 1.0)]
    assert cumulative_m(points, 1000.0)[-1] == pytest.approx(1000.0)


def test_simplify_drops_collinear_points_and_keeps_corners():
    line = [(0.0, x / 10) for x in range(11)] + [(1.0, 1.0)]
    assert simplify(line, 0.001) == [(0.0, 0.0), (0.0, 1.0), (1.0, 1.0)]


def test_offset_point_is_perpendicular_on_the_requested_side():
    origin, east = (40.0, -100.0), (40.0, -99.0)  # travelling east
    left = offset_point(origin, east, 10_000, side=1)
    right = offset_point(origin, east, 10_000, side=-1)
    assert left[0] > origin[0] and right[0] < origin[0]  # left of eastbound is north
    assert haversine_m(origin, left) == pytest.approx(10_000, rel=0.01)


def test_corridor_grid_stays_near_the_route_on_tenth_degree_points():
    route = [(41.0, -100.0 + i * 0.1) for i in range(101)]  # 10 degrees east-west
    grid = corridor_grid([route])
    assert grid
    assert all(round(lat, 1) == lat and round(lon, 1) == lon for lat, lon in grid)
    assert all(abs(lat - 41.0) <= 1.0 for lat, _ in grid)  # step 0.4, corridor 1.5 steps


def test_snowfall_is_inches_of_snow_per_hour_from_a_real_response():
    """Fixture: a real Open-Meteo response for 46.8,-121.7 (Mount Rainier), trimmed to 6 hours.

    The same hour requested without precipitation_unit returns 4.76 cm of snowfall and
    6.8 mm of precipitation. 4.76 cm / 2.54 = 1.874 in, so with precipitation_unit=inch
    `snowfall` is snow depth in inches, not water equivalent (which would be 0.268 in).
    """
    fixture = json.loads((Path(__file__).parent / "fixtures" / "open_meteo_snow.json").read_text())
    assert fixture["hourly_units"]["snowfall"] == "inch"

    class FixtureSession(FakeSession):
        def get(self, url, params, timeout):
            return FakeResponse(200, fixture)

    point = (46.8, -121.7)
    series = OpenMeteoClient(HttpClient(FixtureSession()), cache, NOW).hourly([point])[point]
    assert series.start == datetime(2026, 12, 19, 1, tzinfo=UTC)
    weather = series.weather_at(2)  # 2026-12-19T03:00Z
    assert weather.snow_in_hr == 1.874
    assert assess_checkpoint(weather, 10_000).level == RiskLevel.HIGH  # 1.0 to < 2.0 in/hr
