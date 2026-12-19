"""Plan a trip: routes, checkpoints with ETAs, weather risk, ranking and heatmap.

The planner glues the API clients to the pure risk engine. Clients are passed
in, so tests can replace them with fakes.
"""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from .clients.open_meteo import HourlySeries, OpenMeteoClient, weather_key
from .clients.tomtom import Place, TomTomClient, TomTomRoute
from .geo import (
    METERS_PER_MILE,
    LatLon,
    cumulative_m,
    haversine_m,
    interpolate_at,
    interpolate_series,
    offset_point,
    simplify,
    slice_path,
)
from .heatmap import corridor_grid
from .risk import (
    CheckpointRisk,
    RouteCandidate,
    RouteRisk,
    Weather,
    assess_checkpoint,
    checkpoint_miles,
    nearest_forecast_hour,
    rank_routes,
    risk_score,
    summarize_route,
)

KG_PER_LB = 0.45359237
# TomTom's vehicleWeight is the gross vehicle weight. We add a typical empty
# tractor-trailer to the load and cap at the US federal gross limit. The risk
# rules use the load alone.
EMPTY_TRUCK_LB = 35_000
MAX_GROSS_LB = 80_000
ROUTE_COUNT = 3
# Via-point offsets for generated alternatives, as a fraction of the straight-line
# origin-destination distance; positive is left of travel. Tried in order.
VIA_OFFSETS = (0.15, -0.15, 0.30, -0.30)
DUPLICATE_TOLERANCE = 0.01  # length and time within 1% ...
DUPLICATE_DISTANCE_M = 2000  # ... and within 2 km at sample points: the same route
SIMPLIFY_TOLERANCE_DEG = 0.0005  # about 50 m; keeps map geometry small
MIN_ROUTE_MILES = 0.1
HEATMAP_HOURS = 48


class PlanError(Exception):
    def __init__(self, message: str, status: int = 422):
        super().__init__(message)
        self.message = message
        self.status = status


@dataclass(frozen=True)
class PlanRequest:
    origin: Place
    destination: Place
    departure: datetime  # timezone-aware
    timezone: str  # IANA zone of the origin; every time in the response uses it
    load_lb: float
    interval_miles: int


@dataclass(frozen=True)
class Checkpoint:
    mile: float
    position: LatLon
    eta: datetime


@dataclass(frozen=True)
class PreparedRoute:
    route_id: str
    name: str
    generated: bool
    source: TomTomRoute
    cumulative: list[float]
    checkpoints: list[Checkpoint]


def plan_trip(
    request: PlanRequest, tomtom: TomTomClient, weather: OpenMeteoClient, now: datetime
) -> dict[str, Any]:
    routes = _fetch_routes(request, tomtom, now)
    prepared = [_prepare(i, route, generated, request) for i, (route, generated) in enumerate(routes)]

    grid = corridor_grid([p.source.points for p in prepared])
    checkpoint_points = [c.position for p in prepared for c in p.checkpoints]
    series = weather.hourly(checkpoint_points + grid)

    route_outputs, candidates = [], []
    for route in prepared:
        assessed = []
        for checkpoint in route.checkpoints:
            weather_now, forecast_time = _weather_at(checkpoint.position, checkpoint.eta, series)
            checkpoint_risk = assess_checkpoint(weather_now, request.load_lb) if weather_now else None
            assessed.append((checkpoint, weather_now, forecast_time, checkpoint_risk))
        risk = summarize_route([(c.mile, r.level if r else None) for c, _, _, r in assessed])
        candidates.append(RouteCandidate(route.route_id, route.name, risk, route.source.travel_time_s))
        route_outputs.append(_route_output(route, risk, assessed, request))

    ranking = rank_routes(candidates)
    return {
        "request": {
            "origin": _place_output(request.origin),
            "destination": _place_output(request.destination),
            "departure": _iso(request.departure, request),
            "timezone": request.timezone,
            "timezone_abbreviation": ZoneInfo(request.timezone).tzname(request.departure),
            "load_lb": request.load_lb,
            "interval_miles": request.interval_miles,
        },
        "routes": route_outputs,
        "ranking": {
            "order": list(ranking.order),
            "recommended_id": ranking.recommended_id,
            "reason": ranking.reason,
        },
        "heatmap_grid": [[lon, lat] for lat, lon in grid],
        "heatmap_frames": _heatmap_frames(grid, series, request),
    }


# --- routes -----------------------------------------------------------------


