"""Classify the weather at one checkpoint.

Thresholds come from the brief. A value that sits on a boundary shared by two
classes takes the higher class (25 mph wind is Moderate). Where the brief
writes an open upper bound (rain > 1.00, snow > 3.0) the boundary value stays
in the lower class (1.00 in/hr rain is Severe).
"""

from dataclasses import dataclass

from .levels import RiskLevel


@dataclass(frozen=True)
class Band:
    """Values below `upper` (or equal to it when `upper_inclusive`) get `level`."""

    upper: float
    level: RiskLevel
    upper_inclusive: bool = False

    def contains(self, value: float) -> bool:
        return value < self.upper or (self.upper_inclusive and value == self.upper)


@dataclass(frozen=True)
class Condition:
    name: str
    unit: str
    decimals: int  # for band text only
    bands: tuple[Band, ...]  # ascending; anything above the last band is NO_TRAVEL


WIND = Condition(
    name="wind",
    unit="mph",
    decimals=0,
    bands=(
        Band(25, RiskLevel.LOW),
        Band(35, RiskLevel.MODERATE),
        Band(45, RiskLevel.HIGH),
        Band(55, RiskLevel.SEVERE),
    ),
)

RAIN = Condition(
    name="rain",
    unit="in/hr",
    decimals=2,
    bands=(
        Band(0.10, RiskLevel.LOW),
        Band(0.25, RiskLevel.MODERATE),
        Band(0.50, RiskLevel.HIGH),
        Band(1.00, RiskLevel.SEVERE, upper_inclusive=True),
    ),
)

SNOW = Condition(
    name="snow",
    unit="in/hr",
    decimals=1,
    bands=(
        Band(0.5, RiskLevel.LOW),
        Band(1.0, RiskLevel.MODERATE),
        Band(2.0, RiskLevel.HIGH),
        Band(3.0, RiskLevel.SEVERE, upper_inclusive=True),
    ),
)


@dataclass(frozen=True)
class LoadRule:
    """Wind in [min_wind, max_wind) with load above `load_over_lb` is at least `level`."""

    min_wind: float
    max_wind: float | None
    load_over_lb: float | None  # None means any load
    level: RiskLevel
    text: str

    def applies(self, wind_mph: float, load_lb: float) -> bool:
        if wind_mph < self.min_wind:
            return False
        if self.max_wind is not None and wind_mph >= self.max_wind:
            return False
        return self.load_over_lb is None or load_lb > self.load_over_lb


LOAD_RULES = (
    LoadRule(55, None, None, RiskLevel.NO_TRAVEL, "wind >= 55 mph is No Travel for any load"),
    LoadRule(45, 55, 30_000, RiskLevel.NO_TRAVEL, "wind 45-54 mph with load > 30,000 lb is No Travel"),
    LoadRule(35, 45, 40_000, RiskLevel.SEVERE, "wind 35-44 mph with load > 40,000 lb is Severe"),
)


@dataclass(frozen=True)
class Weather:
    wind_mph: float
    rain_in_hr: float
    snow_in_hr: float


@dataclass(frozen=True)
class Cause:
    """Why a checkpoint got its level: the deciding condition and the rule applied."""

    condition: str
    value: float
    unit: str
    level: RiskLevel
    rule: str


@dataclass(frozen=True)
class CheckpointRisk:
    level: RiskLevel
    cause: Cause


def classify(value: float, condition: Condition) -> RiskLevel:
    for band in condition.bands:
        if band.contains(value):
            return band.level
    return RiskLevel.NO_TRAVEL


def _band_text(condition: Condition, level: RiskLevel) -> str:
    """Human-readable range of the band for `level`, e.g. '0.25 to <0.50 in/hr'."""
    fmt = f"{{:.{condition.decimals}f}}"
    bands = condition.bands
    if level == RiskLevel.NO_TRAVEL:
        last = bands[-1]
        op = ">" if last.upper_inclusive else ">="
        return f"{op}{fmt.format(last.upper)} {condition.unit}"
    index = next(i for i, band in enumerate(bands) if band.level == level)
    band = bands[index]
    upper = ("<=" if band.upper_inclusive else "<") + fmt.format(band.upper)
    if index == 0:
        return f"{upper} {condition.unit}"
    return f"{fmt.format(bands[index - 1].upper)} to {upper} {condition.unit}"


def _threshold_cause(condition: Condition, value: float) -> Cause:
    level = classify(value, condition)
    rule = f"{condition.name} {_band_text(condition, level)} is {level.label}"
    return Cause(condition.name, value, condition.unit, level, rule)


def _wind_cause(wind_mph: float, load_lb: float) -> Cause:
    """Wind threshold, then load rules. Load rules only ever raise the level."""
    cause = _threshold_cause(WIND, wind_mph)
    for rule in LOAD_RULES:
        if rule.applies(wind_mph, load_lb) and rule.level > cause.level:
            cause = Cause(WIND.name, wind_mph, WIND.unit, rule.level, f"load rule: {rule.text}")
    return cause


def assess_checkpoint(weather: Weather, load_lb: float) -> CheckpointRisk:
    """Worst of wind (after load rules), rain and snow.

    On a tie the cause is reported in the order wind, rain, snow.
    """
    causes = (
        _wind_cause(weather.wind_mph, load_lb),
        _threshold_cause(RAIN, weather.rain_in_hr),
        _threshold_cause(SNOW, weather.snow_in_hr),
    )
    worst = max(causes, key=lambda c: c.level)  # max() keeps the first of equal items
    return CheckpointRisk(level=worst.level, cause=worst)


def _band_position(value: float, condition: Condition) -> float:
    """Level plus how far `value` sits inside its band, in [level, level + 1)."""
    lower = 0.0
    for band in condition.bands:
        if band.contains(value):
            fraction = (value - lower) / (band.upper - lower)
            return band.level + min(max(fraction, 0.0), 0.999)
        lower = band.upper
    return float(RiskLevel.NO_TRAVEL)


def risk_score(weather: Weather, load_lb: float) -> float:
    """Continuous score in [0, 4] for the heatmap; floor(score) == assess_checkpoint level.

    Each condition is placed linearly inside its band and the worst is taken.
    A load rule lifts the score to at least its level.
    """
    level = assess_checkpoint(weather, load_lb).level
    raw = max(
        _band_position(weather.wind_mph, WIND),
        _band_position(weather.rain_in_hr, RAIN),
        _band_position(weather.snow_in_hr, SNOW),
    )
    return max(raw, float(level))
