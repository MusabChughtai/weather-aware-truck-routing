"""Pure risk engine: classify weather, summarize routes, rank them.

No Django imports and no I/O, so every rule can be unit tested in isolation.
"""

from .conditions import (
    LOAD_RULES,
    RAIN,
    SNOW,
    WIND,
    Cause,
    CheckpointRisk,
    Weather,
    assess_checkpoint,
    classify,
    risk_score,
)
from .forecast import nearest_forecast_hour
from .levels import RiskLevel
from .ranking import Ranking, RouteCandidate, rank_routes, ranking_key
from .route import RouteRisk, Segment, checkpoint_miles, summarize_route

__all__ = [
    "LOAD_RULES",
    "RAIN",
    "SNOW",
    "WIND",
    "Cause",
    "CheckpointRisk",
    "Ranking",
    "RiskLevel",
    "RouteCandidate",
    "RouteRisk",
    "Segment",
    "Weather",
    "assess_checkpoint",
    "checkpoint_miles",
    "classify",
    "nearest_forecast_hour",
    "rank_routes",
    "ranking_key",
    "risk_score",
    "summarize_route",
]
