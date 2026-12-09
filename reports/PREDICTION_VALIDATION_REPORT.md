# Cutoff Forecast — Prediction Validation Report

Model `forecast-v3` · training period **2020-21 to 2025-26** · forecasts **2026-27** · series: state-level CAP Round-1 closing percentile (percentile only; ranks are never mixed in).

Validation is rolling-origin: every test year is predicted by a model trained on strictly earlier years.

## Backtest by held-out year (MAE / RMSE in percentile points)

| Test year | Rows | Model MAE | Model RMSE | R² | Last-year baseline MAE |
|---|---|---|---|---|---|
| 2023-24 | 9912 | 9.096 | 13.609 | 0.7614 | 10.364 |
| 2024-25 | 14307 | 10.557 | 15.668 | 0.6057 | 12.804 |
| 2025-26 | 18892 | 9.397 | 14.05 | 0.6934 | 9.858 |

## Most recent held-out year (2025-26)

Overall: {'n': 18892, 'mae': 9.397, 'rmse': 14.05, 'r2': 0.6934}

### By category

| Category | n | MAE | RMSE |
|---|---|---|---|
| TFWS | 1267 | 5.184 | 8.829 |
| EWS | 984 | 15.765 | 20.599 |
| GOPENO | 939 | 10.701 | 15.324 |
| GOPENH | 925 | 9.176 | 13.203 |
| LOPENH | 847 | 8.38 | 12.468 |
| LOPENO | 778 | 10.38 | 14.977 |
| GOBCH | 638 | 9.293 | 13.07 |
| GSCH | 587 | 11.712 | 15.448 |
| GOBCO | 581 | 9.367 | 14.15 |
| LOBCH | 569 | 7.749 | 11.41 |
| DEFOPENS | 536 | 12.001 | 17.59 |
| LSCH | 493 | 11.377 | 15.854 |
| GSCO | 479 | 10.087 | 14.196 |
| GOPENS | 431 | 4.212 | 7.473 |
| LOPENS | 423 | 4.543 | 7.468 |
| GSEBCH | 394 | 10.123 | 15.063 |
| GNT2H | 378 | 11.041 | 16.173 |
| LOBCO | 347 | 7.204 | 11.376 |
| LSEBCH | 312 | 9.32 | 13.345 |
| GVJH | 307 | 14.56 | 19.335 |
| GNT1H | 305 | 10.492 | 14.303 |
| GSEBCO | 295 | 8.369 | 13.03 |
| GOBCS | 277 | 4.941 | 8.607 |
| GSCS | 275 | 5.6 | 9.413 |
| LOBCS | 269 | 4.393 | 7.503 |
| LSCS | 262 | 5.978 | 10.072 |
| GNT2S | 243 | 5.145 | 8.136 |
| GSEBCS | 242 | 10.903 | 14.478 |
| LSCO | 239 | 10.092 | 14.631 |
| MI | 236 | 14.651 | 19.09 |
| LSEBCS | 228 | 9.478 | 12.329 |
| GNT1S | 227 | 6.091 | 9.698 |
| DEFOBCS | 222 | 8.742 | 12.705 |
| GVJS | 221 | 5.95 | 10.242 |
| GNT3H | 217 | 10.642 | 15.564 |
| GNT3S | 185 | 5.771 | 9.379 |
| GSTS | 182 | 12.053 | 17.071 |
| LNT2S | 171 | 5.493 | 9.34 |
| GNT2O | 159 | 9.178 | 13.631 |
| GSTH | 151 | 16.721 | 21.074 |
| LVJS | 151 | 8.064 | 12.201 |
| LSTS | 142 | 13.606 | 18.73 |
| LNT2H | 139 | 8.444 | 12.792 |
| GVJO | 125 | 8.954 | 13.063 |
| LNT1S | 123 | 6.297 | 10.28 |
| GNT1O | 114 | 8.052 | 12.228 |
| DEFROBCS | 112 | 10.151 | 14.654 |
| LSEBCO | 111 | 7.707 | 12.475 |
| PWDOPENS | 104 | 14.356 | 20.298 |
| LNT3S | 86 | 5.523 | 8.827 |
| GSTO | 83 | 15.68 | 19.238 |
| LNT1H | 80 | 12.983 | 18.757 |
| LVJH | 79 | 12.522 | 16.55 |
| LSTH | 74 | 16.582 | 19.903 |
| DEFSEBCS | 69 | 8.423 | 12.971 |
| GNT3O | 69 | 7.654 | 11.359 |
| DEFSCS | 59 | 12.482 | 15.914 |
| LNT3H | 48 | 8.704 | 13.217 |
| PWDOBCS | 47 | 13.787 | 18.482 |
| PWDOPENH | 40 | 15.282 | 19.929 |
| LNT2O | 31 | 8.708 | 13.022 |
| ORPHAN | 27 | 15.249 | 20.968 |
| PWDROBC | 26 | 17.896 | 21.843 |
| DEFRSEBC | 24 | 10.801 | 13.369 |
| LVJO | 21 | 12.493 | 18.847 |
| LNT1O | 15 | 7.77 | 10.557 |
| LSTO | 12 | 29.457 | 33.838 |
| PWDSCS | 12 | 9.813 | 14.634 |
| DEFRNT2S | 11 | 5.698 | 7.954 |
| LNT3O | 10 | 9.741 | 12.097 |
| PWDSEBCS | 8 | 16.611 | 23.418 |

