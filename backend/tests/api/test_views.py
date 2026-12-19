from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from django.test import Client

from routing import views
from routing.clients.http import HttpClient

from .fakes import FakeSession, straight_route

CHICAGO = {"label": "Chicago, IL", "lat": 41.88, "lon": -87.63}
DES_MOINES = {"label": "Des Moines, IA", "lat": 41.59, "lon": -93.62}


@pytest.fixture
def session(monkeypatch):
    fake = FakeSession()
    monkeypatch.setattr(views, "HttpClient", lambda: HttpClient(fake))
    return fake


@pytest.fixture
def client():
    return Client(HTTP_HOST="localhost")


def body(**overrides):
    data = {
        "origin": CHICAGO,
        "destination": DES_MOINES,
        "departure": (datetime.now(UTC) + timedelta(hours=2)).isoformat(),
        "load_lb": 30_000,
        "interval_miles": 25,
    }
    data.update(overrides)
    return data


def post(client, data):
    return client.post("/api/plan", data, content_type="application/json")


def test_health(client):
    assert client.get("/api/health").json() == {"status": "ok"}


def test_plan_success(client, session):
    a, b = (CHICAGO["lat"], CHICAGO["lon"]), (DES_MOINES["lat"], DES_MOINES["lon"])
    session.routing_responses = [[straight_route(a, b), straight_route(a, b, 0.3), straight_route(a, b, -0.3)]]
    response = post(client, body())
    assert response.status_code == 200
    data = response.json()
    assert len(data["routes"]) == 3
    assert data["ranking"]["recommended_id"] in {r["id"] for r in data["routes"]}


def test_interval_defaults_to_25(client, session):
    a, b = (CHICAGO["lat"], CHICAGO["lon"]), (DES_MOINES["lat"], DES_MOINES["lon"])
    session.routing_responses = [[straight_route(a, b)] * 1, [straight_route(a, b, 0.3)], [straight_route(a, b, -0.3)]]
    data = body()
    del data["interval_miles"]
    assert post(client, data).json()["request"]["interval_miles"] == 25


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("load_lb", 0),
        ("load_lb", 80_001),
        ("interval_miles", 30),
        ("departure", "tomorrow"),
        ("origin", ""),
        ("origin", {"lat": 95, "lon": 0}),
    ],
)
def test_invalid_input_is_rejected(client, session, field, value):
    response = post(client, body(**{field: value}))
    assert response.status_code == 400
    assert field in response.json()["fields"]
    assert session.requests == []  # nothing sent outside


@pytest.mark.parametrize("load_lb", [1, 80_000])
def test_load_limits_are_inclusive(client, session, load_lb):
    a, b = (CHICAGO["lat"], CHICAGO["lon"]), (DES_MOINES["lat"], DES_MOINES["lon"])
    session.routing_responses = [[straight_route(a, b), straight_route(a, b, 0.3), straight_route(a, b, -0.3)]]
    assert post(client, body(load_lb=load_lb)).status_code == 200


@pytest.mark.parametrize("hours", [-1, 49])
def test_departure_must_be_within_next_48_hours(client, session, hours):
    departure = (datetime.now(UTC) + timedelta(hours=hours)).isoformat()
    response = post(client, body(departure=departure))
    assert response.status_code == 400
    assert "departure" in response.json()["fields"]


def test_free_text_places_are_geocoded(client, session):
    session.search_results = {
        "chicago%2C%20il": [{"address": {"freeformAddress": "Chicago, IL"}, "position": {"lat": 41.88, "lon": -87.63}}],
        "des%20moines%2C%20ia": [{"address": {"freeformAddress": "Des Moines, IA"}, "position": {"lat": 41.59, "lon": -93.62}}],
    }
    a, b = (41.88, -87.63), (41.59, -93.62)
    session.routing_responses = [[straight_route(a, b), straight_route(a, b, 0.3), straight_route(a, b, -0.3)]]
    response = post(client, body(origin="Chicago, IL", destination="Des Moines, IA"))
    assert response.status_code == 200
    assert response.json()["request"]["origin"]["label"] == "Chicago, IL"


def test_unknown_place_gives_clear_error(client, session):
    response = post(client, body(origin="Nowhereville"))
    assert response.status_code == 422
    assert "Nowhereville" in response.json()["error"]


def test_routing_timeout_gives_504_without_leaking_key(client, session):
    session.raise_on = "calculateRoute"
    response = post(client, body())
    assert response.status_code == 504
    error = response.json()["error"]
    assert error.startswith("TomTom Routing:")
    assert "test-key-123" not in error


def test_routing_error_is_reported(client, session):
    session.routing_status, session.routing_error = 400, "Invalid request: bad thing"
    response = post(client, body())
    assert response.status_code == 502
    assert response.json()["error"] == "TomTom Routing: Invalid request: bad thing"


def test_no_route_found_is_422(client, session):
    session.routing_status, session.routing_error = 400, "Engine error: NO_ROUTE_FOUND"
    response = post(client, body())
    assert response.status_code == 422


def test_weather_timeout_gives_504(client, session):
    a, b = (CHICAGO["lat"], CHICAGO["lon"]), (DES_MOINES["lat"], DES_MOINES["lon"])
    session.routing_responses = [[straight_route(a, b), straight_route(a, b, 0.3), straight_route(a, b, -0.3)]]
    session.raise_on = "open-meteo"
    response = post(client, body())
    assert response.status_code == 504
    assert response.json()["error"].startswith("Open-Meteo:")


