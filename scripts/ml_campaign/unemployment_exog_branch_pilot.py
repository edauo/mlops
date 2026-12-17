"""Pilot: do lagged employment-by-branch shares improve the 1-step national unemployment forecast?

Read-only on Gold (CSV snapshot). Writes only under reports/ml/unemployment/exog_branch/.
Protocol: train 2006-2017, validation 2018-2022, test 2023-2025; one-step-ahead expanding window;
scaler fit on the training window at each origin; Ridge alpha chosen on validation MAE only.
"""
import csv
import json
import sys
from pathlib import Path

import numpy as np
from sklearn.linear_model import Ridge
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parents[2]
BUILD = ROOT / "data/mlops/gold_snapshot/build"
OUT = ROOT / "reports/ml/unemployment/exog_branch"

TARGET_IND = "HCP_Chomage:Taux de chômage selon les tranches d'âge et le milieu (Trimestriel)"
TARGET_CAT = "Ensemble | National"
BRANCH_IND = "HCP_Chomage:Taux d'emploi par branche d'activité de la population active occupée (Trimestriel)"
BRANCH_CATS = {
    "agri": "Agriculture, forêt et pêche | National",
    "ind": "Industrie (y compris bâtiment) | National",
    "serv": "Services | National",
}
ALPHAS = [0.1, 1.0, 10.0, 100.0]
EXPECTED = [f"{y}-{m:02d}-01" for y in range(2006, 2026) for m in (1, 4, 7, 10)]
VAL_ORIGINS = range(48, 68)   # predict y[48..67] = 2018Q1..2022Q4
TEST_ORIGINS = range(68, 80)  # predict y[68..79] = 2023Q1..2025Q4
REFERENCE = {"naive": {"val_mae": 0.615, "test_mae": 0.450}, "ridge_lags8_report": {"val_mae": 0.844, "test_mae": 0.323}}


def read_dim(name, key):
    with (BUILD / f"{name}.csv").open(encoding="utf-8-sig", newline="") as f:
        return {r[key]: r for r in csv.DictReader(f)}


