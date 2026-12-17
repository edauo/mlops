# Unemployment forecast — exogenous employment-by-branch pilot

Target: national quarterly unemployment rate (HCP, Ensemble | National), 2006Q1–2025Q4 (80 quarters).
Protocol: train 2006–2017, validation 2018–2022, test 2023–2025; one-step-ahead expanding window; scaler fit per training window; alpha chosen on validation only.

```
model               alpha   val_MAE  val_RMSE  test_MAE  test_RMSE  beats_naive(test,/12)
naive               -       0.615    0.805     0.450     0.524      0
seasonal_naive      -       1.210    1.593     0.642     0.839      5
ridge_lags          0.1     0.881    1.159     0.347     0.476      9
ridge_lags_branch   10.0    0.854    1.050     0.409     0.521      8
ridge_lag1_agri     0.1     0.902    1.151     0.427     0.537      6
```

Reference (technical report): Naïve val 0.615 / test 0.45; Ridge (8 lags) val 0.844 / test 0.323.

Standardized coefficients of ridge_lags_branch (full refit):

```
intercept  +10.4000
lag1       +0.3634
lag2       +0.5086
lag3       -0.0019
lag4       +0.1582
agri_t     -0.1446
ind_t      -0.1765
serv_t     +0.2209
agri_tm1   -0.1169
ind_tm1    +0.1163
serv_tm1   +0.1013
d_agri     -0.1044
```

Files: dataset.csv (features per origin), results.json, test_predictions.csv.
