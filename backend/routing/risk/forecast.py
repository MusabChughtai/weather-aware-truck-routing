"""Pick the forecast hour for a checkpoint ETA."""

import math
from collections.abc import Sequence
from datetime import datetime

HOUR_SECONDS = 3600


def nearest_forecast_hour(eta: datetime, hours: Sequence[datetime]) -> int | None:
    """Index of the forecast hour nearest `eta`, or None if `eta` is outside the forecast.

    `hours` must be timezone-aware, ascending and one hour apart (Open-Meteo's
    hourly series). An ETA exactly between two hours takes the later one. An
    ETA more than half an hour before the first or after the last hour has no
    nearest hour in the forecast, so it returns None: we do not guess.
    """
    if not hours:
        return None
    if eta.tzinfo is None or hours[0].tzinfo is None:
        raise ValueError("eta and forecast hours must be timezone-aware")
    offset_hours = (eta - hours[0]).total_seconds() / HOUR_SECONDS
    index = math.floor(offset_hours + 0.5)
    return index if 0 <= index < len(hours) else None
