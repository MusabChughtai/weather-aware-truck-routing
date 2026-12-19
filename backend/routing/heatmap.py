"""Coarse weather grid over the trip corridor, for the heatmap."""

import math
from collections.abc import Sequence

from .geo import LatLon

TARGET_COLUMNS = 30  # grid cells along the longer side of the routes' bounding box
MIN_STEP_DEG = 0.1
MAX_STEP_DEG = 1.0
CORRIDOR_STEPS = 1.5  # keep grid points within this many steps of a route


def grid_step(paths: Sequence[Sequence[LatLon]]) -> float:
    """Grid spacing in degrees, a multiple of 0.1 so points line up with the weather cache."""
    lats = [p[0] for path in paths for p in path]
    lons = [p[1] for path in paths for p in path]
    span = max(max(lats) - min(lats), max(lons) - min(lons))
    step = math.ceil(span / TARGET_COLUMNS * 10) / 10
    return min(max(step, MIN_STEP_DEG), MAX_STEP_DEG)


def corridor_grid(paths: Sequence[Sequence[LatLon]]) -> list[LatLon]:
    """Grid points (lat, lon) that lie within the corridor around any of the paths."""
    step = grid_step(paths)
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
