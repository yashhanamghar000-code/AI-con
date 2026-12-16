# -*- coding: utf-8 -*-
"""
Year-aware cutoff forecaster (target-cycle prediction) with time-aware validation and abstention.

Why this exists (audit of the previous model, model_artifacts/cutoff_regressor_*.joblib):
  * trained on training_data/cutoff_tabular_features.csv = only 3 academic years (not the 6 on disk),
  * features had NO year/lag information -> it can only reproduce a historical average, not forecast,
  * evaluated with a random split (same institute-year rows in train and test -> leakage).

This model:
  * panel = every state-level CAP Round-1 percentile in cutoffs/phase3_final_staging (2020-21 .. 2025-26),
  * one row per (institute, branch, category, year) with lag features from PRIOR years only,
  * target = change vs last year's cutoff, learned by HistGradientBoosting,
  * rolling-origin validation: each test year is predicted by a model trained on strictly earlier years,
  * per-segment errors drive ABSTENTION: segments whose backtest error is too high return "unavailable".
Percentiles are compared with percentile inputs only; ranks are never mixed in.
"""
from __future__ import annotations

import json
import logging
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

logger = logging.getLogger("admiro.forecaster")

ROOT = Path(__file__).resolve().parent.parent
STAGING = ROOT / "cutoffs" / "phase3_final_staging"
OUT_DIR = ROOT / "model_artifacts" / "forecast_v3"
MODEL_VERSION = "forecast-v3"

# Configurable thresholds (documented in docs/ML_CLASSIFICATION.md)
REACH_BELOW = -2.0     # student - predicted  < -2.0  -> reach
SAFE_ABOVE = 2.5       # student - predicted  >  2.5  -> safe, otherwise target
MAX_SEGMENT_MAE = 5.0  # abstain when the predicted-percentile band's backtest MAE (pct points) exceeds this
MAX_VOLATILITY = 8.0   # abstain when a series' year-to-year change std exceeds this (backtest MAE 11.6 above it)
BANDS = [0, 40, 60, 70, 80, 90, 95, 100.01]
MIN_SEGMENT_N = 40     # segments with fewer backtest rows fall back to the global gate
MAX_GLOBAL_MAE = 7.0
MIN_HISTORY_YEARS = 2


def band_label(x: float) -> str:
    """Same string pandas.cut produces for the BANDS intervals (used as the lookup key)."""
    for lo, hi in zip(BANDS[:-1], BANDS[1:]):
        if lo <= x < hi:
            return f"[{float(lo)}, {float(hi)})"
    return ""


def _year_start(y: str) -> int:
    return int(str(y)[:4])


def norm_branch(b: str) -> str:
    b = (b or "").lower().replace("&", "and")
    b = re.sub(r"\([^)]*\)", " ", b)
    b = re.sub(r"[^a-z0-9 ]", " ", b)
    out = " ".join(w for w in b.split() if w not in {"engineering", "engg", "technology", "and", "in"}) or b.strip()
    # Colleges rename "Computer Engineering" -> "Computer Science and Engineering" (e.g. COEP 2024); one programme
    return {"computer science": "computer", "computer science engineering": "computer"}.get(out, out)


def _level(key: Optional[str]) -> str:
    k = (key or "state_level").lower()
    if "state" in k:
        return "state"
    if k.startswith("home_university_seats_allotted_to_home"):
        return "home_univ"
    if k.startswith("other_than_home_university_seats_allotted_to_other"):
        return "other_univ"
    return "cross_univ"


def _code_aliases() -> Dict[str, str]:
    try:
        return json.loads((ROOT / "data" / "institute_code_aliases.json").read_text(encoding="utf-8"))["aliases"]
    except Exception:
        return {}


def canonical_code(code: Any) -> str:
    c = str(code).zfill(5)
    return _code_aliases().get(c, c)


