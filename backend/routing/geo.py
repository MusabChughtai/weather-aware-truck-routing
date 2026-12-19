"""Small geometry helpers for route polylines. Points are (lat, lon) tuples."""

import math
from bisect import bisect_right
from collections.abc import Sequence

EARTH_RADIUS_M = 6_371_008.8
METERS_PER_MILE = 1609.344

LatLon = tuple[float, float]


def haversine_m(a: LatLon, b: LatLon) -> float:
    lat1, lon1, lat2, lon2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 2 * EARTH_RADIUS_M * math.asin(math.sqrt(h))


def cumulative_m(points: Sequence[LatLon], total_m: float | None = None) -> list[float]:
    """Distance from the start to each point. With `total_m`, scale so the last value equals it.

    Scaling makes our mile markers agree with the routing service's own route length.
    """
    distances = [0.0]
    for a, b in zip(points, points[1:]):
        distances.append(distances[-1] + haversine_m(a, b))
    if total_m is not None and distances[-1] > 0:
        factor = total_m / distances[-1]
        distances = [d * factor for d in distances]
    return distances


def interpolate_at(points: Sequence[LatLon], cumulative: Sequence[float], distance: float) -> LatLon:
    """The point `distance` meters along the path."""
    if distance <= 0:
        return points[0]
    if distance >= cumulative[-1]:
        return points[-1]
    i = bisect_right(cumulative, distance) - 1
    span = cumulative[i + 1] - cumulative[i]
    t = (distance - cumulative[i]) / span if span > 0 else 0.0
    (lat1, lon1), (lat2, lon2) = points[i], points[i + 1]
    return (lat1 + (lat2 - lat1) * t, lon1 + (lon2 - lon1) * t)


def interpolate_series(xs: Sequence[float], ys: Sequence[float], x: float) -> float:
    """Piecewise-linear y at x; `xs` ascending. Clamped at both ends."""
    if x <= xs[0]:
        return ys[0]
    if x >= xs[-1]:
        return ys[-1]
    i = bisect_right(xs, x) - 1
    span = xs[i + 1] - xs[i]
    t = (x - xs[i]) / span if span > 0 else 0.0
    return ys[i] + (ys[i + 1] - ys[i]) * t


def slice_path(
    points: Sequence[LatLon], cumulative: Sequence[float], start: float, end: float
) -> list[LatLon]:
    """The part of the path between two distances, with interpolated end points."""
    inner = [p for p, d in zip(points, cumulative) if start < d < end]
    return [interpolate_at(points, cumulative, start), *inner, interpolate_at(points, cumulative, end)]


def simplify(points: Sequence[LatLon], tolerance_deg: float) -> list[LatLon]:
    """Ramer-Douglas-Peucker in degree space; keeps the first and last points."""
    if len(points) < 3:
        return list(points)
    keep = [False] * len(points)
    keep[0] = keep[-1] = True
    stack = [(0, len(points) - 1)]
    while stack:
        first, last = stack.pop()
        (y1, x1), (y2, x2) = points[first], points[last]
        dx, dy = x2 - x1, y2 - y1
        length = math.hypot(dx, dy)
        worst, worst_index = 0.0, -1
        for i in range(first + 1, last):
            y, x = points[i]
            if length == 0:
                dist = math.hypot(x - x1, y - y1)
            else:
                dist = abs(dy * x - dx * y + x2 * y1 - y2 * x1) / length
            if dist > worst:
                worst, worst_index = dist, i
        if worst > tolerance_deg:
            keep[worst_index] = True
            stack.append((first, worst_index))
            stack.append((worst_index, last))
    return [p for p, k in zip(points, keep) if k]


def offset_point(origin: LatLon, toward: LatLon, distance_m: float, side: int) -> LatLon:
    """A point `distance_m` from `origin`, perpendicular to the origin->toward bearing.

    `side` is +1 for left of travel, -1 for right. Uses a local flat-earth
    approximation, which is fine for the tens of miles involved.
    """
    lat0 = math.radians(origin[0])
    east = (toward[1] - origin[1]) * math.cos(lat0)
    north = toward[0] - origin[0]
    norm = math.hypot(east, north) or 1.0
    # Rotate the unit direction 90 degrees: left of (e, n) is (-n, e).
    perp_east, perp_north = -north / norm * side, east / norm * side
    meters_per_deg = math.pi * EARTH_RADIUS_M / 180
    return (
        origin[0] + perp_north * distance_m / meters_per_deg,
        origin[1] + perp_east * distance_m / (meters_per_deg * math.cos(lat0)),
    )
