"""Open-Meteo hourly forecast for many points, batched, deduplicated and cached.

Docs: https://open-meteo.com/en/docs
Points are rounded to 0.1 degree (about 7 miles), which is finer than the
forecast models' grid, so nearby checkpoints share one forecast. Each point's
series is cached for the current UTC hour.
"""

from collections.abc import Iterable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from functools import cached_property
from typing import Any

from django.core.cache import BaseCache

from ..geo import LatLon
from ..risk import Weather
from .http import ExternalServiceError, HttpClient

FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
SERVICE = "open_meteo"
FORECAST_DAYS = 7
POINTS_PER_REQUEST = 100
PARALLEL_REQUESTS = 4
CACHE_SECONDS = 3600


def weather_key(lat: float, lon: float) -> LatLon:
    return (round(lat, 1), round(lon, 1))


@dataclass(frozen=True)
class HourlySeries:
    start: datetime  # UTC, first hour
    wind_mph: tuple[float | None, ...]
    rain_in_hr: tuple[float | None, ...]
    snow_in_hr: tuple[float | None, ...]

    @cached_property
    def times(self) -> list[datetime]:
        return [self.start + timedelta(hours=h) for h in range(len(self.wind_mph))]

    def weather_at(self, index: int) -> Weather | None:
        values = (self.wind_mph[index], self.rain_in_hr[index], self.snow_in_hr[index])
        if any(v is None for v in values):
            return None
        return Weather(*values)


class OpenMeteoClient:
    def __init__(self, http: HttpClient, cache: BaseCache, now: datetime | None = None):
        self.http = http
        self.cache = cache
        self.now = now or datetime.now(UTC)

    def _cache_key(self, key: LatLon) -> str:
        return f"wx:{key[0]:.1f}:{key[1]:.1f}:{self.now:%Y%m%d%H}"

    def hourly(self, points: Iterable[LatLon]) -> dict[LatLon, HourlySeries]:
        """Forecast series for each point, keyed by `weather_key` of the point."""
        keys = sorted({weather_key(lat, lon) for lat, lon in points})
        cached = self.cache.get_many([self._cache_key(k) for k in keys])
        result = {k: cached[self._cache_key(k)] for k in keys if self._cache_key(k) in cached}
        missing = [k for k in keys if k not in result]

        batches = [missing[i : i + POINTS_PER_REQUEST] for i in range(0, len(missing), POINTS_PER_REQUEST)]
        with ThreadPoolExecutor(max_workers=PARALLEL_REQUESTS) as pool:
            for batch, series_list in zip(batches, pool.map(self._fetch, batches)):
                fetched = dict(zip(batch, series_list))
                result.update(fetched)
                self.cache.set_many({self._cache_key(k): s for k, s in fetched.items()}, CACHE_SECONDS)
        return result

    def _fetch(self, batch: list[LatLon]) -> list[HourlySeries]:
        status, body = self.http.get_json(
            SERVICE,
            FORECAST_URL,
            {
                "latitude": ",".join(f"{lat:.1f}" for lat, _ in batch),
                "longitude": ",".join(f"{lon:.1f}" for _, lon in batch),
                "hourly": "wind_speed_10m,rain,showers,snowfall",
                "wind_speed_unit": "mph",
                "precipitation_unit": "inch",
                "forecast_days": FORECAST_DAYS,
                "timezone": "GMT",
            },
        )
        if status != 200:
            reason = body.get("reason") if isinstance(body, dict) else None
            raise ExternalServiceError(SERVICE, reason or f"request failed with HTTP {status}")
        locations = body if isinstance(body, list) else [body]  # one point returns an object
        if len(locations) != len(batch):
            raise ExternalServiceError(SERVICE, "returned a different number of locations than requested")
        return [_parse_series(location) for location in locations]


def _parse_series(location: dict[str, Any]) -> HourlySeries:
    hourly = location["hourly"]
    rain = tuple(
        None if r is None or s is None else r + s for r, s in zip(hourly["rain"], hourly["showers"])
    )
    start = datetime.fromisoformat(hourly["time"][0]).replace(tzinfo=UTC)
    return HourlySeries(
        start=start,
        wind_mph=tuple(hourly["wind_speed_10m"]),
        rain_in_hr=rain,
        snow_in_hr=tuple(hourly["snowfall"]),
    )
