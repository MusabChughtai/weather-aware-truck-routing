"""Rank routes and explain the pick.

Order: routes without No Travel checkpoints first, then ascending by
(severe miles, high miles, average risk, duration). Miles are compared at
0.1-mile precision and average risk at 0.001 so float noise cannot decide a
ranking. Routes equal on every key keep their input order (the routing
service's order).
"""

import math
from collections.abc import Sequence
from dataclasses import dataclass

from .route import RouteRisk

MILES_PRECISION = 1
AVERAGE_RISK_PRECISION = 3


@dataclass(frozen=True)
class RouteCandidate:
    route_id: str
    name: str
    risk: RouteRisk
    duration_s: float


@dataclass(frozen=True)
class Ranking:
    order: tuple[str, ...]  # route ids, best first
    recommended_id: str
    reason: str


def ranking_key(candidate: RouteCandidate) -> tuple[bool, float, float, float, float]:
    risk = candidate.risk
    average = (
        round(risk.average_risk, AVERAGE_RISK_PRECISION)
        if risk.average_risk is not None
        else math.inf
    )
    return (
        risk.no_travel,
        round(risk.severe_miles, MILES_PRECISION),
        round(risk.high_miles, MILES_PRECISION),
        average,
        candidate.duration_s,
    )


def rank_routes(candidates: Sequence[RouteCandidate]) -> Ranking:
    if not candidates:
        raise ValueError("no routes to rank")
    ordered = sorted(candidates, key=ranking_key)  # sorted() is stable
    return Ranking(
        order=tuple(c.route_id for c in ordered),
        recommended_id=ordered[0].route_id,
        reason=_reason(ordered),
    )


def _format_duration(seconds: float) -> str:
    minutes = round(seconds / 60)
    hours, minutes = divmod(minutes, 60)
    return f"{hours} h {minutes:02d} min" if hours else f"{minutes} min"


def _reason(ordered: Sequence[RouteCandidate]) -> str:
    best = ordered[0]
    if best.risk.no_travel:
        return (
            f"Every route crosses No Travel conditions; {best.name} is the least risky of them, "
            "but travel is not advised at this departure time."
        )
    if len(ordered) == 1:
        return f"{best.name} is the only route available."

    runner_up = ordered[1]
    best_key, other_key = ranking_key(best), ranking_key(runner_up)

    if best_key[0] != other_key[0]:
        blocked = ", ".join(c.name for c in ordered if c.risk.no_travel)
        return f"{best.name} is recommended because it avoids the No Travel conditions on {blocked}."
    if best_key[1] != other_key[1]:
        return (
            f"{best.name} is recommended because it has the fewest Severe miles "
            f"({best_key[1]:.1f} vs {other_key[1]:.1f} on {runner_up.name})."
        )
    if best_key[2] != other_key[2]:
        return (
            f"{best.name} is recommended because it ties {runner_up.name} on Severe miles "
            f"and has fewer High miles ({best_key[2]:.1f} vs {other_key[2]:.1f})."
        )
    if best_key[3] != other_key[3]:
        return (
            f"{best.name} is recommended because it ties {runner_up.name} on Severe and High miles "
            f"and has a lower average risk ({best_key[3]:.2f} vs {other_key[3]:.2f})."
        )
    if best_key[4] != other_key[4]:
        return (
            f"{best.name} is recommended because it ties {runner_up.name} on weather risk "
            f"and is faster ({_format_duration(best.duration_s)} vs "
            f"{_format_duration(runner_up.duration_s)})."
        )
    return (
        f"{best.name} is recommended because it ties {runner_up.name} on every criterion "
        "and the routing service listed it first."
    )
