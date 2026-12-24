"""
Forecast quality: cost-based service levels, reliability ratings, missing-data checks and drift. Pure functions.

Service level (newsvendor). Prepping one serving too few loses that serving's contribution (shortage cost Cu);
one too many costs what goes in the bin (overage cost Co). The quantity that balances them is the alpha-quantile
of demand with alpha = Cu / (Cu + Co):
    Cu = contribution per serving (price - variable costs, from app.profit)
    Co = ingredient + packaging cost x spoil share, where spoil share is 1 for food that doesn't keep to the next
         day (shelf_life_hours < 30) and LEFTOVER_KEEP_SHARE for food that does (most of it is used tomorrow)
alpha is kept within [ALPHA_MIN, ALPHA_MAX] so one odd cost can't push prep to an extreme.

Reliability. Each forecast day gets high / medium / low from: days of history, this item's backtest error,
how wide the range is, sold-out days filled with estimates, and recent days with no sales recorded.

Drift. Recent forecast error (last DRIFT_DAYS days with complete sales) against the error the model showed in its
own backtest. Drift when the recent error is clearly worse, or forecasts run consistently high or low.
"""
from datetime import date, timedelta
from typing import Iterable, List, Optional, Sequence, Set

ALPHA_MIN, ALPHA_MAX = 0.40, 0.90
LEFTOVER_KEEP_SHARE = 0.25        # share of a leftover's cost lost when the food keeps to the next day
KEEPS_OVERNIGHT_HOURS = 30

DRIFT_DAYS = 14
DRIFT_MIN_DAYS = 5
DRIFT_RATIO = 1.5                 # recent WAPE at least 1.5x the backtest WAPE ...
DRIFT_MIN_GAP = 0.10              # ... and at least 10 points worse
DRIFT_BIAS = 0.15                 # or forecasts 15%+ too high / too low on average


def service_level(contribution: Optional[float], leftover_cost: Optional[float],
                  shelf_life_hours: Optional[float]) -> Optional[dict]:
    """Critical ratio for one dish, or None when its costs aren't known."""
    if contribution is None or leftover_cost is None or contribution <= 0 or leftover_cost < 0:
        return None
    keeps = (shelf_life_hours or 24.0) >= KEEPS_OVERNIGHT_HOURS
    co = leftover_cost * (LEFTOVER_KEEP_SHARE if keeps else 1.0)
    cu = contribution
    raw = cu / (cu + co) if (cu + co) > 0 else 0.5
    alpha = min(max(raw, ALPHA_MIN), ALPHA_MAX)
    return {"alpha": round(alpha, 3), "raw": round(raw, 3), "shortage_cost": round(cu, 2),
            "overage_cost": round(co, 2), "keeps_overnight": keeps}


def reliability(history_days: int, item_wape: Optional[float], low: Optional[float], high: Optional[float],
                yhat: float, imputed_recent: int, missing_recent: int, method: str) -> dict:
    """high / medium / low with the reasons that lowered it."""
    score, reasons = 100, []
    if method == "cold_start" or history_days < 14:
        score -= 55
        reasons.append(f"only {history_days} days of sales history")
    elif history_days < 56:
        score -= 15
        reasons.append(f"{history_days} days of history (8 weeks is best)")
    if item_wape is not None:
        if item_wape > 0.5:
            score -= 30
            reasons.append(f"this dish's past forecasts were off by {item_wape:.0%} on average")
        elif item_wape > 0.3:
            score -= 15
            reasons.append(f"past forecasts off by {item_wape:.0%} on average")
    if low is not None and high is not None and yhat > 0:
        width = (high - low) / max(yhat, 1.0)
        if width > 1.2:
            score -= 15
            reasons.append("demand for this dish swings a lot day to day")
    elif method != "cold_start":
        score -= 10
        reasons.append("not enough history to estimate a range")
    if imputed_recent >= 3:
        score -= 10
        reasons.append(f"{imputed_recent} sold-out days recently were filled with estimates")
    if missing_recent >= 2:
        score -= 15
        reasons.append(f"{missing_recent} recent open days have no sales recorded")
    level = "high" if score >= 75 else "medium" if score >= 50 else "low"
    return {"level": level, "score": max(score, 0), "reasons": reasons}


def missing_open_days(open_days: Sequence[date], closed_weekdays: Set[int], closures: Iterable[date],
                      days: int = 14) -> List[date]:
    """Recent days the store is normally open but no sales at all were recorded (and no closure was entered)."""
    if not open_days:
        return []
    last = max(open_days)
    have, shut = set(open_days), set(closures)
    out = []
    for i in range(days):
        d = last - timedelta(days=i)
        if d.weekday() not in closed_weekdays and d not in have and d not in shut:
            out.append(d)
    return sorted(out)


def drift_assessment(actual: Sequence[float], predicted: Sequence[float], days: int,
                     reference_wape: Optional[float]) -> dict:
    total = float(sum(actual))
    if days < DRIFT_MIN_DAYS or total <= 0:
        return {"status": "insufficient", "days": days, "recent_wape": None, "recent_bias": None,
                "reference_wape": reference_wape,
                "message": f"Needs {DRIFT_MIN_DAYS} days of past forecasts with complete sales to check accuracy."}
    wape = sum(abs(a - p) for a, p in zip(actual, predicted)) / total
    bias = (sum(predicted) - total) / total
    worse = reference_wape is not None and wape >= reference_wape * DRIFT_RATIO and wape - reference_wape >= DRIFT_MIN_GAP
    biased = abs(bias) >= DRIFT_BIAS
    status = "drift" if (worse or biased) else "ok"
    if status == "ok":
        msg = f"Forecasts are on track: off by {wape:.0%} on average over the last {days} days."
    else:
        parts = []
        if worse:
            parts.append(f"off by {wape:.0%} recently vs {reference_wape:.0%} when the model was tested")
        if biased:
            parts.append(f"running {abs(bias):.0%} {'too high' if bias > 0 else 'too low'}")
        msg = ("Forecast accuracy has slipped: " + " and ".join(parts) +
               ". Sales patterns may have changed. The forecast will be retrained; check for menu or opening-hour changes.")
    return {"status": status, "days": days, "recent_wape": round(wape, 4), "recent_bias": round(bias, 4),
            "reference_wape": reference_wape, "message": msg}