def test_geocode_returns_results_and_caches(client, session):
    session.search_results = {
        "denv": [{"address": {"freeformAddress": "Denver, CO"}, "position": {"lat": 39.74, "lon": -104.99}}]
    }
    first = client.get("/api/geocode", {"q": "Denv"})
    second = client.get("/api/geocode", {"q": "  denv "})
    assert first.json() == {"results": [{"label": "Denver, CO", "lat": 39.74, "lon": -104.99}]}
    assert second.json() == first.json()
    assert len(session.calls("/search/")) == 1
    _, params = session.calls("/search/")[0]
    assert params["typeahead"] == "true" and params["countrySet"] == "US"


def test_geocode_requires_query(client, session):
    assert client.get("/api/geocode", {"q": "a"}).status_code == 400


def three_route_session(session):
    a, b = (CHICAGO["lat"], CHICAGO["lon"]), (DES_MOINES["lat"], DES_MOINES["lon"])
    session.routing_responses = [[straight_route(a, b), straight_route(a, b, 0.3), straight_route(a, b, -0.3)]] * 3


def test_identical_plan_is_served_from_cache(client, session):
    three_route_session(session)
    departure = (datetime.now(UTC) + timedelta(hours=2)).replace(minute=0, second=0, microsecond=0)
    first = post(client, body(departure=(departure + timedelta(minutes=3)).isoformat()))
    calls_after_first = len(session.requests)
    second = post(client, body(departure=(departure - timedelta(minutes=5)).isoformat()))  # same quarter hour
    assert second.status_code == 200
    assert second.json() == first.json()
    assert len(session.requests) == calls_after_first  # no outside calls
    assert datetime.fromisoformat(first.json()["request"]["departure"]) == departure


@pytest.mark.parametrize(
    "change",
    [
        {"load_lb": 30_001},
        {"interval_miles": 10},
        {"destination": {"label": "Elsewhere", "lat": 41.6, "lon": -93.6}},
    ],
)
def test_different_inputs_are_not_served_from_cache(client, session, change):
    three_route_session(session)
    departure = (datetime.now(UTC) + timedelta(hours=2)).isoformat()
    post(client, body(departure=departure))
    routing_calls = len(session.calls("calculateRoute"))
    post(client, body(departure=departure, **change))
    assert len(session.calls("calculateRoute")) == routing_calls + 1


@pytest.mark.parametrize(
    ("given", "expected"),
    [("08:07:29", "08:00"), ("08:07:30", "08:15"), ("08:52:31", "09:00"), ("23:53:00", "00:00")],
)
def test_departure_rounds_to_nearest_quarter_hour(given, expected):
    rounded = views.round_departure(datetime.fromisoformat(f"2026-12-19T{given}-06:00"))
    assert rounded.strftime("%H:%M") == expected
    assert rounded.utcoffset() == timedelta(hours=-6)


def test_departure_without_offset_is_local_time_at_the_origin(client, session):
    three_route_session(session)
    session.timezone_name = "America/Denver"
    local = (datetime.now(ZoneInfo("America/Denver")) + timedelta(hours=3)).replace(minute=0, second=0, microsecond=0)
    response = post(client, body(departure=local.strftime("%Y-%m-%dT%H:%M")))
    assert response.status_code == 200
    request = response.json()["request"]
    assert request["departure"] == local.isoformat()  # same wall clock, Denver offset
    assert request["timezone"] == "America/Denver"
    assert request["timezone_abbreviation"] in {"MST", "MDT"}


def test_departure_with_offset_is_shown_in_origin_time_zone(client, session):
    three_route_session(session)
    departure = (datetime.now(UTC) + timedelta(hours=3)).replace(minute=0, second=0, microsecond=0)
    response = post(client, body(departure=departure.isoformat()))
    shown = datetime.fromisoformat(response.json()["request"]["departure"])
    assert shown == departure
    assert shown.utcoffset() == ZoneInfo("America/Chicago").utcoffset(departure.replace(tzinfo=None))


def test_weather_rate_limit_is_retried_once(client, session, monkeypatch):
    monkeypatch.setattr("routing.clients.open_meteo.time.sleep", lambda s: None)
    three_route_session(session)
    session.weather_rate_limited = 1
    assert post(client, body()).status_code == 200


def test_weather_rate_limit_twice_gives_friendly_error(client, session, monkeypatch):
    monkeypatch.setattr("routing.clients.open_meteo.time.sleep", lambda s: None)
    three_route_session(session)
    session.weather_rate_limited = 2
    response = post(client, body())
    assert response.status_code == 503
    assert response.json() == {
        "error": "Weather service is busy, try again in a minute.",
        "code": "weather_busy",
    }


def test_timezone_endpoint(client, session):
    session.timezone_name = "America/Denver"
    response = client.get("/api/timezone", {"lat": 39.74, "lon": -104.98})
    assert response.json() == {"timezone": "America/Denver"}
    client.get("/api/timezone", {"lat": 39.741, "lon": -104.981})
    assert len(session.calls("open-meteo")) == 1  # cached
    assert client.get("/api/timezone", {"lat": 95, "lon": 0}).status_code == 400
