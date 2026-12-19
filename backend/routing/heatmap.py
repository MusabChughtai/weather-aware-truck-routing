"""Coarse weather grid over the trip corridor, for the heatmap."""

import math
from collections.abc import Sequence

from .geo import LatLon

TARGET_COLUMNS = 20  # starting grid cells along the longer side of the routes' bounding box
MIN_STEP_DEG = 0.1
MAX_STEP_DEG = 3.0
CORRIDOR_STEPS = 1.5  # keep grid points within this many steps of a route
MAX_GRID_POINTS = 120  # each point is one Open-Meteo location, which counts against its rate limits


def grid_step(paths: Sequence[Sequence[LatLon]]) -> float:
    """Grid spacing in degrees, a multiple of 0.1 so points line up with the weather cache."""
    lats = [p[0] for path in paths for p in path]
    lons = [p[1] for path in paths for p in path]
    span = max(max(lats) - min(lats), max(lons) - min(lons))
    step = math.ceil(span / TARGET_COLUMNS * 10) / 10
    return min(max(step, MIN_STEP_DEG), MAX_STEP_DEG)


def corridor_grid(paths: Sequence[Sequence[LatLon]], max_points: int = MAX_GRID_POINTS) -> list[LatLon]:
    """Grid points (lat, lon) within the corridor around the paths, at most `max_points`.

    Starts from `grid_step` and widens the spacing by 0.1 degree until the corridor fits the budget.
    """
    step = grid_step(paths)
    while True:
        grid = _corridor_grid(paths, step)
        if len(grid) <= max_points or step >= MAX_STEP_DEG:
            return grid
        step = round(step + 0.1, 1)


def _corridor_grid(paths: Sequence[Sequence[LatLon]], step: float) -> list[LatLon]:
    radius = step * CORRIDOR_STEPS
    samples = _thin([p for path in paths for p in path], step / 2)
    mean_lat = sum(p[0] for p in samples) / len(samples)
    lon_scale = math.cos(math.radians(mean_lat))

    lat_lo = math.floor(min(p[0] for p in samples) / step) - math.ceil(CORRIDOR_STEPS)
    lat_hi = math.ceil(max(p[0] for p in samples) / step) + math.ceil(CORRIDOR_STEPS)
    lon_lo = math.floor(min(p[1] for p in samples) / step) - math.ceil(CORRIDOR_STEPS)
    lon_hi = math.ceil(max(p[1] for p in samples) / step) + math.ceil(CORRIDOR_STEPS)

    grid = []
    for i in range(lat_lo, lat_hi + 1):
        lat = round(i * step, 1)
        nearby = [s for s in samples if abs(s[0] - lat) <= radius]
        for j in range(lon_lo, lon_hi + 1):
            lon = round(j * step, 1)
            if any(math.hypot(s[0] - lat, (s[1] - lon) * lon_scale) <= radius for s in nearby):
                grid.append((lat, lon))
    return grid


def _thin(points: Sequence[LatLon], min_gap_deg: float) -> list[LatLon]:
    """Drop points closer than `min_gap_deg` to the previously kept one."""
    kept = [points[0]]
    for p in points[1:]:
        last = kept[-1]
        if abs(p[0] - last[0]) >= min_gap_deg or abs(p[1] - last[1]) >= min_gap_deg:
            kept.append(p)
    return kept
