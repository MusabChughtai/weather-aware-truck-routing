from datetime import UTC, datetime, timedelta

import pytest
from django.core.cache import cache

from routing.clients.http import HttpClient
from routing.clients.open_meteo import OpenMeteoClient
from routing.clients.tomtom import Place, TomTomClient
from routing.geo import METERS_PER_MILE
from routing.planner import PlanError, PlanRequest, gross_vehicle_weight_kg, plan_trip

from .fakes import FakeSession, straight_route

CHICAGO = Place("Chicago, IL", 41.88, -87.63)
DES_MOINES = Place("Des Moines, IA", 41.59, -93.62)
NOW = datetime.now(UTC).replace(minute=0, second=0, microsecond=0)


def three_routes():
    a, b = (CHICAGO.lat, CHICAGO.lon), (DES_MOINES.lat, DES_MOINES.lon)
    return [straight_route(a, b), straight_route(a, b, detour=0.4), straight_route(a, b, detour=-0.6)]


def run(session: FakeSession, load_lb: float = 20_000, interval: int = 25, departure=None):
    http = HttpClient(session)
    request = PlanRequest(
        origin=CHICAGO,
        destination=DES_MOINES,
        departure=departure or NOW + timedelta(hours=1),
        timezone="America/Chicago",
        load_lb=load_lb,
        interval_miles=interval,
    )
    result = plan_trip(request, TomTomClient("test-key", http), OpenMeteoClient(http, cache, NOW), NOW)
    return result, http


def test_plan_returns_three_routes_with_checkpoints_and_ranking():
    session = FakeSession(routing_responses=[three_routes()])
    result, _ = run(session)

    assert [r["id"] for r in result["routes"]] == ["route-1", "route-2", "route-3"]
    assert not any(r["generated"] for r in result["routes"])
    assert result["ranking"]["recommended_id"] == "route-1"  # all calm: the fastest wins
    assert "faster" in result["ranking"]["reason"]

    route = result["routes"][0]
    miles = [c["mile"] for c in route["checkpoints"]]
    assert miles[0] == 0 and miles[1] == 25 and miles[-1] == route["distance_miles"]
    assert all(c["level"] == "LOW" for c in route["checkpoints"])
    # segments cover the route and index into the geometry
    assert sum(s["end_mile"] - s["start_mile"] for s in route["segments"]) == pytest.approx(
        route["distance_miles"], abs=0.1
    )
    assert route["segments"][0]["start_index"] == 0
    assert route["segments"][-1]["end_index"] == len(route["geometry"]) - 1


def test_truck_mode_and_gross_weight_are_sent_and_reported():
    session = FakeSession(routing_responses=[three_routes()])
    result, _ = run(session, load_lb=20_000)
    _, params = session.calls("calculateRoute")[0]
    assert params["travelMode"] == "truck"
    assert params["vehicleWeight"] == 24_948  # (20,000 + 35,000) lb in kg
    assert params["maxAlternatives"] == 2
    assert params["report"] == "effectiveSettings"
    settings = result["routes"][0]["effective_settings"]
    assert settings["travelMode"] == "truck"
    assert settings["vehicleWeight"] == "24948"


@pytest.mark.parametrize(
    ("load_lb", "expected_kg"),
    [(1, 15_876), (45_000, 36_287), (45_001, 36_287), (80_000, 36_287)],  # capped at 80,000 lb
)
def test_gross_vehicle_weight(load_lb, expected_kg):
    assert gross_vehicle_weight_kg(load_lb) == expected_kg


def test_risk_rules_use_load_not_gross_weight():
    # 38 mph with a 30,000 lb load: gross is 65,000 lb, but the > 40,000 lb rule must not fire.
    session = FakeSession(routing_responses=[three_routes()], weather=lambda lat, lon, h: (38.0, 0, 0, 0))
    result, _ = run(session, load_lb=30_000)
    assert {c["level"] for c in result["routes"][0]["checkpoints"]} == {"HIGH"}


def test_checkpoint_eta_uses_cumulative_route_time():
    session = FakeSession(routing_responses=[three_routes()])
    departure = NOW + timedelta(hours=2)
    result, _ = run(session, departure=departure)
    checkpoint = result["routes"][0]["checkpoints"][2]  # mile 50
    expected = departure + timedelta(seconds=50 * METERS_PER_MILE / 25.0)  # fake speed 25 m/s
    eta = datetime.fromisoformat(checkpoint["eta"])
    assert abs((eta - expected).total_seconds()) < 60


