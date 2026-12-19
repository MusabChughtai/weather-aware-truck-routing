"""TomTom Search (fuzzy, typeahead) and Routing v1 (calculateRoute, truck mode).

Docs:
- https://developer.tomtom.com/search-api/documentation/search-service/fuzzy-search
- https://developer.tomtom.com/routing-api/documentation/tomtom-maps/calculate-route
"""

from dataclasses import dataclass
from datetime import datetime
from typing import Any
from urllib.parse import quote

from ..geo import LatLon
from .http import ExternalServiceError, HttpClient

SEARCH_URL = "https://api.tomtom.com/search/2/search/{query}.json"
ROUTE_URL = "https://api.tomtom.com/routing/1/calculateRoute/{locations}/json"
SEARCH_SERVICE = "tomtom_search"
ROUTING_SERVICE = "tomtom_routing"

# Settings we echo back from report=effectiveSettings to prove what TomTom applied.
REPORTED_SETTINGS = ("travelMode", "vehicleWeight", "vehicleCommercial", "routeType", "departAt", "traffic", "maxAlternatives")


@dataclass(frozen=True)
class Place:
    label: str
    lat: float
    lon: float


@dataclass(frozen=True)
class TomTomRoute:
    points: list[LatLon]
    length_m: float
    travel_time_s: float
    departure: datetime
    arrival: datetime
    # (route offset in meters, travel time in seconds) at each guidance instruction
    timeline: list[tuple[float, float]]
    effective_settings: dict[str, str]


class TomTomClient:
    def __init__(self, api_key: str, http: HttpClient):
        if not api_key:
            raise ExternalServiceError("tomtom", "TOMTOM_API_KEY is not configured", status=500)
        self.api_key = api_key
        self.http = http

    def search(self, query: str, limit: int = 5) -> list[Place]:
        status, body = self.http.get_json(
            SEARCH_SERVICE,
            SEARCH_URL.format(query=quote(query, safe="")),
            {"key": self.api_key, "typeahead": "true", "countrySet": "US", "limit": limit},
        )
        if status != 200:
            raise ExternalServiceError(SEARCH_SERVICE, _error_text(body, status))
        return [
            Place(
                label=result.get("address", {}).get("freeformAddress") or result.get("poi", {}).get("name", query),
                lat=result["position"]["lat"],
                lon=result["position"]["lon"],
            )
            for result in body.get("results", [])
            if "position" in result
        ]

    def calculate_routes(
        self,
        locations: list[LatLon],
        depart_at: datetime,
        vehicle_weight_kg: int,
        max_alternatives: int,
    ) -> list[TomTomRoute]:
        """Truck routes through `locations` (origin, optional via points, destination).

        Returns an empty list when TomTom finds no route.
        """
        path = ":".join(f"{lat:.6f},{lon:.6f}" for lat, lon in locations)
        status, body = self.http.get_json(
            ROUTING_SERVICE,
            ROUTE_URL.format(locations=path),
            {
                "key": self.api_key,
                "travelMode": "truck",
                "vehicleCommercial": "true",
                "vehicleWeight": vehicle_weight_kg,
                "maxAlternatives": max_alternatives,
                "departAt": depart_at.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "routeType": "fastest",
                "traffic": "true",
                "report": "effectiveSettings",
                "instructionsType": "coded",
            },
        )
        if status != 200:
            text = _error_text(body, status)
            if "NO_ROUTE_FOUND" in text:
                return []
            raise ExternalServiceError(ROUTING_SERVICE, text)

        settings = {
            item["key"]: item["value"]
            for item in body.get("report", {}).get("effectiveSettings", [])
            if item.get("key") in REPORTED_SETTINGS
        }
        return [_parse_route(route, settings) for route in body.get("routes", [])]


def _parse_route(route: dict[str, Any], settings: dict[str, str]) -> TomTomRoute:
    summary = route["summary"]
    points: list[LatLon] = []
    for leg in route["legs"]:
        for p in leg["points"]:
            point = (p["latitude"], p["longitude"])
            if not points or points[-1] != point:  # legs share their joining point
                points.append(point)
    timeline = [
        (float(i["routeOffsetInMeters"]), float(i["travelTimeInSeconds"]))
        for i in route.get("guidance", {}).get("instructions", [])
        if "routeOffsetInMeters" in i and "travelTimeInSeconds" in i
    ]
    return TomTomRoute(
        points=points,
        length_m=float(summary["lengthInMeters"]),
        travel_time_s=float(summary["travelTimeInSeconds"]),
        departure=datetime.fromisoformat(summary["departureTime"]),
        arrival=datetime.fromisoformat(summary["arrivalTime"]),
        timeline=timeline,
        effective_settings=settings,
    )


def _error_text(body: Any, status: int) -> str:
    if isinstance(body, dict):
        error = body.get("error")
        if isinstance(error, dict) and error.get("description"):
            return str(error["description"])
        if body.get("errorText"):
            return str(body["errorText"])
    return f"request failed with HTTP {status}"
