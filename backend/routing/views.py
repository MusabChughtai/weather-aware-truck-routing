import hashlib
import logging
import math
import time
from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

from django.conf import settings
from django.core.cache import cache
from rest_framework.decorators import api_view
from rest_framework.request import Request
from rest_framework.response import Response

from .clients.http import ExternalServiceError, HttpClient
from .clients.open_meteo import OpenMeteoClient
from .clients.tomtom import Place, TomTomClient
from .planner import PlanError, PlanRequest, plan_trip
from .serializers import (
    GeocodeQuerySerializer,
    PlanRequestSerializer,
    PointQuerySerializer,
    departure_window_error,
)

logger = logging.getLogger(__name__)

GEOCODE_CACHE_SECONDS = 24 * 3600
PLAN_CACHE_SECONDS = 10 * 60
DEPARTURE_ROUNDING_MIN = 15
SERVICE_NAMES = {
    "tomtom": "TomTom",
    "tomtom_search": "TomTom Search",
    "tomtom_routing": "TomTom Routing",
    "open_meteo": "Open-Meteo",
}


@api_view(["GET"])
def health(request: Request) -> Response:
    return Response({"status": "ok"})


@api_view(["GET"])
def geocode(request: Request) -> Response:
    query = GeocodeQuerySerializer(data=request.query_params)
    if not query.is_valid():
        return _invalid(query.errors)
    http = HttpClient()
    try:
        places = _search(query.validated_data["q"], TomTomClient(settings.TOMTOM_API_KEY, http))
    except ExternalServiceError as exc:
        return _service_error(exc)
    return Response({"results": [_place(p) for p in places]})


@api_view(["GET"])
def timezone(request: Request) -> Response:
    """IANA time zone at a point, so the form can show and enter times in the origin's local time."""
    query = PointQuerySerializer(data=request.query_params)
    if not query.is_valid():
        return _invalid(query.errors)
    http = HttpClient()
    try:
        name = OpenMeteoClient(http, cache).timezone(query.validated_data["lat"], query.validated_data["lon"])
    except ExternalServiceError as exc:
        return _service_error(exc)
    return Response({"timezone": name})


@api_view(["POST"])
def plan(request: Request) -> Response:
    data = PlanRequestSerializer(data=request.data)
    if not data.is_valid():
        return _invalid(data.errors)
    values = data.validated_data

    started = time.perf_counter()
    http = HttpClient()
    try:
        tomtom = TomTomClient(settings.TOMTOM_API_KEY, http)
        now = datetime.now(UTC)
        weather = OpenMeteoClient(http, cache, now)
        origin = _resolve(values["origin"], "origin", tomtom)
        zone = weather.timezone(origin.lat, origin.lon)
        departure = values["departure"]
        if departure.tzinfo is None:  # local time at the origin
            departure = departure.replace(tzinfo=ZoneInfo(zone))
        problem = departure_window_error(departure, now)
        if problem:
            return _invalid({"departure": [problem]})
        departure = round_departure(departure)

        key = _plan_cache_key(values, departure)
        cached = cache.get(key)
        if cached is not None:
            return Response(cached)

        plan_request = PlanRequest(
            origin=origin,
            destination=_resolve(values["destination"], "destination", tomtom),
            departure=departure,
            timezone=zone,
            load_lb=values["load_lb"],
            interval_miles=values["interval_miles"],
        )
        result = plan_trip(plan_request, tomtom, weather, now)
    except ExternalServiceError as exc:
        return _service_error(exc)
    except PlanError as exc:
        return Response({"error": exc.message}, status=exc.status)
    finally:
        logger.info(
            "plan: %d external calls %s in %.3f s",
            sum(http.calls.values()),
            dict(http.calls),
            time.perf_counter() - started,
        )
    cache.set(key, result, PLAN_CACHE_SECONDS)
    return Response(result)


def round_departure(departure: datetime) -> datetime:
    """Nearest quarter hour. The plan is computed for this time, so cached plans are exact."""
    minutes = departure.minute + departure.second / 60 + departure.microsecond / 60_000_000
    quarter = math.floor(minutes / DEPARTURE_ROUNDING_MIN + 0.5) * DEPARTURE_ROUNDING_MIN
    return departure.replace(minute=0, second=0, microsecond=0) + timedelta(minutes=quarter)


def _plan_cache_key(values: dict, departure: datetime) -> str:
    def place_key(place: Place | str) -> str:
        if isinstance(place, Place):
            return f"{place.lat!r},{place.lon!r},{place.label}"
        return "q:" + " ".join(place.lower().split())

    parts = [
        place_key(values["origin"]),
        place_key(values["destination"]),
        departure.astimezone(UTC).isoformat(),  # the instant; responses always use the origin's zone
        repr(float(values["load_lb"])),
        str(values["interval_miles"]),
    ]
    return "plan:" + hashlib.sha256("|".join(parts).encode()).hexdigest()


def _search(query: str, tomtom: TomTomClient) -> list[Place]:
    normalized = " ".join(query.lower().split())
    key = "geo:" + hashlib.sha256(normalized.encode()).hexdigest()
    places = cache.get(key)
    if places is None:
        places = tomtom.search(normalized)
        cache.set(key, places, GEOCODE_CACHE_SECONDS)
    return places


def _resolve(place: Place | str, field: str, tomtom: TomTomClient) -> Place:
    """Free-text places take the best geocoding match."""
    if isinstance(place, Place):
        return place
    matches = _search(place, tomtom)
    if not matches:
        raise PlanError(f'No US location matches the {field} "{place}".')
    return matches[0]


def _place(place: Place) -> dict:
    return {"label": place.label, "lat": place.lat, "lon": place.lon}


def _invalid(errors) -> Response:
    return Response({"error": "Some fields are invalid.", "fields": errors}, status=400)


def _service_error(exc: ExternalServiceError) -> Response:
    if exc.code:  # a known condition with a message written for the user
        return Response({"error": exc.message, "code": exc.code}, status=exc.status)
    name = SERVICE_NAMES.get(exc.service, exc.service)
    return Response({"error": f"{name}: {exc.message}"}, status=exc.status)