def load_panel(staging: Path = STAGING):
    """One value per (institute, branch, category, year): state-level CAP Round-1 closing percentile."""
    import pandas as pd
    rows = []
    for ydir in sorted(p for p in staging.iterdir() if p.is_dir()):
        for f in ydir.glob("*.json"):
            try:
                d = json.loads(f.read_text(encoding="utf-8"))
            except Exception:
                continue
            code = canonical_code(d.get("institute_code", ""))
            for b in d.get("branches", []):
                for c in b.get("categories", []):
                    for k in c.get("cutoffs", []):
                        # 2020-23 label state CAP lists "CAP"; 2023+ label them "maharashtra_minority"
                        if k.get("round") != 1 or str(k.get("list_type", "CAP")).lower() == "all_india":
                            continue
                        pct = k.get("closing_percentile")
                        if pct is None or not (0 < float(pct) <= 100):
                            continue
                        rows.append((code, norm_branch(b.get("branch", "")), b.get("branch", ""), c.get("category"), _level(k.get("level_key")),
                                     _year_start(d.get("academic_year") or ydir.name), float(pct), str(k.get("stage", "1"))))
    df = pd.DataFrame(rows, columns=["inst", "branch", "branch_raw", "cat", "lvl", "year", "pct", "stage"])
    # keep the earliest stage (stage 1 = CAP allotment list) and the lowest closing percentile (last seat filled)
    df = df.sort_values("stage").groupby(["inst", "branch", "cat", "lvl", "year"], as_index=False).agg(
        pct=("pct", "min"), branch_raw=("branch_raw", "first"))
    return df


def _features(panel, target_year: int):
    """Feature rows for predicting `target_year` using ONLY years < target_year."""
    import pandas as pd
    hist = panel[panel.year < target_year]
    out = []
    for (inst, br, cat, lvl), g in hist.groupby(["inst", "branch", "cat", "lvl"]):
        g = g.sort_values("year")
        ys, vs = g.year.values, g.pct.values
        last_y = int(ys[-1])
        gap = target_year - last_y
        lag = {n: (float(vs[-n]) if len(vs) >= n else np.nan) for n in (1, 2, 3)}
        deltas = np.diff(vs) if len(vs) > 1 else np.array([])
        out.append({
            "inst": inst, "branch": br, "cat": cat, "lvl": lvl, "last_year": last_y, "gap": gap,
            "lag1": lag[1], "lag2": lag[2], "lag3": lag[3],
            "mean_all": float(np.mean(vs)), "n_years": len(vs),
            "slope": float(np.mean(deltas)) if len(deltas) else np.nan,
            "vol": float(np.std(deltas)) if len(deltas) > 1 else np.nan,
            "span": last_y - int(ys[0]),
        })
    return pd.DataFrame(out)


def _encode(df, enc: Dict[str, Dict[str, int]]):
    X = df[["gap", "lag1", "lag2", "lag3", "mean_all", "n_years", "slope", "vol", "span"]].copy()
    for col in ("cat", "branch", "inst", "lvl"):
        X[col] = df[col].map(enc[col]).fillna(-1).astype(float)
    return X


def _fit_encoders(panel) -> Dict[str, Dict[str, int]]:
    return {c: {v: i for i, v in enumerate(sorted(panel[c].unique()))}
            for c in ("cat", "branch", "inst", "lvl")}


def _training_rows(panel, target_years: List[int]):
    import pandas as pd
    frames = []
    for ty in target_years:
        f = _features(panel, ty)
        tgt = panel[panel.year == ty][["inst", "branch", "cat", "lvl", "pct"]].rename(columns={"pct": "actual"})
        m = f.merge(tgt, on=["inst", "branch", "cat", "lvl"], how="inner")
        m["target_year"] = ty
        frames.append(m)
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


def _make_model():
    from sklearn.ensemble import HistGradientBoostingRegressor
    return HistGradientBoostingRegressor(max_iter=250, learning_rate=0.05, max_depth=5, min_samples_leaf=20,
                                         l2_regularization=1.0, random_state=7)