def load_series():
    periods = read_dim("dim_period", "period_key")
    cats = read_dim("dim_category", "category_key")
    inds = read_dim("dim_indicator", "indicator_key")
    assert TARGET_IND in inds and BRANCH_IND in inds, "indicator keys not found in dim_indicator"
    wanted = {(TARGET_IND, TARGET_CAT): "y", **{(BRANCH_IND, lab): k for k, lab in BRANCH_CATS.items()}}
    series = {v: {} for v in wanted.values()}
    sources = {v: set() for v in wanted.values()}
    csv.field_size_limit(min(sys.maxsize, 2**31 - 1))
    with (BUILD / "fact_observation.csv").open(encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            if r["domain"] != "HCP_Chomage" or r["indicator_key"] not in (TARGET_IND, BRANCH_IND):
                continue
            p = periods[r["period_key"]]
            if p["frequency"] != "quarterly":
                continue
            label = cats.get(r["category_key"], {}).get("label", "")
            name = wanted.get((r["indicator_key"], label))
            if name is None:
                continue
            d = p["starts_on"]
            assert d not in series[name], f"duplicate observation {name} {d}"
            series[name][d] = float(r["value"])
            sources[name].add(r["source_key"])
    for name, s in series.items():
        assert sorted(s) == EXPECTED, f"{name}: expected 80 consecutive quarters 2006Q1..2025Q4, got {len(s)}"
    return {k: np.array([s[d] for d in EXPECTED]) for k, s in series.items()}, {k: sorted(v) for k, v in sources.items()}


FEATURE_SETS = {
    "ridge_lags": ["lag1", "lag2", "lag3", "lag4"],
    "ridge_lags_branch": ["lag1", "lag2", "lag3", "lag4",
                          "agri_t", "ind_t", "serv_t", "agri_tm1", "ind_tm1", "serv_tm1", "d_agri"],
    "ridge_lag1_agri": ["lag1", "agri_t", "agri_tm1", "d_agri"],
}


def build_rows(s):
    """Row for origin t (t>=3): features known at t, target y_{t+1} (None for t=79)."""
    y = s["y"]
    rows = []
    for t in range(3, 80):
        rows.append(dict(
            origin=EXPECTED[t], target_period=EXPECTED[t + 1] if t + 1 < 80 else "", t=t,
            lag1=y[t], lag2=y[t - 1], lag3=y[t - 2], lag4=y[t - 3],
            agri_t=s["agri"][t], ind_t=s["ind"][t], serv_t=s["serv"][t],
            agri_tm1=s["agri"][t - 1], ind_tm1=s["ind"][t - 1], serv_tm1=s["serv"][t - 1],
            d_agri=s["agri"][t] - s["agri"][t - 1],
            y_next=y[t + 1] if t + 1 < 80 else None,
        ))
    return rows


def ridge_predict(rows, feats, alpha, o):
    """Predict y[o] from origin row t=o-1, trained on rows with target index < o."""
    train = [r for r in rows if r["t"] + 1 < o]
    X = np.array([[r[f] for f in feats] for r in train]); Y = np.array([r["y_next"] for r in train])
    sc = StandardScaler().fit(X)
    m = Ridge(alpha=alpha).fit(sc.transform(X), Y)
    x0 = np.array([[rows[o - 1 - 3][f] for f in feats]])
    return float(m.predict(sc.transform(x0))[0]), m, sc


def score(actual, pred):
    e = np.asarray(actual) - np.asarray(pred)
    return dict(mae=float(np.mean(np.abs(e))), rmse=float(np.sqrt(np.mean(e ** 2))))


def main():
    s, sources = load_series()
    y = s["y"]
    rows = build_rows(s)
    OUT.mkdir(parents=True, exist_ok=True)
    with (OUT / "dataset.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)

    results, preds = {}, []

    def record(name, val_pred, test_pred, extra=None):
        v = score(y[list(VAL_ORIGINS)], val_pred); te = score(y[list(TEST_ORIGINS)], test_pred)
        results[name] = dict(validation=v, test=te, **(extra or {}))
        for o, p in zip(TEST_ORIGINS, test_pred):
            preds.append(dict(model=name, period=EXPECTED[o], actual=float(y[o]), prediction=p, residual=float(y[o] - p)))

    record("naive", [y[o - 1] for o in VAL_ORIGINS], [float(y[o - 1]) for o in TEST_ORIGINS])
    record("seasonal_naive", [y[o - 4] for o in VAL_ORIGINS], [float(y[o - 4]) for o in TEST_ORIGINS])

    for name, feats in FEATURE_SETS.items():
        grid = {}
        for a in ALPHAS:
            vp = [ridge_predict(rows, feats, a, o)[0] for o in VAL_ORIGINS]
            grid[a] = (score(y[list(VAL_ORIGINS)], vp)["mae"], vp)
        best = min(ALPHAS, key=lambda a: grid[a][0])
        tp = [ridge_predict(rows, feats, best, o)[0] for o in TEST_ORIGINS]
        # final model refit on all data available at the last test origin (targets up to 2025Q4)
        train = [r for r in rows if r["y_next"] is not None]
        X = np.array([[r[f] for f in feats] for r in train]); Y = np.array([r["y_next"] for r in train])
        sc = StandardScaler().fit(X); m = Ridge(alpha=best).fit(sc.transform(X), Y)
        coefs = dict(intercept=float(m.intercept_), **{f: float(c) for f, c in zip(feats, m.coef_)})
        record(name, grid[best][1], tp, dict(
            features=feats, alpha=best, val_mae_by_alpha={str(a): grid[a][0] for a in ALPHAS},
            coefficients_standardized_full_refit=coefs))

    # paired test comparison vs naive and ridge_lags
    err = {k: np.abs(np.array([p["residual"] for p in preds if p["model"] == k])) for k in results}
    paired = {k: dict(test_points_better_than_naive=int(np.sum(err[k] < err["naive"])),
                      test_points_better_than_ridge_lags=int(np.sum(err[k] < err["ridge_lags"])))
              for k in results}

    out = dict(
        question="Do lagged employment-by-branch shares improve the 1-step-ahead national unemployment forecast?",
        source="Gold CSV snapshot data/mlops/gold_snapshot/build (read-only)",
        target=dict(indicator=TARGET_IND, category=TARGET_CAT, sources=sources["y"]),
        exogenous={k: dict(indicator=BRANCH_IND, category=BRANCH_CATS[k], sources=sources[k]) for k in BRANCH_CATS},
        protocol=dict(train="2006Q1-2017Q4", validation="2018Q1-2022Q4 (20 origins)", test="2023Q1-2025Q4 (12 origins)",
                      scheme="one-step-ahead expanding window; StandardScaler fit on training window per origin; "
                             "alpha in %s chosen on validation MAE; test diagnostic only" % ALPHAS,
                      leakage="features at origin t use only quarters <= t; branch shares published with y_t"),
        reference_report=REFERENCE,
        results=results, paired_test=paired,
        notes=["Report Ridge used 8 own lags, unscaled, alpha in [0.1,1,10]; this pilot uses 4 lags + scaling, so "
               "ridge_lags is not an exact replication of the report's Ridge."],
    )
    (OUT / "results.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    with (OUT / "test_predictions.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(preds[0])); w.writeheader(); w.writerows(preds)

    lines = ["model               alpha   val_MAE  val_RMSE  test_MAE  test_RMSE  beats_naive(test,/12)"]
    for k, r in results.items():
        lines.append(f"{k:<19} {str(r.get('alpha', '-')):<7} {r['validation']['mae']:.3f}    {r['validation']['rmse']:.3f}     "
                     f"{r['test']['mae']:.3f}     {r['test']['rmse']:.3f}      {paired[k]['test_points_better_than_naive']}")
    table = "\n".join(lines)
    c = results["ridge_lags_branch"]["coefficients_standardized_full_refit"]
    md = ["# Unemployment forecast — exogenous employment-by-branch pilot", "",
          "Target: national quarterly unemployment rate (HCP, Ensemble | National), 2006Q1–2025Q4 (80 quarters).",
          "Protocol: train 2006–2017, validation 2018–2022, test 2023–2025; one-step-ahead expanding window; "
          "scaler fit per training window; alpha chosen on validation only.", "",
          "```", table, "```", "",
          f"Reference (technical report): Naïve val {REFERENCE['naive']['val_mae']} / test {REFERENCE['naive']['test_mae']}; "
          f"Ridge (8 lags) val {REFERENCE['ridge_lags8_report']['val_mae']} / test {REFERENCE['ridge_lags8_report']['test_mae']}.", "",
          "Standardized coefficients of ridge_lags_branch (full refit):", "",
          "```", "\n".join(f"{k:<10} {v:+.4f}" for k, v in c.items()), "```", "",
          "Files: dataset.csv (features per origin), results.json, test_predictions.csv."]
    (OUT / "results.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(table)
    print(json.dumps(c, indent=2))


if __name__ == "__main__":
    main()
