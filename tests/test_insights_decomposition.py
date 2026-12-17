import math

import pytest

from app.insights import decomposition


def quarterly(values, start_year=2010):
    return [{"period": f"{start_year + i // 4}-{3 * (i % 4) + 1:02d}-01", "value": v} for i, v in enumerate(values)]


def seasonal_series(n=40, shock_at=None, shock=0.0):
    # Tendance douce + saison trimestrielle marquée + petit bruit déterministe.
    values = [10 + 0.05 * i + (0.8, -0.3, -0.6, 0.1)[i % 4] + 0.05 * math.sin(i * 1.7) for i in range(n)]
    if shock_at is not None:
        values[shock_at] += shock
    return [round(v, 2) for v in values]


def test_stl_separates_trend_and_season():
    pytest.importorskip("statsmodels")
    result = decomposition.decompose(quarterly(seasonal_series()), "quarterly")
    assert result["method"] == "stl" and result["period"] == 4
    components = result["components"]
    assert len(components) == 40
    for c in components:
        assert c["trend"] + c["seasonal"] + c["resid"] == pytest.approx(c["value"], abs=1e-3)
    # La saisonnalité retrouvée suit le motif injecté (T1 haut, T3 bas).
    q1 = [c["seasonal"] for c in components[:12:4]]
    q3 = [c["seasonal"] for c in components[2:12:4]]
    assert min(q1) > max(q3)


def test_clean_seasonal_series_has_no_anomaly():
    pytest.importorskip("statsmodels")
    assert decomposition.anomalies(quarterly(seasonal_series()), "quarterly") == []


def test_isolated_shock_is_flagged_with_expected_value():
    pytest.importorskip("statsmodels")
    points = quarterly(seasonal_series(shock_at=25, shock=4.0))
    found = decomposition.anomalies(points, "quarterly")
    assert [a["period"] for a in found] == [points[25]["period"]]
    shock = found[0]
    assert shock["side"] == "au-dessus" and shock["value"] == points[25]["value"]
    assert shock["gap"] == pytest.approx(shock["value"] - shock["expected"], abs=0.01)
    assert shock["method"] == "stl"


def test_annual_or_irregular_series_fall_back_and_are_never_flagged():
    annual = [{"period": f"{2000 + i}-01-01", "value": v} for i, v in enumerate([1, 2, 3, 50, 5, 6, 7, 8, 9])]
    result = decomposition.decompose(annual, "annual")
    assert result["method"] == "moyenne mobile"
    assert decomposition.anomalies(annual, "annual") == []
    gappy = quarterly(seasonal_series())
    del gappy[10]
    assert decomposition.decompose(gappy, "quarterly")["method"] == "moyenne mobile"
    assert decomposition.anomalies(gappy, "quarterly") == []


def test_short_series_are_not_analysed():
    assert decomposition.decompose(quarterly([1, 2]), "quarterly") is None
    assert decomposition.anomalies(quarterly([1, 2, 3, 4, 5]), "quarterly") == []
    assert decomposition.underlying_trend(quarterly([1, 2]), "quarterly") is None


def test_underlying_trend_ignores_the_season():
    pytest.importorskip("statsmodels")
    trend = decomposition.underlying_trend(quarterly(seasonal_series()), "quarterly")
    # Tendance injectée : +0,05 par trimestre, soit +0,2 sur un an, quelle que soit la saison.
    assert trend["change"] == pytest.approx(0.2, abs=0.08)
    assert trend["from_period"] == "2018-10-01" and trend["period"] == "2019-10-01"


def test_robust_scores_and_noise_floor():
    assert decomposition.robust_scores([]) == []
    assert decomposition.robust_scores([1.0, 1.0, 1.0]) == [0.0, 0.0, 0.0]
    scores = decomposition.robust_scores([0.0, 0.1, -0.1, 0.0, 5.0])
    assert scores[-1] > 3.5 and abs(scores[0]) < 1
    # Un plancher élevé neutralise l'écart.
    assert decomposition.robust_scores([0.0, 0.1, -0.1, 0.0, 5.0], floor=10.0)[-1] < 1
    assert decomposition.noise_floor([1, 2, 4, 5]) == 0.5


def test_missing_statsmodels_falls_back(monkeypatch):
    monkeypatch.setattr(decomposition, "_stl", lambda values, period: None)
    result = decomposition.decompose(quarterly(seasonal_series()), "quarterly")
    assert result["method"] == "moyenne mobile"
    assert decomposition.anomalies(quarterly(seasonal_series(shock_at=25, shock=4.0)), "quarterly") == []