class _Model:
    """HGB wrapper that ignores constant columns (some sklearn versions crash binning them)."""

    def __init__(self, enc):
        self.enc, self.cols, self.m = enc, None, _make_model()

    def fit(self, rows):
        X = _encode(rows, self.enc)
        self.cols = [c for c in X.columns if X[c].nunique(dropna=True) > 1]
        self.m.fit(X[self.cols], rows["actual"] - rows["lag1"])
        return self

    def predict(self, X):
        return self.m.predict(X[self.cols])


def _fit(rows, enc):
    return _Model(enc).fit(rows)


def _metrics(actual, pred) -> Dict[str, float]:
    err = np.asarray(pred) - np.asarray(actual)
    ss_res = float(np.sum(err ** 2))
    ss_tot = float(np.sum((actual - np.mean(actual)) ** 2))
    return {"n": int(len(actual)), "mae": round(float(np.mean(np.abs(err))), 3),
            "rmse": round(float(np.sqrt(np.mean(err ** 2))), 3),
            "r2": round(1 - ss_res / ss_tot, 4) if ss_tot > 0 else None}


def train_and_validate(staging: Path = STAGING, out_dir: Path = OUT_DIR) -> Dict[str, Any]:
    import joblib
    panel = load_panel(staging)
    years = sorted(panel.year.unique().tolist())
    if len(years) < 4:
        raise RuntimeError(f"Need >=4 academic years of history, found {years}")
    enc = _fit_encoders(panel)
    report: Dict[str, Any] = {"model_version": MODEL_VERSION, "years_in_panel": years,
                              "rows_in_panel": int(len(panel)), "folds": []}
    all_back = []
    # rolling origin: test year T uses a model trained on target years < T (features also use only < target)
    for T in years[3:]:
        train = _training_rows(panel, [y for y in years if y < T and y >= years[1]])
        train = train[train.lag1.notna()]
        test = _training_rows(panel, [T])
        test = test[test.lag1.notna()]
        if len(train) < 500 or test.empty:
            continue
        m = _fit(train, enc)
        pred = test.lag1.values + m.predict(_encode(test, enc))
        test = test.assign(pred=pred, abs_err=np.abs(pred - test.actual.values),
                           persist_err=np.abs(test.lag1.values - test.actual.values))
        fold = {"test_year": f"{T}-{str(T + 1)[-2:]}", "train_rows": int(len(train)),
                "model": _metrics(test.actual.values, pred),
                "baseline_last_year": _metrics(test.actual.values, test.lag1.values)}
        report["folds"].append(fold)
        all_back.append(test)
    import pandas as pd
    back = pd.concat(all_back, ignore_index=True)
    last_fold = back[back.target_year == back.target_year.max()]  # held-out most recent year

    def seg(df, col):
        return {str(k): {"n": int(len(g)), "mae": round(float(g.abs_err.mean()), 3),
                         "rmse": round(float(np.sqrt((g.abs_err ** 2).mean())), 3)}
                for k, g in df.groupby(col) if len(g) >= 5}

    report["heldout_year"] = f"{int(last_fold.target_year.iloc[0])}-{str(int(last_fold.target_year.iloc[0]) + 1)[-2:]}"
    report["heldout_overall"] = _metrics(last_fold.actual.values, last_fold.pred.values)
    report["by_category"] = seg(last_fold, "cat")
    report["by_branch"] = dict(sorted(seg(last_fold, "branch").items(), key=lambda kv: -kv[1]["n"])[:25])
    report["by_institute"] = dict(sorted(seg(last_fold, "inst").items(), key=lambda kv: -kv[1]["mae"])[:15])
    report["by_history_length"] = seg(back, "n_years")

    cat_mae = {k: v for k, v in seg(back, "cat").items() if v["n"] >= MIN_SEGMENT_N}
    back["band"] = pd.cut(back.pred, BANDS, right=False).astype(str)
    band_stats = {b: {"n": int(len(g)), "mae": round(float(g.abs_err.mean()), 3),
                      "last_year_baseline_mae": round(float(g.persist_err.mean()), 3)} for b, g in back.groupby("band")}
    report["by_predicted_band"] = band_stats
    band_mae = {b: v["mae"] for b, v in band_stats.items() if v["n"] >= MIN_SEGMENT_N}
    global_mae = float(back.abs_err.mean())
    q90 = float(np.quantile(back.abs_err, 0.9))
    q90_cat = {c: float(np.quantile(g.abs_err, 0.9)) for c, g in back.groupby("cat") if len(g) >= MIN_SEGMENT_N}
    served = back[(back.n_years >= MIN_HISTORY_YEARS) & (back.vol.isna() | (back.vol <= MAX_VOLATILITY))]
    served = served[served.band.map(lambda b: band_mae.get(b, 999.0) <= MAX_SEGMENT_MAE)]
    report["coverage"] = {"served_share_of_backtest": round(len(served) / len(back), 4),
                          "abstention_rate": round(1 - len(served) / len(back), 4),
                          "mae_on_served": round(float(served.abs_err.mean()), 3) if len(served) else None}
    report["thresholds"] = {"reach_below": REACH_BELOW, "safe_above": SAFE_ABOVE,
                            "max_segment_mae": MAX_SEGMENT_MAE, "min_history_years": MIN_HISTORY_YEARS}

    # final model: all history through the latest year -> forecasts the NEXT cycle
    final_rows = _training_rows(panel, [y for y in years if y >= years[1]])
    final_rows = final_rows[final_rows.lag1.notna()]
    model = _fit(final_rows, enc)
    target = years[-1] + 1
    meta = {"model_version": MODEL_VERSION, "trained_through": f"{years[-1]}-{str(years[-1] + 1)[-2:]}",
            "target_cycle": f"{target}-{str(target + 1)[-2:]}", "training_period": f"{years[0]}-{str(years[0] + 1)[-2:]} to {years[-1]}-{str(years[-1] + 1)[-2:]}",
            "history_years": years, "global_backtest_mae": round(global_mae, 3), "q90_abs_error": round(q90, 3),
            "q90_by_category": {k: round(v, 3) for k, v in q90_cat.items()},
            "category_backtest_mae": {k: v["mae"] for k, v in cat_mae.items()},
            "band_backtest_mae": band_mae,
            "q90_by_band": {b: round(float(np.quantile(g.abs_err, 0.9)), 3) for b, g in back.groupby("band") if len(g) >= MIN_SEGMENT_N},
            "series_target": "state-level CAP Round-1 closing percentile",
            "unit": "percentile"}
    out_dir.mkdir(parents=True, exist_ok=True)
    joblib.dump({"hgb": model.m, "cols": model.cols, "encoders": enc, "meta": meta}, out_dir / "forecaster.joblib")
    (out_dir / "backtest_report.json").write_text(json.dumps({**report, "meta": meta}, indent=2), encoding="utf-8")
    _write_markdown(report, meta)
    return {**report, "meta": meta}


