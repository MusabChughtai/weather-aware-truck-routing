"""Turn checkpoint levels into per-segment levels and a route summary.

A checkpoint whose ETA falls outside the forecast has level None ("no
forecast"). A segment takes the worse of its endpoints' known levels, so a
known hazard is never hidden by a missing forecast. Only a segment with no
known endpoint is counted as no-forecast miles, and those miles are left out
of the average risk.
"""

from collections.abc import Sequence
from dataclasses import dataclass

from .levels import RiskLevel


@dataclass(frozen=True)
class Segment:
    start_mile: float
    end_mile: float
    level: RiskLevel | None

    @property
    def miles(self) -> float:
        return self.end_mile - self.start_mile


@dataclass(frozen=True)
class RouteRisk:
    distance_miles: float
    segments: tuple[Segment, ...]
    miles_by_level: dict[RiskLevel, float]
    no_forecast_miles: float
    average_risk: float | None  # None when no segment has a known level
    no_travel: bool

    @property
    def severe_miles(self) -> float:
        return self.miles_by_level[RiskLevel.SEVERE]

    @property
    def high_miles(self) -> float:
        return self.miles_by_level[RiskLevel.HIGH]


def checkpoint_miles(total_miles: float, interval_miles: float) -> list[float]:
    """Mile markers for checkpoints: origin, every `interval_miles`, destination."""
    if total_miles <= 0:
        raise ValueError("total_miles must be positive")
    if interval_miles <= 0:
        raise ValueError("interval_miles must be positive")
    miles = [0.0]
    step = 1
    while step * interval_miles < total_miles:
        miles.append(float(step * interval_miles))
        step += 1
    miles.append(float(total_miles))
    return miles


def summarize_route(checkpoints: Sequence[tuple[float, RiskLevel | None]]) -> RouteRisk:
    """Summarize a route from (mile, level) pairs ordered from origin to destination."""
    if len(checkpoints) < 2:
        raise ValueError("a route needs at least two checkpoints")
    if checkpoints[0][0] != 0:
        raise ValueError("the first checkpoint must be at mile 0")

    segments = []
    for (start, start_level), (end, end_level) in zip(checkpoints, checkpoints[1:]):
        if end <= start:
            raise ValueError("checkpoint miles must be strictly increasing")
        known = [level for level in (start_level, end_level) if level is not None]
        segments.append(Segment(start, end, max(known) if known else None))

    miles_by_level = {level: 0.0 for level in RiskLevel}
    no_forecast_miles = 0.0
    weighted_score = 0.0
    for segment in segments:
        if segment.level is None:
            no_forecast_miles += segment.miles
        else:
            miles_by_level[segment.level] += segment.miles
            weighted_score += segment.level * segment.miles

    known_miles = sum(miles_by_level.values())
    return RouteRisk(
        distance_miles=checkpoints[-1][0],
        segments=tuple(segments),
        miles_by_level=miles_by_level,
        no_forecast_miles=no_forecast_miles,
        average_risk=weighted_score / known_miles if known_miles > 0 else None,
        no_travel=any(level == RiskLevel.NO_TRAVEL for _, level in checkpoints),
    )
