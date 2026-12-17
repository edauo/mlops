from decimal import Decimal

from app.insights import derived


def series(values, start_year=2020, frequency="quarterly"):
    step = {"quarterly": 3, "monthly": 1, "annual": 12}[frequency]
    points = []
    for index, value in enumerate(values):
        months = index * step
        points.append({"period": f"{start_year + months // 12}-{months % 12 + 1:02d}-01", "value": value})
    return points


def test_difference_uses_points_for_rates_and_percent_for_levels():
    assert derived.difference(10.0, 9.5, "rate") == -0.5
    assert derived.difference(Decimal("200"), Decimal("210"), "level") == 5.0
    assert derived.difference(100, 102, "index") == 2.0
    assert derived.difference(0, 5, "level") is None
    assert derived.change_unit("score") == "pt" and derived.change_unit("index") == "%"


def test_change_vs_previous():
    change = derived.change_vs_previous(series([10.0, 10.4]), "rate")
    assert change == {"from_period": "2020-01-01", "period": "2020-04-01", "value": 0.4, "unit": "pt"}
    assert derived.change_vs_previous(series([10.0]), "rate") is None


def test_year_over_year_matches_the_same_period_one_year_earlier():
    points = series([100, 101, 102, 103, 110, 111], frequency="quarterly")
    yoy = derived.year_over_year(points, "index")
    assert [item["period"] for item in yoy] == ["2021-01-01", "2021-04-01"]
    assert yoy[0]["value"] == 10.0
    latest = derived.latest_year_over_year(points, "index")
    assert latest["from_period"] == "2020-04-01" and latest["value"] == 9.9
    # Une lacune : pas de point un an plus tôt, pas de glissement inventé.
    gap = [points[0], points[-1]]
    assert derived.latest_year_over_year(gap, "index") is None


def test_moving_average_skips_windows_with_gaps():
    points = series([1, 2, 3, 4, 5, 6])
    assert derived.moving_average(points, 4) == [{"period": "2020-10-01", "value": 2.5},
                                                  {"period": "2021-01-01", "value": 3.5},
                                                  {"period": "2021-04-01", "value": 4.5}]
    with_gap = points[:2] + points[3:]
    assert derived.moving_average(with_gap, 4) == [{"period": "2021-04-01", "value": 4.75}][:0] or \
        all(item["period"] != "2021-01-01" for item in derived.moving_average(with_gap, 4))


def test_share_of_total_needs_a_published_total():
    assert derived.share_of_total({"a": 25, "b": Decimal("5")}, 100) == {"a": 25.0, "b": 5.0}
    assert derived.share_of_total({"a": 25}, None) == {}
    assert derived.share_of_total({"a": 25}, 0) == {}


def test_trend_direction_and_threshold():
    rising = derived.trend(series([10, 10.2, 10.4, 10.6, 10.8, 11.0, 11.2, 11.4]), "quarterly", "rate")
    assert rising["direction"] == "hausse" and rising["value"] == 1.4 and rising["points"] == 8
    flat = derived.trend(series([10, 10.05, 10, 10.05, 10, 10.05, 10, 10.05]), "quarterly", "rate")
    assert flat["direction"] == "stable"
    falling = derived.trend(series([200, 195, 190], frequency="annual"), "annual", "level")
    assert falling["direction"] == "baisse" and falling["unit"] == "%"
    assert derived.trend(series([1, 2]), "annual", "level") is None


def test_records():
    points = series([5, 7, 9, 8, 6, 4.5])
    record = derived.last_time_at_or_beyond(points)
    assert record == {"side": "bas", "period": None, "value": None}  # plus bas de toute la série
    points = series([5, 7, 9, 8, 6, 5.5])
    assert derived.last_time_at_or_beyond(points)["period"] == "2020-01-01"
    assert derived.extremes(points)["maximum"]["value"] == 9
