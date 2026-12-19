"""Shared HTTP access for external APIs: timeouts, clear errors, call counting.

Error messages never include the request URL, because TomTom URLs carry the
API key.
"""

import logging
import threading
from collections import Counter
from typing import Any

import requests

logger = logging.getLogger(__name__)

CONNECT_TIMEOUT_S = 5
READ_TIMEOUT_S = 25


class ExternalServiceError(Exception):
    """An outside call failed. `status` is the HTTP status our API should return."""

    def __init__(self, service: str, message: str, status: int = 502, code: str | None = None):
        super().__init__(f"{service}: {message}")
        self.service = service
        self.message = message
        self.status = status
        self.code = code  # machine-readable reason the UI can act on, e.g. "weather_busy"


class HttpClient:
    """One per /api/plan or /api/geocode request, so `calls` counts that request's calls."""

    def __init__(self, session: requests.Session | None = None):
        self.session = session or requests.Session()
        self.calls: Counter[str] = Counter()
        self._lock = threading.Lock()

    def get_json(self, service: str, url: str, params: dict[str, Any]) -> tuple[int, Any]:
        """GET and parse JSON. Returns (status code, body); raises on network failures."""
        with self._lock:
            self.calls[service] += 1
        try:
            response = self.session.get(url, params=params, timeout=(CONNECT_TIMEOUT_S, READ_TIMEOUT_S))
        except requests.Timeout:
            raise ExternalServiceError(service, "the service did not respond in time", status=504) from None
        except requests.RequestException as exc:
            logger.warning("%s request failed: %s", service, type(exc).__name__)
            raise ExternalServiceError(service, "the service could not be reached") from None
        try:
            body = response.json()
        except ValueError:
            raise ExternalServiceError(
                service, f"unexpected response (HTTP {response.status_code})"
            ) from None
        return response.status_code, body
