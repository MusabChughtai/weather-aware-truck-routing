import pytest

from routing.risk import RiskLevel, checkpoint_miles, summarize_route

L, M, H, S, N = (
    RiskLevel.LOW,
    RiskLevel.MODERATE,
    RiskLevel.HIGH,
    RiskLevel.SEVERE,
    RiskLevel.NO_TRAVEL,
)


def test_checkpoint_miles_includes_origin_and_destination():
    assert checkpoint_miles(60, 25) == [0, 25, 50, 60]


def test_checkpoint_miles_exact_multiple_has_no_duplicate_destination():
    assert checkpoint_miles(50, 25) == [0, 25, 50]


def test_checkpoint_miles_shorter_than_interval():
    assert checkpoint_miles(7.5, 25) == [0, 7.5]


@pytest.mark.parametrize("bad", [(0, 25), (100, 0), (-5, 10)])
def test_checkpoint_miles_rejects_non_positive(bad):
    with pytest.raises(ValueError):
        checkpoint_miles(*bad)


@pytest.mark.parametrize("interval", [10, 25, 50])
@pytest.mark.parametrize("total", [3.2, 49.99, 50, 1003.7, 1234.56])
def test_segment_miles_sum_to_route_distance(total, interval):
    miles = checkpoint_miles(total, interval)
    levels = [RiskLevel(i % 4) for i in range(len(miles))]
    risk = summarize_route(list(zip(miles, levels)))
    assert sum(s.miles for s in risk.segments) == pytest.approx(total)
    assert sum(risk.miles_by_level.values()) + risk.no_forecast_miles == pytest.approx(total)
    assert risk.distance_miles == total


def test_segment_takes_worse_endpoint():
    risk = summarize_route([(0, L), (25, H), (50, M), (60, L)])
    assert [s.level for s in risk.segments] == [H, H, M]


def test_miles_by_level_and_average():
    risk = summarize_route([(0, L), (25, S), (50, L), (60, L)])
    # segments: 0-25 S, 25-50 S, 50-60 L
    assert risk.miles_by_level[S] == 50
    assert risk.miles_by_level[L] == 10
    assert risk.severe_miles == 50
    assert risk.high_miles == 0
    assert risk.average_risk == pytest.approx((3 * 50 + 0 * 10) / 60)
    assert not risk.no_travel


def test_no_travel_flag():
    risk = summarize_route([(0, L), (25, N), (50, L)])
    assert risk.no_travel
    assert risk.miles_by_level[N] == 50


def test_no_forecast_checkpoints_do_not_hide_known_levels():
    risk = summarize_route([(0, L), (25, H), (50, None), (75, None), (80, None)])
    # 0-25 H, 25-50 H (known endpoint), 50-75 and 75-80 have no known endpoint
    assert [s.level for s in risk.segments] == [H, H, None, None]
    assert risk.high_miles == 50
    assert risk.no_forecast_miles == 30
    assert risk.average_risk == pytest.approx(2.0)  # unknown miles are left out


def test_all_no_forecast_has_no_average():
    risk = summarize_route([(0, None), (25, None)])
    assert risk.average_risk is None
    assert risk.no_forecast_miles == 25


@pytest.mark.parametrize(
    "points",
    [
        [(0, L)],
        [(5, L), (10, L)],
        [(0, L), (10, L), (10, L)],
    ],
)
def test_summarize_rejects_bad_input(points):
    with pytest.raises(ValueError):
        summarize_route(points)
