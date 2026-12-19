import pytest

from routing.risk import RAIN, SNOW, WIND, RiskLevel, Weather, assess_checkpoint, classify, risk_score

L, M, H, S, N = (
    RiskLevel.LOW,
    RiskLevel.MODERATE,
    RiskLevel.HIGH,
    RiskLevel.SEVERE,
    RiskLevel.NO_TRAVEL,
)
LIGHT_LOAD = 10_000


@pytest.mark.parametrize(
    ("mph", "expected"),
    [
        (0, L),
        (24.9, L),
        (25, M),
        (34.9, M),
        (35, H),
        (44.9, H),
        (45, S),
        (54.9, S),
        (55, N),
        (80, N),
    ],
)
def test_wind_thresholds(mph, expected):
    assert classify(mph, WIND) == expected


@pytest.mark.parametrize(
    ("inches", "expected"),
    [
        (0, L),
        (0.09, L),
        (0.10, M),
        (0.24, M),
        (0.25, H),
        (0.49, H),
        (0.50, S),
        (1.00, S),
        (1.01, N),
    ],
)
def test_rain_thresholds(inches, expected):
    assert classify(inches, RAIN) == expected


@pytest.mark.parametrize(
    ("inches", "expected"),
    [
        (0, L),
        (0.49, L),
        (0.5, M),
        (0.99, M),
        (1.0, H),
        (1.99, H),
        (2.0, S),
        (3.0, S),
        (3.01, N),
    ],
)
def test_snow_thresholds(inches, expected):
    assert classify(inches, SNOW) == expected


def wind_only(mph: float) -> Weather:
    return Weather(wind_mph=mph, rain_in_hr=0, snow_in_hr=0)


# Load rules, each at and just over its limit (wind and weight).
@pytest.mark.parametrize(
    ("mph", "load_lb", "expected"),
    [
        # >= 55 mph: No Travel for any load
        (54.9, 1, S),
        (55, 1, N),
        (55, 80_000, N),
        # 45-54 mph and > 30,000 lb: No Travel
        (45, 30_000, S),
        (45, 30_001, N),
        (54.9, 30_000, S),
        (54.9, 30_001, N),
        (44.9, 30_001, H),  # below the wind band; only the 40,000 lb rule could apply
        # 35-44 mph and > 40,000 lb: Severe
        (35, 40_000, H),
        (35, 40_001, S),
        (44.9, 40_000, H),
        (44.9, 40_001, S),
        (34.9, 40_001, M),  # below the wind band
        (45, 40_001, N),  # heavy load in the 45-54 band follows the 30,000 lb rule
    ],
)
def test_load_rules(mph, load_lb, expected):
    assert assess_checkpoint(wind_only(mph), load_lb).level == expected


def test_load_rule_is_named_in_cause():
    risk = assess_checkpoint(wind_only(40), 40_001)
    assert risk.cause.condition == "wind"
    assert risk.cause.level == S
    assert risk.cause.rule.startswith("load rule:")


def test_load_never_lowers_level():
    # Light loads still get the plain wind threshold.
    assert assess_checkpoint(wind_only(50), 1).level == S
    assert assess_checkpoint(wind_only(40), 1).level == H


def test_worst_of_three_takes_highest():
    weather = Weather(wind_mph=30, rain_in_hr=0.30, snow_in_hr=0.1)  # M, H, L
    risk = assess_checkpoint(weather, LIGHT_LOAD)
    assert risk.level == H
    assert risk.cause.condition == "rain"
    assert risk.cause.value == 0.30
    assert risk.cause.unit == "in/hr"


def test_worst_of_three_snow_wins():
    weather = Weather(wind_mph=10, rain_in_hr=0.12, snow_in_hr=2.5)  # L, M, S
    risk = assess_checkpoint(weather, LIGHT_LOAD)
    assert risk.level == S
    assert risk.cause.condition == "snow"


def test_worst_of_three_uses_wind_after_load_rule():
    weather = Weather(wind_mph=40, rain_in_hr=0.30, snow_in_hr=0)  # wind H -> S by load, rain H
    risk = assess_checkpoint(weather, 45_000)
    assert risk.level == S
    assert risk.cause.condition == "wind"


def test_tie_reports_wind_then_rain_then_snow():
    weather = Weather(wind_mph=10, rain_in_hr=0.30, snow_in_hr=1.5)  # L, H, H
    assert assess_checkpoint(weather, LIGHT_LOAD).cause.condition == "rain"


def test_calm_weather_is_low():
    risk = assess_checkpoint(Weather(5, 0, 0), LIGHT_LOAD)
    assert risk.level == L
    assert risk.cause.rule == "wind <25 mph is Low"


def test_cause_rule_text_describes_band():
    risk = assess_checkpoint(Weather(10, 0.30, 0), LIGHT_LOAD)
    assert risk.cause.rule == "rain 0.25 to <0.50 in/hr is High"
    risk = assess_checkpoint(Weather(10, 1.2, 0), LIGHT_LOAD)
    assert risk.cause.rule == "rain >1.00 in/hr is No Travel"


@pytest.mark.parametrize("mph", [0, 12.5, 24.9, 25, 30, 44.9, 45, 54.9, 55, 70])
@pytest.mark.parametrize("rain", [0, 0.05, 0.10, 0.3, 1.0, 1.2])
@pytest.mark.parametrize("snow", [0, 0.7, 3.0, 3.5])
@pytest.mark.parametrize("load_lb", [10_000, 30_001, 40_001])
def test_risk_score_floors_to_checkpoint_level(mph, rain, snow, load_lb):
    weather = Weather(mph, rain, snow)
    score = risk_score(weather, load_lb)
    assert 0 <= score <= 4
    assert int(score) == assess_checkpoint(weather, load_lb).level


def test_risk_score_is_continuous_within_band():
    assert risk_score(Weather(30, 0, 0), LIGHT_LOAD) == pytest.approx(1.5)  # halfway through 25-35
    assert risk_score(Weather(0, 0, 0), LIGHT_LOAD) == 0
