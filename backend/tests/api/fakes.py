"""A fake requests.Session answering TomTom and Open-Meteo calls from canned data."""

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any

import requests

from routing.geo import haversine_m

LatLon = tuple[float, float]
# (lat, lon, hour index) -> (wind mph, rain in, showers in, snowfall in)
WeatherFn = Callable[[float, float, int], tuple[float, float, float, float]]

SPEED_M_S = 25.0  # about 56 mph


def calm(lat: float, lon: float, hour: int) -> tuple[float, float, float, float]:
    return (5.0, 0.0, 0.0, 0.0)


def straight_route(start: LatLon, end: LatLon, detour: float = 0.0, steps: int = 200) -> dict[str, Any]:
    """A TomTom-shaped route along a straight line, bowed sideways by `detour` degrees."""
    points = []
    for i in range(steps + 1):
        t = i / steps
        bow = detour * 4 * t * (1 - t)
        points.append((start[0] + (end[0] - start[0]) * t + bow, start[1] + (end[1] - start[1]) * t))
    return route_from_points(points)


def route_from_points(points: list[LatLon]) -> dict[str, Any]:
    length = sum(haversine_m(a, b) for a, b in zip(points, points[1:]))
    travel = length / SPEED_M_S
    instructions = [
        {"routeOffsetInMeters": round(length * f), "travelTimeInSeconds": round(travel * f)}
        for f in (0.0, 0.25, 0.5, 0.75, 1.0)
    ]
    return {
        "summary": {
            "lengthInMeters": round(length),
            "travelTimeInSeconds": round(travel),
            "departureTime": "2026-12-19T12:00:00+00:00",
            "arrivalTime": "2026-12-19T23:00:00+00:00",
        },
        "legs": [{"points": [{"latitude": lat, "longitude": lon} for lat, lon in points]}],
        "guidance": {"instructions": instructions},
    }


class FakeResponse:
    def __init__(self, status: int, body: Any):
        self.status_code = status
        self._body = body

    def json(self) -> Any:
        return self._body


@dataclass
class FakeSession:
    """Routes each GET to a handler by URL. Records every request."""

    # list of route lists: the n-th routing call gets routing_responses[n]
    routing_responses: list[list[dict[str, Any]]] = field(default_factory=list)
    routing_status: int = 200
    routing_error: str | None = None
    weather: WeatherFn = calm
    forecast_start: datetime = field(
        default_factory=lambda: datetime.now(UTC).replace(hour=0, minute=0, second=0, microsecond=0)
    )
    forecast_hours: int = 168
    search_results: dict[str, list[dict[str, Any]]] = field(default_factory=dict)
    raise_on: str | None = None  # service substring whose calls raise requests.Timeout
    timezone_name: str = "America/Chicago"  # answer to timezone=auto lookups
    weather_rate_limited: int = 0  # answer this many forecast calls with HTTP 429
    requests: list[tuple[str, dict[str, Any]]] = field(default_factory=list)

    def get(self, url: str, params: dict[str, Any], timeout: Any) -> FakeResponse:
        self.requests.append((url, params))
        if self.raise_on and self.raise_on in url:
            raise requests.Timeout(f"timed out {url}?key={params.get('key')}")
        if "calculateRoute" in url:
            return self._route(url, params)
        if "/search/" in url:
            return self._search(url)
        if "open-meteo" in url:
            return self._forecast(params)
        raise AssertionError(f"unexpected URL {url}")

    def calls(self, fragment: str) -> list[tuple[str, dict[str, Any]]]:
        return [r for r in self.requests if fragment in r[0]]

    def _route(self, url: str, params: dict[str, Any]) -> FakeResponse:
        if self.routing_error:
            return FakeResponse(self.routing_status, {"error": {"description": self.routing_error}})
        index = len(self.calls("calculateRoute")) - 1
        routes = self.routing_responses[index] if index < len(self.routing_responses) else []
        settings = [
            {"key": "travelMode", "value": params["travelMode"]},
            {"key": "vehicleWeight", "value": str(params["vehicleWeight"])},
            {"key": "locations", "value": url.split("/")[-2]},
        ]
        return FakeResponse(200, {"report": {"effectiveSettings": settings}, "routes": routes})

    def _search(self, url: str) -> FakeResponse:
        query = url.split("/search/")[-1].removesuffix(".json")
        return FakeResponse(200, {"results": self.search_results.get(query, [])})

    def _forecast(self, params: dict[str, Any]) -> FakeResponse:
        if self.weather_rate_limited > 0:
            self.weather_rate_limited -= 1
            return FakeResponse(429, {"error": True, "reason": "Minutely API request limit exceeded."})
        if params.get("timezone") == "auto":
            return FakeResponse(200, {"timezone": self.timezone_name, "timezone_abbreviation": "GMT-6"})
        lats = [float(v) for v in params["latitude"].split(",")]
        lons = [float(v) for v in params["longitude"].split(",")]
        times = [
            (self.forecast_start + timedelta(hours=h)).strftime("%Y-%m-%dT%H:%M")
            for h in range(self.forecast_hours)
        ]
        locations = []
        for lat, lon in zip(lats, lons):
            values = [self.weather(lat, lon, h) for h in range(self.forecast_hours)]
            locations.append(
                {
                    "latitude": lat,
                    "longitude": lon,
                    "hourly": {
                        "time": times,
                        "wind_speed_10m": [v[0] for v in values],
                        "rain": [v[1] for v in values],
                        "showers": [v[2] for v in values],
                        "snowfall": [v[3] for v in values],
                    },
                }
            )
        return FakeResponse(200, locations[0] if len(locations) == 1 else locations)