def _fetch_routes(
    request: PlanRequest, tomtom: TomTomClient, now: datetime
) -> list[tuple[TomTomRoute, bool]]:
    """Up to three routes as (route, generated). TomTom's own routes come first."""
    origin = (request.origin.lat, request.origin.lon)
    destination = (request.destination.lat, request.destination.lon)
    # TomTom rejects departAt in the past; we accept departures up to a few minutes ago.
    depart_at = max(request.departure, now + timedelta(minutes=1)).astimezone(UTC)
    weight_kg = gross_vehicle_weight_kg(request.load_lb)

    found = tomtom.calculate_routes([origin, destination], depart_at, weight_kg, ROUTE_COUNT - 1)
    if not found:
        raise PlanError("No truck route was found between these places.")
    main = found[0]
    if main.length_m / METERS_PER_MILE < MIN_ROUTE_MILES:
        raise PlanError("Origin and destination are too close together to plan a route.")

    routes = [(r, False) for r in found[:ROUTE_COUNT]]
    if len(routes) < ROUTE_COUNT:
        cumulative = cumulative_m(main.points, main.length_m)
        middle = interpolate_at(main.points, cumulative, main.length_m * 0.5)
        ahead = interpolate_at(main.points, cumulative, main.length_m * 0.55)
        straight_m = haversine_m(origin, destination)
        for fraction in VIA_OFFSETS:
            if len(routes) >= ROUTE_COUNT:
                break
            side = 1 if fraction > 0 else -1
            via = offset_point(middle, ahead, abs(fraction) * straight_m, side)
            extra = tomtom.calculate_routes([origin, via, destination], depart_at, weight_kg, 0)
            if extra and not any(_same_route(extra[0], r) for r, _ in routes):
                routes.append((extra[0], True))
    return routes


def gross_vehicle_weight_kg(load_lb: float) -> int:
    return round(min(load_lb + EMPTY_TRUCK_LB, MAX_GROSS_LB) * KG_PER_LB)


def _same_route(a: TomTomRoute, b: TomTomRoute) -> bool:
    """Same length and time within 1%, and the same road at 25%, 50% and 75% of the way."""
    if abs(a.length_m - b.length_m) > DUPLICATE_TOLERANCE * b.length_m:
        return False
    if abs(a.travel_time_s - b.travel_time_s) > DUPLICATE_TOLERANCE * b.travel_time_s:
        return False
    cumulative_a = cumulative_m(a.points, a.length_m)
    cumulative_b = cumulative_m(b.points, b.length_m)
    return all(
        haversine_m(
            interpolate_at(a.points, cumulative_a, a.length_m * f),
            interpolate_at(b.points, cumulative_b, b.length_m * f),
        )
        <= DUPLICATE_DISTANCE_M
        for f in (0.25, 0.5, 0.75)
    )


def _prepare(index: int, route: TomTomRoute, generated: bool, request: PlanRequest) -> PreparedRoute:
    cumulative = cumulative_m(route.points, route.length_m)
    # Travel time along the route, from TomTom's guidance instructions.
    timeline = sorted({(0.0, 0.0), *route.timeline, (route.length_m, route.travel_time_s)})
    offsets, times = [t[0] for t in timeline], [t[1] for t in timeline]

    checkpoints = []
    for mile in checkpoint_miles(route.length_m / METERS_PER_MILE, request.interval_miles):
        meters = mile * METERS_PER_MILE
        seconds = interpolate_series(offsets, times, meters)
        checkpoints.append(
            Checkpoint(
                mile=mile,
                position=interpolate_at(route.points, cumulative, meters),
                eta=request.departure + timedelta(seconds=seconds),
            )
        )
    return PreparedRoute(
        route_id=f"route-{index + 1}",
        name=f"Route {index + 1}",
        generated=generated,
        source=route,
        cumulative=cumulative,
        checkpoints=checkpoints,
    )


# --- weather ------------------------------------------------------------------


def _weather_at(
    position: LatLon, when: datetime, series: dict[LatLon, HourlySeries]
) -> tuple[Weather | None, datetime | None]:
    """Forecast at the hour nearest `when`, or (None, None) outside the forecast."""
    hourly = series.get(weather_key(*position))
    if hourly is None:
        return None, None
    index = nearest_forecast_hour(when, hourly.times)
    if index is None:
        return None, None
    return hourly.weather_at(index), hourly.times[index]