### By branch (top 25 by volume)

| Branch | n | MAE | RMSE |
|---|---|---|---|
| computer | 5291 | 8.442 | 13.53 |
| electronics telecommunication | 2629 | 7.758 | 12.575 |
| information | 1896 | 6.625 | 11.643 |
| mechanical | 1543 | 13.152 | 16.918 |
| civil | 1510 | 14.082 | 17.704 |
| artificial intelligence data science | 1433 | 7.228 | 11.825 |
| electrical | 1367 | 9.993 | 13.758 |
| artificial intelligence machine learning | 299 | 8.386 | 12.34 |
| chemical | 278 | 11.838 | 15.578 |
| electronics computer | 265 | 9.437 | 13.705 |
| electronics | 158 | 8.157 | 12.065 |
| automation robotics | 149 | 7.772 | 12.228 |
| electronics computer science | 114 | 8.307 | 12.808 |
| computer science design | 112 | 7.859 | 13.357 |
| food | 105 | 11.659 | 15.289 |
| computer science internet of things cyber security including block chain | 103 | 7.299 | 11.85 |
| electronics communication | 81 | 12.22 | 16.056 |
| instrumentation control | 78 | 6.34 | 9.392 |
| electrical electronics power | 77 | 9.363 | 14.139 |
| instrumentation | 77 | 12.91 | 15.42 |
| mechatronics | 75 | 12.528 | 16.045 |
| robotics automation | 71 | 6.719 | 10.104 |
| bio | 62 | 11.444 | 15.713 |
| bio medical | 46 | 11.893 | 15.006 |
| textile | 43 | 8.259 | 11.448 |

### Worst institutes (top 15 by MAE, n>=5)

| Institute | n | MAE |
|---|---|---|
| 06217 | 6 | 29.883 |
| 03440 | 12 | 25.962 |
| 02666 | 30 | 25.847 |
| 05409 | 18 | 25.609 |
| 16121 | 21 | 25.512 |
| 06269 | 8 | 23.168 |
| 05497 | 16 | 22.155 |
| 06313 | 13 | 22.142 |
| 04175 | 37 | 21.656 |
| 04302 | 9 | 21.498 |
| 02637 | 13 | 21.472 |
| 05164 | 26 | 21.258 |
| 03219 | 27 | 21.24 |
| 04143 | 23 | 21.211 |
| 05380 | 44 | 20.957 |

## Error by predicted-percentile band (all backtest years)

| Band | n | Model MAE | Last-year baseline MAE |
|---|---|---|---|
| [0.0, 40.0) | 7454 | 16.393 | 19.746 |
| [40.0, 60.0) | 9435 | 15.653 | 18.333 |
| [60.0, 70.0) | 5621 | 11.267 | 11.979 |
| [70.0, 80.0) | 6650 | 6.99 | 7.189 |
| [80.0, 90.0) | 7681 | 3.737 | 3.732 |
| [90.0, 95.0) | 3489 | 1.971 | 1.765 |
| [95.0, 100.01) | 2440 | 1.187 | 0.802 |

## Coverage & abstention

* Predictions served: 24.3%; abstention: 75.7%; MAE on served rows: 2.485.
* Abstains when: fewer than 2 years of history, last data older than the most recent cycle, the predicted-percentile band's backtest MAE > 5.0 points, or year-to-year volatility > 8.0.

## Limitations

* Predictions are statistical estimates, **not official CAP cutoffs**.
* Percentile series only; rank-based students are not classified by this model.
* Year-to-year policy changes (seat matrix, new colleges) are not modelled; new programmes have no history and abstain.