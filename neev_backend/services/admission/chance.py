# -*- coding: utf-8 -*-
"""Chance of getting a seat, from the forecaster's predicted cutoff and its 90% error band.

The forecaster's interval half-width is the 90th percentile of absolute backtest error for that cutoff
band. Treating the error as roughly normal, q90(|e|) = 1.645 sigma. The chance is then
P(predicted cutoff + error <= student percentile). It is clamped to 3..97 % because a model can never
promise or rule out a seat.
"""
from math import erf, sqrt
from typing import Any, Dict, Optional

Z90 = 1.645
MIN_CHANCE, MAX_CHANCE = 3, 97


def chance_percent(student_percentile: Optional[float], prediction: Optional[Dict[str, Any]]) -> Optional[int]:
    if student_percentile is None or not prediction or prediction.get("status") != "ok":
        return None
    pred = prediction.get("predicted_cutoff")
    interval = prediction.get("interval") or []
    if pred is None:
        return None
    half = (float(interval[1]) - float(interval[0])) / 2 if len(interval) == 2 else 1.5
    sigma = max(half / Z90, 0.25)
    z = (float(student_percentile) - float(pred)) / sigma
    p = 0.5 * (1 + erf(z / sqrt(2)))
    return int(round(min(MAX_CHANCE, max(MIN_CHANCE, p * 100))))


def chance_band(chance: Optional[int]) -> str:
    """dream < 40 %, target 40-79 %, safe >= 80 %; unknown when there is no prediction."""
    if chance is None:
        return "unknown"
    if chance < 40:
        return "dream"
    if chance < 80:
        return "target"
    return "safe"