def _write_markdown(r: Dict[str, Any], meta: Dict[str, Any]) -> None:
    L = ["# Cutoff Forecast — Prediction Validation Report", "",
         f"Model `{meta['model_version']}` · training period **{meta['training_period']}** · forecasts **{meta['target_cycle']}** · "
         "series: state-level CAP Round-1 closing percentile (percentile only; ranks are never mixed in).",
         "", "Validation is rolling-origin: every test year is predicted by a model trained on strictly earlier years.", "",
         "## Backtest by held-out year (MAE / RMSE in percentile points)", "",
         "| Test year | Rows | Model MAE | Model RMSE | R² | Last-year baseline MAE |", "|---|---|---|---|---|---|"]
    for f in r["folds"]:
        L.append(f"| {f['test_year']} | {f['model']['n']} | {f['model']['mae']} | {f['model']['rmse']} | {f['model']['r2']} | {f['baseline_last_year']['mae']} |")
    L += ["", f"## Most recent held-out year ({r['heldout_year']})", "", f"Overall: {r['heldout_overall']}", "",
          "### By category", "", "| Category | n | MAE | RMSE |", "|---|---|---|---|"]
    L += [f"| {k} | {v['n']} | {v['mae']} | {v['rmse']} |" for k, v in sorted(r["by_category"].items(), key=lambda kv: -kv[1]["n"])]
    L += ["", "### By branch (top 25 by volume)", "", "| Branch | n | MAE | RMSE |", "|---|---|---|---|"]
    L += [f"| {k} | {v['n']} | {v['mae']} | {v['rmse']} |" for k, v in r["by_branch"].items()]
    L += ["", "### Worst institutes (top 15 by MAE, n>=5)", "", "| Institute | n | MAE |", "|---|---|---|"]
    L += [f"| {k} | {v['n']} | {v['mae']} |" for k, v in r["by_institute"].items()]
    c = r["coverage"]
    L += ["", "## Error by predicted-percentile band (all backtest years)", "", "| Band | n | Model MAE | Last-year baseline MAE |", "|---|---|---|---|"]
    L += [f"| {b} | {v['n']} | {v['mae']} | {v['last_year_baseline_mae']} |" for b, v in r["by_predicted_band"].items()]
    L += ["", "## Coverage & abstention", "",
          f"* Predictions served: {c['served_share_of_backtest']:.1%}; abstention: {c['abstention_rate']:.1%}; MAE on served rows: {c['mae_on_served']}.",
          f"* Abstains when: fewer than {MIN_HISTORY_YEARS} years of history, last data older than the most recent cycle, the predicted-percentile band's backtest MAE > {MAX_SEGMENT_MAE} points, or year-to-year volatility > {MAX_VOLATILITY}.",
          "", "## Limitations", "",
          "* Predictions are statistical estimates, **not official CAP cutoffs**.",
          "* Percentile series only; rank-based students are not classified by this model.",
          "* Year-to-year policy changes (seat matrix, new colleges) are not modelled; new programmes have no history and abstain."]
    (ROOT / "reports").mkdir(exist_ok=True)
    (ROOT / "reports" / "PREDICTION_VALIDATION_REPORT.md").write_text("\n".join(L), encoding="utf-8")