def test_route_through_bad_weather_is_not_recommended():
    # High wind north of 42.0 degrees, where route 2 bows.
    def weather(lat, lon, hour):
        return (40.0, 0, 0, 0) if lat > 42.0 else (5.0, 0, 0, 0)

    session = FakeSession(routing_responses=[three_routes()], weather=weather)
    result, _ = run(session, load_lb=45_000)  # 35-44 mph with > 40,000 lb is Severe
    route_2 = result["routes"][1]
    assert route_2["summary"]["miles_by_level"]["SEVERE"] > 0
    assert any(c["cause"] and c["cause"]["rule"].startswith("load rule") for c in route_2["checkpoints"])
    assert result["ranking"]["order"][-1] == "route-2"


def test_no_travel_route_is_ranked_last():
    def weather(lat, lon, hour):
        return (60.0, 0, 0, 0) if lat < 41.5 else (5.0, 0, 0, 0)

    session = FakeSession(routing_responses=[three_routes()], weather=weather)
    result, _ = run(session)
    assert result["routes"][2]["summary"]["no_travel"]
    assert result["ranking"]["order"][-1] == "route-3"


def test_checkpoints_past_the_forecast_are_marked_no_forecast():
    session = FakeSession(routing_responses=[three_routes()], forecast_start=NOW, forecast_hours=4)
    departure = NOW + timedelta(hours=3)
    result, _ = run(session, departure=departure)
    checkpoints = result["routes"][0]["checkpoints"]
    assert checkpoints[0]["no_forecast"] is False
    late = [c for c in checkpoints if datetime.fromisoformat(c["eta"]) > NOW + timedelta(hours=4)]
    assert late and all(c["no_forecast"] and c["level"] is None for c in late)
    assert result["routes"][0]["summary"]["no_forecast_miles"] > 0


def test_missing_routes_are_generated_with_via_points():
    a, b = (CHICAGO.lat, CHICAGO.lon), (DES_MOINES.lat, DES_MOINES.lon)
    session = FakeSession(
        routing_responses=[
            [straight_route(a, b)],
            [straight_route(a, b, detour=0.5)],
            [straight_route(a, b, detour=-0.5)],
        ]
    )
    result, _ = run(session)
    assert [r["generated"] for r in result["routes"]] == [False, True, True]
    via_calls = session.calls("calculateRoute")[1:]
    assert len(via_calls) == 2
    for url, params in via_calls:
        assert url.split("/")[-2].count(":") == 2  # origin:via:destination
        assert params["maxAlternatives"] == 0


def test_generated_route_identical_to_existing_is_skipped():
    a, b = (CHICAGO.lat, CHICAGO.lon), (DES_MOINES.lat, DES_MOINES.lon)
    same = straight_route(a, b)
    session = FakeSession(
        routing_responses=[[same], [same], [straight_route(a, b, detour=0.5)], [straight_route(a, b, detour=-0.7)]]
    )
    result, _ = run(session)
    assert len(result["routes"]) == 3
    assert len(session.calls("calculateRoute")) == 4


def test_no_route_found_raises_plan_error():
    session = FakeSession(routing_responses=[[]])
    with pytest.raises(PlanError, match="No truck route"):
        run(session)


def test_weather_points_are_deduplicated_batched_and_cached():
    session = FakeSession(routing_responses=[three_routes(), three_routes()])
    result, http = run(session, interval=10)
    weather_calls = session.calls("open-meteo")
    requested = [
        (lat, lon)
        for _, params in weather_calls
        for lat, lon in zip(params["latitude"].split(","), params["longitude"].split(","))
    ]
    assert len(requested) == len(set(requested))  # no point asked twice
    assert all(len(p["latitude"].split(",")) <= 100 for _, p in weather_calls)
    assert http.calls["open_meteo"] == len(weather_calls) >= 1

    _, http_again = run(session, interval=10)
    assert http_again.calls["open_meteo"] == 0  # every point served from cache


def test_heatmap_has_frames_for_hours_0_to_48():
    session = FakeSession(routing_responses=[three_routes()])
    result, _ = run(session)
    frames = result["heatmap_frames"]
    assert [f["hour"] for f in frames] == list(range(49))
    assert all(len(f["scores"]) == len(result["heatmap_grid"]) for f in frames)
    assert len(result["heatmap_grid"]) > 0


def test_times_are_in_the_origin_time_zone():
    session = FakeSession(routing_responses=[three_routes()])
    departure = datetime(2026, 12, 19, 14, 0, tzinfo=UTC)
    result, _ = run(session, departure=departure)
    assert result["request"]["departure"] == "2026-12-19T08:00:00-06:00"
    assert result["request"]["timezone"] == "America/Chicago"
    assert result["request"]["timezone_abbreviation"] == "CST"
    assert result["routes"][0]["checkpoints"][0]["eta"].endswith("-06:00")
    assert result["heatmap_frames"][0]["time"] == "2026-12-19T08:00:00-06:00"


def test_heatmap_grid_stays_within_point_budget():
    session = FakeSession(routing_responses=[three_routes()])
    result, _ = run(session)
    assert 0 < len(result["heatmap_grid"]) <= 120
