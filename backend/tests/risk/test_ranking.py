import pytest

from routing.risk import RiskLevel, RouteCandidate, RouteRisk, rank_routes


def make_risk(
    severe: float = 0,
    high: float = 0,
    average: float | None = 0.5,
    no_travel: bool = False,
) -> RouteRisk:
    """A RouteRisk with chosen ranking inputs; segments are irrelevant to ranking."""
    miles = {level: 0.0 for level in RiskLevel}
    miles[RiskLevel.SEVERE] = severe
    miles[RiskLevel.HIGH] = high
    return RouteRisk(
        distance_miles=1000,
        segments=(),
        miles_by_level=miles,
        no_forecast_miles=0,
        average_risk=average,
        no_travel=no_travel,
    )


def route(route_id: str, duration_s: float = 36_000, **risk) -> RouteCandidate:
    return RouteCandidate(route_id, f"Route {route_id}", make_risk(**risk), duration_s)


def test_fewer_severe_miles_wins_alone():
    ranking = rank_routes([route("A", severe=20), route("B", severe=10)])
    assert ranking.order == ("B", "A")
    assert "fewest Severe miles" in ranking.reason


def test_fewer_high_miles_wins_alone():
    ranking = rank_routes([route("A", high=20), route("B", high=10)])
    assert ranking.order == ("B", "A")
    assert "fewer High miles" in ranking.reason


def test_lower_average_risk_wins_alone():
    ranking = rank_routes([route("A", average=1.2), route("B", average=0.8)])
    assert ranking.order == ("B", "A")
    assert "lower average risk" in ranking.reason


def test_shorter_duration_wins_alone():
    ranking = rank_routes([route("A", duration_s=40_000), route("B", duration_s=36_000)])
    assert ranking.order == ("B", "A")
    assert "faster" in ranking.reason
    assert "10 h 00 min vs 11 h 07 min" in ranking.reason


def test_severe_miles_outrank_everything_after():
    ranking = rank_routes(
        [
            route("A", severe=0.5, high=0, average=0.1, duration_s=1),
            route("B", severe=0, high=500, average=2.5, duration_s=99_999),
        ]
    )
    assert ranking.recommended_id == "B"


def test_high_miles_outrank_average_and_duration():
    ranking = rank_routes(
        [
            route("A", high=5, average=0.1, duration_s=1),
            route("B", high=0, average=2.0, duration_s=99_999),
        ]
    )
    assert ranking.recommended_id == "B"


def test_average_outranks_duration():
    ranking = rank_routes(
        [route("A", average=1.0, duration_s=1), route("B", average=0.9, duration_s=99_999)]
    )
    assert ranking.recommended_id == "B"


def test_miles_are_compared_at_tenth_of_a_mile():
    # 10.01 and 10.04 both round to 10.0, so the High-miles key decides.
    ranking = rank_routes([route("A", severe=10.01, high=5), route("B", severe=10.04, high=1)])
    assert ranking.recommended_id == "B"
    assert "fewer High miles" in ranking.reason


def test_no_travel_route_never_wins():
    ranking = rank_routes(
        [
            route("A", severe=0, high=0, average=0.0, duration_s=1, no_travel=True),
            route("B", severe=900, high=100, average=3.0, duration_s=99_999),
            route("C", severe=950, high=50, average=3.1, duration_s=99_999),
        ]
    )
    assert ranking.recommended_id == "B"
    assert ranking.order[-1] == "A"


def test_reason_names_no_travel_routes_when_that_decides():
    ranking = rank_routes(
        [
            route("A", average=0.0, duration_s=1, no_travel=True),
            route("B", severe=900, average=3.0),
        ]
    )
    assert ranking.recommended_id == "B"
    assert "avoids the No Travel conditions on Route A" in ranking.reason


def test_all_no_travel_still_ranks_and_warns():
    ranking = rank_routes(
        [route("A", severe=50, no_travel=True), route("B", severe=10, no_travel=True)]
    )
    assert ranking.order == ("B", "A")
    assert "travel is not advised" in ranking.reason


def test_full_tie_keeps_input_order():
    ranking = rank_routes([route("A"), route("B"), route("C")])
    assert ranking.order == ("A", "B", "C")
    assert "ties Route B on every criterion" in ranking.reason


def test_unknown_average_ranks_after_known():
    ranking = rank_routes([route("A", average=None), route("B", average=3.9)])
    assert ranking.recommended_id == "B"


def test_single_route():
    ranking = rank_routes([route("A")])
    assert ranking.order == ("A",)
    assert ranking.reason == "Route A is the only route available."


def test_empty_input_rejected():
    with pytest.raises(ValueError):
        rank_routes([])


def test_reason_is_one_sentence():
    ranking = rank_routes([route("A", severe=20), route("B", severe=10)])
    assert ranking.reason.count(". ") == 0
    assert ranking.reason.endswith(".")