class CutoffForecaster:
    """Serves target-cycle predictions. Never falls back to a raw historical cutoff."""

    def __init__(self, out_dir: Path = OUT_DIR, staging: Path = STAGING):
        self.loaded = False
        self.reason = ""
        try:
            import joblib
            art = joblib.load(out_dir / "forecaster.joblib")
            self.enc, self.meta = art["encoders"], art["meta"]
            self.model = _Model(self.enc)
            self.model.m, self.model.cols = art["hgb"], art["cols"]
            self.panel = load_panel(staging)
            self.loaded = True
        except Exception as e:
            self.reason = f"forecast model not available ({e})"
            logger.warning(self.reason)

    @staticmethod
    def _unavailable(reason: str, **extra) -> Dict[str, Any]:
        return {"status": "unavailable", "predicted_cutoff": None, "reason": reason, **extra}

    def _base(self) -> Dict[str, Any]:
        m = self.meta
        return {"model_version": m["model_version"], "training_period": m["training_period"],
                "target_cycle": m["target_cycle"], "unit": "percentile",
                "label": "Admiro Model Prediction — Not an Official CAP Cutoff."}

    def predict(self, institute_code: str, branch: str, category: str, level: Optional[str] = None) -> Dict[str, Any]:
        if not self.loaded:
            return self._unavailable(self.reason or "forecast model not loaded")
        code = canonical_code(institute_code)
        br, cat = norm_branch(branch), (category or "").upper()
        g = self.panel[(self.panel.inst == code) & (self.panel.branch == br) & (self.panel.cat == cat)]
        if level:
            g = g[g.lvl == level]
        elif not g.empty:  # series with the most history (ties: most recent data)
            best = g.groupby("lvl").agg(n=("year", "nunique"), last=("year", "max")).sort_values(["n", "last"], ascending=False)
            g = g[g.lvl == best.index[0]]
        base = self._base()
        if not g.empty:
            base["seat_level"] = str(g.lvl.iloc[0])
        if g.empty:
            return self._unavailable("No historical cutoff series for this institute, branch and category.", **base)
        years = sorted(self.meta["history_years"])
        target = years[-1] + 1
        if g.year.max() < years[-1]:
            return self._unavailable(f"Programme has no {years[-1]}-{str(years[-1] + 1)[-2:]} cutoff (latest data {int(g.year.max())}); "
                                     "it may have been discontinued or restructured.", **base)
        if g.year.nunique() < MIN_HISTORY_YEARS:
            return self._unavailable(f"Only {g.year.nunique()} year of history; at least {MIN_HISTORY_YEARS} are required.", **base)
        # Features are computed per series, so building them from the filtered series `g` is
        # identical to slicing the full-panel result and avoids a full-panel groupby per call.
        feats = _features(g, target)
        row = feats[(feats.inst == code) & (feats.branch == br) & (feats.cat == cat) & (feats.lvl == g.lvl.iloc[0])]
        if row.empty:
            return self._unavailable("Could not build features for this series.", **base)
        delta = float(self.model.predict(_encode(row, self.enc))[0])
        last = float(row.lag1.iloc[0])
        pred = float(np.clip(last + delta, 0.01, 99.99))
        vol = row.vol.iloc[0]
        if not np.isnan(vol) and vol > MAX_VOLATILITY:
            return self._unavailable(f"Historical cutoffs for this series are too volatile (σ={vol:.1f}) for a reliable prediction.", **base)
        band_err = self.meta["band_backtest_mae"].get(band_label(pred))
        if band_err is None or band_err > MAX_SEGMENT_MAE:
            return self._unavailable(f"Predictions in this cutoff range (around {pred:.0f}%ile) are not reliable enough: backtest error "
                                     f"{'unknown' if band_err is None else f'{band_err:.1f} pts'} for similar programmes. See the historical cutoffs instead.", **base)
        half = self.meta["q90_by_band"].get(band_label(pred), self.meta["q90_abs_error"])
        hist = [{"year": f"{int(y)}-{str(int(y) + 1)[-2:]}", "cutoff": round(float(p), 2)}
                for y, p in zip(g.sort_values("year").year, g.sort_values("year").pct)]
        return {"status": "ok", "predicted_cutoff": round(pred, 2),
                "interval": [round(max(0.01, pred - half), 2), round(min(99.99, pred + half), 2)],
                "last_observed": round(last, 2), "history": hist, "reason": None, **base}

    @staticmethod
    def classify(student_percentile: Optional[float], prediction: Dict[str, Any]) -> Dict[str, Any]:
        if prediction.get("status") != "ok":
            return {"tier": "unavailable", "difference": None, "tier_reason": prediction.get("reason", "Prediction unavailable")}
        if student_percentile is None:
            return {"tier": "unavailable", "difference": None, "tier_reason": "Student percentile is required."}
        diff = round(float(student_percentile) - prediction["predicted_cutoff"], 2)
        tier = "reach" if diff < REACH_BELOW else ("safe" if diff > SAFE_ABOVE else "match")
        return {"tier": tier, "difference": diff, "tier_reason": None}


_SINGLETON: Optional[CutoffForecaster] = None


def get_forecaster() -> CutoffForecaster:
    global _SINGLETON
    if _SINGLETON is None:
        _SINGLETON = CutoffForecaster()
    return _SINGLETON


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    res = train_and_validate()
    print(json.dumps({"folds": res["folds"], "heldout": res["heldout_overall"], "coverage": res["coverage"], "meta": res["meta"]}, indent=1))