def _heatmap_frames(
    grid: list[LatLon], series: dict[LatLon, HourlySeries], request: PlanRequest
) -> list[dict[str, Any]]:
    """Risk score per grid point for each hour 0..48 after departure (rounded to the hour)."""
    departure = request.departure.astimezone(ZoneInfo(request.timezone))
    start = departure.replace(minute=0, second=0, microsecond=0)
    if departure.minute >= 30:
        start += timedelta(hours=1)
    frames = []
    for hour in range(HEATMAP_HOURS + 1):
        when = start + timedelta(hours=hour)
        scores = []
        for point in grid:
            weather, _ = _weather_at(point, when, series)
            scores.append(round(risk_score(weather, request.load_lb), 2) if weather else None)
        frames.append({"hour": hour, "time": _iso(when, request), "scores": scores})
    return frames


# --- output -------------------------------------------------------------------


def _route_output(
    route: PreparedRoute,
    risk: RouteRisk,
    assessed: list[tuple[Checkpoint, Weather | None, datetime | None, CheckpointRisk | None]],
    request: PlanRequest,
) -> dict[str, Any]:
    source = route.source
    geometry: list[LatLon] = []
    segments = []
    for segment in risk.segments:
        path = simplify(
            slice_path(
                source.points,
                route.cumulative,
                segment.start_mile * METERS_PER_MILE,
                segment.end_mile * METERS_PER_MILE,
            ),
            SIMPLIFY_TOLERANCE_DEG,
        )
        start_index = max(len(geometry) - 1, 0)
        geometry.extend(path[1:] if geometry else path)  # consecutive segments share a point
        segments.append(
            {
                "start_mile": round(segment.start_mile, 2),
                "end_mile": round(segment.end_mile, 2),
                "level": segment.level.name if segment.level is not None else None,
                "start_index": start_index,
                "end_index": len(geometry) - 1,
            }
        )

    return {
        "id": route.route_id,
        "name": route.name,
        "generated": route.generated,
        "distance_miles": round(risk.distance_miles, 1),
        "duration_s": round(source.travel_time_s),
        "departure": _iso(request.departure, request),
        "arrival": _iso(request.departure + timedelta(seconds=source.travel_time_s), request),
        "effective_settings": source.effective_settings,
        "geometry": [[round(lon, 5), round(lat, 5)] for lat, lon in geometry],
        "segments": segments,
        "summary": {
            "miles_by_level": {level.name: round(m, 1) for level, m in risk.miles_by_level.items()},
            "no_forecast_miles": round(risk.no_forecast_miles, 1),
            "average_risk": round(risk.average_risk, 3) if risk.average_risk is not None else None,
            "no_travel": risk.no_travel,
        },
        "checkpoints": [
            _checkpoint_output(c, weather, forecast_time, checkpoint_risk, request)
            for c, weather, forecast_time, checkpoint_risk in assessed
        ],
    }


def _checkpoint_output(
    checkpoint: Checkpoint,
    weather: Weather | None,
    forecast_time: datetime | None,
    checkpoint_risk: CheckpointRisk | None,
    request: PlanRequest,
) -> dict[str, Any]:
    lat, lon = checkpoint.position
    output: dict[str, Any] = {
        "mile": round(checkpoint.mile, 1),
        "lat": round(lat, 5),
        "lon": round(lon, 5),
        "eta": _iso(checkpoint.eta, request),
        "no_forecast": checkpoint_risk is None,
        "forecast_time": _iso(forecast_time, request) if forecast_time else None,
        "wind_mph": None,
        "rain_in_hr": None,
        "snow_in_hr": None,
        "level": None,
        "cause": None,
    }
    if weather is not None and checkpoint_risk is not None:
        cause = checkpoint_risk.cause
        output.update(
            wind_mph=weather.wind_mph,
            rain_in_hr=round(weather.rain_in_hr, 3),
            snow_in_hr=weather.snow_in_hr,
            level=checkpoint_risk.level.name,
            cause={
                "condition": cause.condition,
                "value": round(cause.value, 3),
                "unit": cause.unit,
                "rule": cause.rule,
            },
        )
    return output


def _place_output(place: Place) -> dict[str, Any]:
    return {"label": place.label, "lat": place.lat, "lon": place.lon}


def _iso(moment: datetime, request: PlanRequest) -> str:
    """ISO 8601 in the origin's time zone, so times read naturally for the driver."""
    return moment.astimezone(ZoneInfo(request.timezone)).isoformat(timespec="seconds")
