from datetime import UTC, datetime, timedelta

from rest_framework import serializers

from .clients.tomtom import Place

MAX_DEPARTURE_AHEAD = timedelta(hours=48)
# A departure chosen as "now" is a few minutes old by the time it is submitted.
DEPARTURE_GRACE = timedelta(minutes=15)


class PlaceField(serializers.Field):
    """A place as free text to geocode, or as {"lat", "lon", "label"} from autocomplete."""

    default_error_messages = {
        "invalid": 'Enter a place name or an object with "lat" and "lon".',
        "blank": "This field may not be blank.",
        "range": "Latitude must be within -90..90 and longitude within -180..180.",
    }

    def to_internal_value(self, data):
        if isinstance(data, str):
            text = data.strip()
            if not text:
                self.fail("blank")
            return text
        if isinstance(data, dict):
            try:
                lat, lon = float(data["lat"]), float(data["lon"])
            except (KeyError, TypeError, ValueError):
                self.fail("invalid")
            if not (-90 <= lat <= 90 and -180 <= lon <= 180):
                self.fail("range")
            label = str(data.get("label") or f"{lat:.4f}, {lon:.4f}")
            return Place(label=label, lat=lat, lon=lon)
        self.fail("invalid")

    def to_representation(self, value):
        return value


class PlanRequestSerializer(serializers.Serializer):
    origin = PlaceField()
    destination = PlaceField()
    departure = serializers.CharField(help_text="ISO 8601; without an offset it is the origin's local time")
    load_lb = serializers.FloatField(min_value=1, max_value=80_000)
    interval_miles = serializers.ChoiceField(choices=[10, 25, 50], default=25)

    def validate_departure(self, value: str) -> datetime:
        """ISO 8601. Without a UTC offset it is local time at the origin (resolved in the view)."""
        try:
            return datetime.fromisoformat(value)
        except ValueError:
            raise serializers.ValidationError("Use ISO 8601, e.g. 2026-12-19T08:00.") from None


def departure_window_error(departure: datetime, now: datetime | None = None) -> str | None:
    """Why a timezone-aware departure is not allowed, or None if it is."""
    now = now or datetime.now(UTC)
    if departure < now - DEPARTURE_GRACE:
        return "Departure must not be in the past."
    if departure > now + MAX_DEPARTURE_AHEAD:
        return "Departure must be within the next 48 hours."
    return None


class GeocodeQuerySerializer(serializers.Serializer):
    q = serializers.CharField(min_length=2, max_length=200)


class PointQuerySerializer(serializers.Serializer):
    lat = serializers.FloatField(min_value=-90, max_value=90)
    lon = serializers.FloatField(min_value=-180, max_value=180)
