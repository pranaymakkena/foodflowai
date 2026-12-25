"""
Item-level demand forecasting: Location Ã— Date Ã— Daypart Ã— Menu item.

Pipeline
  1. Demand cleaning (app.ml.demand_cleaning): days where an item sold out, from the stock log, hourly POS
     sales or zero-sale anomalies, are replaced by estimated true demand and flagged was_imputed=True.
  2. Build a daily series per item. Days on which the location recorded no sales at all are treated as
     closed / missing, not as zero demand.
  3. Velocity tiers per location from trailing 28-day volume: Tier A = top 20% of items ("Top 20% Hero"),
     Tier B = next 50% ("Standard"), Tier C = bottom 30% ("Slow Mover").
  4. Seasonal-naive baseline: same weekday, most recent observed week.
  5. XGBoost direct multi-horizon quantile models (pinball loss as a custom objective, so it runs on
     xgboost 1.7). A median model (alpha 0.50) serves Tier B/C and a 75th-percentile model serves Tier A,
     so the items that matter most run out less often. Features are computed as of the forecast origin.
     Promo features: own promo, number of same-substitution-group items on promo, and their deepest discount
     (a promo on one burger pulls demand from the other burgers).
  6. Rolling-origin backtest â†’ MAE, WAPE, bias, per-item errors and Tier A coverage. XGBoost is only selected
     if its median model beats the baseline on WAPE.
  7. Prediction intervals from the median model's (or baseline's) backtest residuals, scaled by item volume.
  8. Daily forecasts are split into dayparts using each item's recent daypart mix.

Not used (no data source configured yet): weather, local events. These are reported back so the UI can say so.
"""
from __future__ import annotations

import math
import os
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Dict, List, Optional, Set, Tuple

import numpy as np
import pandas as pd

from app.markets import current_market, holiday_name, market_info   # holiday_name follows the active market
from app.ml.day_context import HOLIDAY_FEATURES, WEATHER_FEATURES, DayContext
from app.ml.demand_cleaning import clean_demand

# Thresholds (days of observed history)
MIN_DAYS_FOR_MODEL = 21          # below this the whole location uses cold start; from here the backtest decides
SUFFICIENT_ITEM_DAYS = 56
LIMITED_ITEM_DAYS = 14
MIN_DAYS_FOR_30_DAY_HORIZON = 90
MIN_RESIDUALS_FOR_INTERVAL = 30
BACKTEST_ORIGINS = 8             # weekly origins (8 rolling windows; fewer when history is short)
BACKTEST_HORIZON = 7

# Velocity tiers
TIER_WINDOW_DAYS = 28
TIER_A_SHARE, TIER_B_SHARE = 0.20, 0.50          # C = the remaining 30%
TIER_LABEL = {"A": "Top 20% Hero", "B": "Standard", "C": "Slow Mover"}
TIER_ALPHA = {"A": 0.75, "B": 0.50, "C": 0.50}
TIER_A_MIN_CALIBRATION_POINTS = 20     # backtest item-days needed before the Tier A shift is applied
TIER_A_MAX_SHIFT = 0.5                 # cap: never move a Tier A forecast by more than half its 28-day average

# Promotions inferred from history: flagged on_promotion, or price at least 10% below the item's median price
PROMO_PRICE_DROP = 0.10

FEATURES = [
    "h", "dow", "month", "is_weekend", "is_holiday", "is_holiday_eve",
    "temp_max_f", "precip_mm", "is_rainy",
    "same_dow_mean_4w", "mean_7", "mean_28", "last_same_dow", "price_ratio",
    "own_promo", "active_promo_in_group_count", "group_max_discount_pct",
]
LEVEL_FEATURES = ["same_dow_mean_4w", "mean_7", "mean_28", "last_same_dow"]

NOT_USED = ["local_events"]          # weather is reported separately: it is only unused when a store has none


@dataclass
class ItemResult:
    item: str
    dates: List[date]
    predicted: List[float]
    lower: List[Optional[float]]
    upper: List[Optional[float]]
    sufficiency: str
    history_days: int
    explanations: List[dict]
    daypart_share: Dict[str, float]
    velocity_tier: str = "C"
    quantile_alpha: Optional[float] = None
    substitution_group: Optional[str] = None
    imputed_days: int = 0
    volume_28d: float = 0.0
    analog: Optional[dict] = None                           # set when the numbers come from an analog


@dataclass
class ForecastOutput:
    method: str
    reason: str
    history_days: int
    horizon_days: int
    horizon_note: Optional[str]
    metrics: dict
    items: List[ItemResult] = field(default_factory=list)
    skipped_items: List[str] = field(default_factory=list)
    training_rows: int = 0
    imputations: List[dict] = field(default_factory=list)
    tiers: Dict[str, dict] = field(default_factory=dict)
    days: List[dict] = field(default_factory=list)          # per target day: holiday flags, weather, tags
    weather: dict = field(default_factory=dict)             # mode and sources, see DayContext.summary


@dataclass
class ForecastContext:
    """Optional inputs from the database. Item names are matched case-insensitively."""
    groups: Dict[str, str] = field(default_factory=dict)               # item -> substitution_group
    # (date, item) -> {"own": bool, "disc": float, "label": str}: planned PROMO overrides.
    # own=True only for discount-only overrides (a manager multiplier already covers the item's own lift).
    future_promos: Dict[Tuple[date, str], dict] = field(default_factory=dict)
    depletion: Dict[str, Set[date]] = field(default_factory=dict)       # item -> ingredient stockout dates
    hourly: Optional[pd.DataFrame] = None                               # [sale_date, hour, menu_item_name, quantity]
    weather: Dict[date, dict] = field(default_factory=dict)             # date -> {temp_max_f, precip_mm, ...}
    # item (lower case) -> app.ml.forecast_quality.service_level(...) result: cost-based service level
    service_levels: Dict[str, dict] = field(default_factory=dict)
    closures: Dict[date, str] = field(default_factory=dict)             # date -> reason (store closed all day)
    # Baselines allowed to compete with XGBoost (None = all of BASELINES). Lets a store pin the model.
    baselines: Optional[Tuple[str, ...]] = None
    # Past days with a recorded local event: left out of the recent demand level (see origin_stats)
    level_skip_days: Set[date] = field(default_factory=set)


def _key(name: str) -> str:
    return str(name).strip().lower()


# ---------------------------------------------------------------------------
# Data shaping
# ---------------------------------------------------------------------------

def build_daily_matrix(sales: pd.DataFrame) -> Tuple[pd.DataFrame, pd.DataFrame, List[date]]:
    """
    Returns (qty, price, open_days):
      qty   â€” index=open dates, columns=items, values=units (0 where open but not sold)
      price â€” same shape, average price where revenue known else NaN (recorded units, not imputed ones)
    """
    df = sales.copy()
    df["sale_date"] = pd.to_datetime(df["sale_date"]).dt.date
    open_days = sorted(df["sale_date"].unique())
    qty = df.pivot_table(index="sale_date", columns="menu_item_name", values="quantity",
                         aggfunc="sum").reindex(open_days)
    # An item is only "zero" on an open day after it first appeared on the menu
    first_seen = {c: qty[c].first_valid_index() for c in qty.columns}
    for c in qty.columns:
        mask = qty.index >= first_seen[c]
        qty.loc[mask, c] = qty.loc[mask, c].fillna(0.0)
    price = pd.DataFrame(index=qty.index, columns=qty.columns, dtype=float)
    if "revenue" in df.columns and df["revenue"].notna().any():
        rev = df.pivot_table(index="sale_date", columns="menu_item_name", values="revenue",
                             aggfunc="sum").reindex(index=open_days, columns=qty.columns)
        units_col = "raw_quantity" if "raw_quantity" in df.columns else "quantity"
        units = df.pivot_table(index="sale_date", columns="menu_item_name", values=units_col,
                               aggfunc="sum").reindex(index=open_days, columns=qty.columns)
        with np.errstate(divide="ignore", invalid="ignore"):
            price = rev / units.replace(0, np.nan)
    return qty.astype(float), price.astype(float), open_days


def closed_weekdays(open_days: List[date]) -> set:
    """Weekdays with no recorded sales in the last 8 weeks of history â†’ treated as closed."""
    if not open_days:
        return set()
    last = open_days[-1]
    recent = [d for d in open_days if d > last - timedelta(days=56)]
    seen = {d.weekday() for d in recent}
    # Only infer closure if we actually observed 8 weeks; otherwise assume open
    if open_days[-1] - open_days[0] < timedelta(days=55):
        return set()
    return set(range(7)) - seen


def velocity_tiers(qty: pd.DataFrame, as_of: date) -> Dict[str, dict]:
    """
    Rank items by units in the TIER_WINDOW_DAYS days up to as_of. Top ceil(20%) = A, up to ceil(70%) = B,
    the rest C. Items with no units in the window are always C.
    """
    window = qty[(qty.index <= as_of) & (qty.index > as_of - timedelta(days=TIER_WINDOW_DAYS))]
    vol = window.sum(axis=0, skipna=True) if len(window) else pd.Series(0.0, index=qty.columns)
    vol = vol.reindex(qty.columns).fillna(0.0)
    n = len(vol)
    a_n = math.ceil(TIER_A_SHARE * n)
    b_n = math.ceil((TIER_A_SHARE + TIER_B_SHARE) * n)
    total = float(vol.sum())
    ranked = sorted(vol.items(), key=lambda kv: (-kv[1], str(kv[0])))
    out = {}
    for rank, (item, v) in enumerate(ranked, start=1):
        tier = "C" if v <= 0 else ("A" if rank <= a_n else ("B" if rank <= b_n else "C"))
        out[item] = {"tier": tier, "label": TIER_LABEL[tier], "rank": rank, "volume_28d": round(float(v), 2),
                     "volume_share": round(float(v) / total, 4) if total > 0 else 0.0}
    return out


class PromoBook:
    """Own and same-group promotions per item and date: inferred from history, planned for the future."""

    def __init__(self, sales: pd.DataFrame, qty: pd.DataFrame, price: pd.DataFrame, ctx: ForecastContext):
        self.last_hist = qty.index.max() if len(qty.index) else None
        self.flag: Dict[Tuple[date, str], bool] = {}
        self.disc: Dict[Tuple[date, str], float] = {}
        if "on_promotion" in sales.columns:
            s = sales[sales["on_promotion"].fillna(False).astype(bool)]
            for d, n in zip(pd.to_datetime(s["sale_date"]).dt.date, s["menu_item_name"]):
                self.flag[(d, n)] = True
        for item in price.columns:
            p = price[item].dropna()
            if len(p) < 7:
                continue
            med = float(p.median())
            if med <= 0:
                continue
            cut = p[p <= med * (1 - PROMO_PRICE_DROP)]
            for d, v in cut.items():
                self.flag[(d, item)] = True
                self.disc[(d, item)] = round(1 - float(v) / med, 3)
        self.future = {(d, _key(n)): v for (d, n), v in (ctx.future_promos or {}).items()}
        groups = {_key(k): v for k, v in (ctx.groups or {}).items() if v}
        self.group = {item: groups.get(_key(item)) for item in qty.columns}
        self.members: Dict[str, List[str]] = {}
        for item, g in self.group.items():
            if g:
                self.members.setdefault(g, []).append(item)
        self.hist_promo_days = {item: sum(1 for (d, n) in self.flag if n == item) for item in qty.columns}

    def _get(self, item: str, t: date, as_sibling: bool) -> Tuple[bool, float, Optional[str]]:
        if self.last_hist is not None and t <= self.last_hist:
            on = self.flag.get((t, item), False)
            return on, (self.disc.get((t, item), 0.0) if on else 0.0), None
        e = self.future.get((t, _key(item)))
        if not e or (not as_sibling and not e.get("own")):
            return False, 0.0, None
        return True, float(e.get("disc") or 0.0), e.get("label")

    def features(self, item: str, t: date) -> dict:
        own, own_disc, own_label = self._get(item, t, as_sibling=False)
        g = self.group.get(item)
        count, max_disc, names = 0, 0.0, []
        for o in self.members.get(g, []) if g else []:
            if o == item:
                continue
            on, d, _ = self._get(o, t, as_sibling=True)
            if on:
                count += 1
                max_disc = max(max_disc, d)
                names.append(o)
        return {"own_promo": int(own), "active_promo_in_group_count": count, "group_max_discount_pct": max_disc,
                "_own_discount": own_disc, "_own_label": own_label, "_siblings_on_promo": names}


@dataclass
class _Data:
    qty: pd.DataFrame
    price: pd.DataFrame
    open_days: List[date]
    promos: PromoBook
    imputed: Set[Tuple[date, str]]
    days: DayContext = field(default_factory=DayContext)
    level_skip: Optional[np.ndarray] = None       # ordinals of days left out of level features (past event days)


# ---------------------------------------------------------------------------
# Features
# ---------------------------------------------------------------------------

def _series_until(s: pd.Series, origin: date) -> pd.Series:
    return s[s.index <= origin].dropna()


_INDEX_CACHE: Dict[int, tuple] = {}


def _index_arrays(index: pd.Index) -> Tuple[np.ndarray, np.ndarray]:
    """(date ordinals, weekdays) for a date index; cached because every item column shares one index."""
    hit = _INDEX_CACHE.get(id(index))
    if hit is not None and hit[0] is index:
        return hit[1], hit[2]
    ords = np.array([d.toordinal() for d in index], dtype=np.int64)
    wds = np.array([d.weekday() for d in index], dtype=np.int64)
    if len(_INDEX_CACHE) > 32:
        _INDEX_CACHE.clear()
    _INDEX_CACHE[id(index)] = (index, ords, wds)
    return ords, wds


# One-off spikes (a bulk order, a viral day) must not set the level for the next weeks: in the level features
# (last week's and the 4-week means, same weekdays) a day is capped at the larger of 1.5 x the 90th percentile and
# median + 3 of the item's last 8 weeks. Recorded sales and the targets the model learns from are not changed.
SPIKE_FACTOR = 1.5
SPIKE_MIN_EXTRA = 3.0
SPIKE_WINDOW = 56


def _cap_spikes(hv: np.ndarray) -> np.ndarray:
    if len(hv) < 14:
        return hv
    srt = np.sort(hv[-SPIKE_WINDOW:])
    n = len(srt)
    q90 = srt[min(n - 1, int(round(0.9 * (n - 1))))]
    med = srt[n // 2] if n % 2 else 0.5 * (srt[n // 2 - 1] + srt[n // 2])
    return np.minimum(hv, max(float(q90) * SPIKE_FACTOR, float(med) + SPIKE_MIN_EXTRA))


def origin_stats(s: pd.Series, p: pd.Series, origin: date, skip: Optional[np.ndarray] = None) -> dict:
    """Level features as of `origin`. skip: ordinals of days left out (past local-event days)."""
    ords, wds = _index_arrays(s.index)
    vals = s.to_numpy(dtype=float)
    o = origin.toordinal()
    keep = (ords <= o) & ~np.isnan(vals)
    if skip is not None and len(skip):
        keep &= ~np.isin(ords, skip)
    hist = s[keep]
    hv, ho = _cap_spikes(vals[keep]), ords[keep]
    last7, last28 = hv[ho > o - 7], hv[ho > o - 28]
    pv = p.to_numpy(dtype=float) if p is not None else np.array([])
    if len(pv) == len(ords):
        ph = pv[(ords <= o) & ~np.isnan(pv)]
    else:
        ph = _series_until(p, origin).to_numpy(dtype=float)
    med_price = float(np.median(ph)) if len(ph) else np.nan
    last_price = float(ph[-1]) if len(ph) else np.nan
    return {
        "hist": hist,
        # numpy views for fast same-weekday lookups (target_features is called for every training row)
        "_vals": hv,
        "_wd": wds[keep],
        "mean_7": float(last7.mean()) if len(last7) else np.nan,
        "mean_28": float(last28.mean()) if len(last28) else (float(hv.mean()) if len(hv) else np.nan),
        "price_ratio": (last_price / med_price) if med_price and not np.isnan(med_price) and med_price > 0 else 1.0,
    }


def _same_weekday(stats: dict, target: date) -> np.ndarray:
    if "_vals" in stats:
        return stats["_vals"][stats["_wd"] == target.weekday()]
    hist: pd.Series = stats["hist"]
    return hist[[d.weekday() == target.weekday() for d in hist.index]].to_numpy(dtype=float)


def target_features(stats: dict, origin: date, target: date, promo: Optional[dict] = None,
                    day: Optional[dict] = None) -> dict:
    same = _same_weekday(stats, target)
    same4 = same[-4:]
    promo = promo or {}
    day = day if day is not None else DayContext().features(target)
    return {
        "h": (target - origin).days,
        "dow": target.weekday(),
        "month": target.month,
        "is_weekend": int(target.weekday() >= 5),
        "is_holiday": int(day["is_holiday"]),
        "is_holiday_eve": int(day["is_holiday_eve"]),
        "temp_max_f": day["temp_max_f"],
        "precip_mm": day["precip_mm"],
        "is_rainy": day["is_rainy"],
        "same_dow_mean_4w": float(same4.mean()) if len(same4) else stats["mean_28"],
        "mean_7": stats["mean_7"],
        "mean_28": stats["mean_28"],
        "last_same_dow": float(same[-1]) if len(same) else stats["mean_28"],
        "price_ratio": stats["price_ratio"],
        "own_promo": int(promo.get("own_promo", 0)),
        "active_promo_in_group_count": int(promo.get("active_promo_in_group_count", 0)),
        "group_max_discount_pct": float(promo.get("group_max_discount_pct", 0.0)),
    }


def seasonal_naive(stats: dict, target: date) -> float:
    same = _same_weekday(stats, target)
    if len(same):
        return float(same[-1])
    return float(stats["mean_28"]) if not np.isnan(stats["mean_28"]) else 0.0


def weekday_average(stats: dict, target: date) -> float:
    """Second baseline: mean of the last 4 same weekdays. Steadier than last week alone when sales are noisy."""
    same = _same_weekday(stats, target)[-4:]
    if len(same):
        return float(same.mean())
    return float(stats["mean_28"]) if not np.isnan(stats["mean_28"]) else 0.0


# Baselines the backtest compares with XGBoost; the lowest error wins (frame column, function)
BASELINES = {"seasonal_naive": ("naive", seasonal_naive), "weekday_average": ("wavg", weekday_average)}
METHOD_COLUMN = {"xgboost": "xgb", "seasonal_naive": "naive", "weekday_average": "wavg"}


def _training_rows(data: _Data, up_to: date, horizon: int) -> pd.DataFrame:
    """Rows (origin, target) with target <= up_to. Weekly origins keep this small."""
    qty, price, open_days = data.qty, data.price, data.open_days
    rows = []
    open_set = set(open_days)
    candidate_origins = [d for d in open_days if d <= up_to - timedelta(days=1)]
    if not candidate_origins:
        return pd.DataFrame()
    # weekly origins, newest first, need >= 14 days of history behind each
    origins = []
    o = candidate_origins[-1]
    while o >= open_days[0] + timedelta(days=14):
        origins.append(o)
        o -= timedelta(days=7)
    for item in qty.columns:
        s, p = qty[item], price[item]
        for origin in origins:
            stats = origin_stats(s, p, origin, data.level_skip)
            if len(stats["hist"]) < 7:
                continue
            for h in range(1, horizon + 1):
                t = origin + timedelta(days=h)
                if t > up_to or t not in open_set:
                    continue
                y = s.get(t)
                if y is None or pd.isna(y):
                    continue
                f = target_features(stats, origin, t, data.promos.features(item, t), data.days.features(t))
                f["y"] = float(y)
                f["item"] = item                 # not model features; used for promo calibration
                f["target"] = t
                f["was_imputed"] = (t, item) in data.imputed
                rows.append(f)
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# Quantile XGBoost (pinball loss as a custom objective; xgboost 1.7 has no built-in quantile objective)
# ---------------------------------------------------------------------------

def weighted_quantile(values: np.ndarray, weights: np.ndarray, alpha: float) -> float:
    values, weights = np.asarray(values, float), np.asarray(weights, float)
    if len(values) == 0:
        return 0.0
    order = np.argsort(values)
    v, w = values[order], weights[order]
    cum = np.cumsum(w)
    return float(v[np.searchsorted(cum, alpha * cum[-1], side="left").clip(0, len(v) - 1)])


def _pinball_objective(alpha: float):
    """
    Pinball loss L = wÂ·Î±Â·(y âˆ’ p) if y > p, else wÂ·(1 âˆ’ Î±)Â·(p âˆ’ y).
    Gradient wrt p: âˆ’Î±Â·w when the prediction is below the actual, (1 âˆ’ Î±)Â·w otherwise. The true second
    derivative is 0, so a constant hessian (= w) is used: each leaf then moves by the weighted imbalance
    of rows above and below it, which converges on the Î±-quantile.
    """
    def obj(preds: np.ndarray, dtrain):
        y = dtrain.get_label()
        w = dtrain.get_weight()
        if w is None or len(w) == 0:
            w = np.ones_like(y)
        grad = np.where(y > preds, -alpha, 1.0 - alpha) * w
        hess = w.astype(float)
        return grad, hess
    return obj


def _design(df: pd.DataFrame) -> Tuple[pd.DataFrame, np.ndarray]:
    """Model inputs. The target is units Ã· scale (scale = 28-day mean, at least 1), so level features are
    divided by the same scale and log(scale) is added; one pooled model then serves fast and slow items."""
    X = df[FEATURES].astype(float).copy()
    scale = np.maximum(X["mean_28"].fillna(1.0).to_numpy(), 1.0)
    for c in LEVEL_FEATURES:
        X[c] = X[c] / scale
    X["log_scale"] = np.log1p(scale)
    # Weather stays missing (NaN) when unknown: xgboost routes missing values itself, and 0 F is not "unknown"
    other = [c for c in X.columns if c not in WEATHER_FEATURES]
    X[other] = X[other].fillna(0.0)
    return X, scale


class QuantileXGB:
    # Weights are normalised to mean 1, so the hessian of a leaf â‰ˆ its row count and min_child_weight=30 keeps
    # leaves from memorising a handful of rows (with a constant hessian every leaf otherwise takes a full step).
    ROUNDS = 200
    # nthread=1 because whole fits run in parallel instead (see _fit_many). tree_method "hist" was tried: about 0.4 s
    # faster per store but it moved backtest WAPE by up to 0.5 points, so the default (exact) method is kept.
    PARAMS = {"max_depth": 3, "eta": 0.075, "subsample": 0.8, "colsample_bytree": 0.9,
              "min_child_weight": 30, "lambda": 1.0, "seed": 42, "nthread": 1,
              "disable_default_eval_metric": 1, "verbosity": 0}

    def __init__(self, alpha: float):
        self.alpha = alpha
        self.booster = None

    def fit(self, train: pd.DataFrame) -> "QuantileXGB":
        import xgboost as xgb
        X, scale = _design(train)
        y = train["y"].astype(float).to_numpy() / scale
        w = scale / scale.mean()          # weight by volume: the loss is then pinball in units, not ratios
        base = weighted_quantile(y, w, self.alpha)
        # numpy input: no per-round feature-name validation (column order is fixed by _design)
        dtrain = xgb.DMatrix(X.to_numpy(dtype=np.float32), label=y, weight=w)
        self.booster = xgb.train({**self.PARAMS, "base_score": base}, dtrain,
                                 num_boost_round=self.ROUNDS, obj=_pinball_objective(self.alpha))
        return self

    def predict(self, df: pd.DataFrame) -> np.ndarray:
        import xgboost as xgb
        X, scale = _design(df)
        ratio = self.booster.predict(xgb.DMatrix(X.to_numpy(dtype=np.float32)))
        return np.maximum(ratio * scale, 0.0)


PROMO_MIN_DAYS = 3          # past promo days an item needs before its own lift is estimated
PROMO_SHRINK_DAYS = 5       # lift = 1 + (raw âˆ’ 1) Ã— n / (n + 5): few promo days â†’ closer to no effect
PROMO_LIFT_BOUNDS = (0.3, 3.0)
HOLIDAY_MIN_DAYS = 3        # distinct past holidays (or eves) before a pooled holiday lift is applied
HOLIDAY_SHRINK_DAYS = 3


class ModelBundle:
    """
    Median and 75th-percentile models plus per-item promo calibration.

    A promo day is rare for any one item (a few rows out of thousands), and leaves need 30 rows, so the trees
    alone under-learn an item's own promo lift and its response to sibling promos. Calibration fixes that from
    the item's own history: lift = Î£ actual Ã· Î£ median-model prediction over its past own-promo days (and,
    separately, over days a same-group item was on promo), shrunk toward 1. Because it is measured against the
    model's predictions, whatever promo effect the trees did learn is not counted twice.
    """

    def __init__(self, models: Dict[float, QuantileXGB], train: pd.DataFrame):
        self.models = models
        self.lift: Dict[str, Dict[str, dict]] = {}
        self.holiday: Dict[str, dict] = {}
        if "item" not in train.columns or not len(train):
            return
        pred = models[0.50].predict(train)
        df = pd.DataFrame({"item": train["item"].to_numpy(), "y": train["y"].to_numpy(float), "p": pred,
                           "target": train["target"].to_numpy() if "target" in train.columns else 0,
                           "own": train["own_promo"].to_numpy() > 0,
                           "sib": train["active_promo_in_group_count"].to_numpy() > 0})
        # Holidays are rare (a store sees about ten eves a year), so one pooled lift across all items per kind
        for kind, col in (("holiday", "is_holiday"), ("eve", "is_holiday_eve")):
            m = (train[col].to_numpy() > 0)
            g = df[m]
            n = int(g["target"].nunique()) if len(g) else 0
            if n >= HOLIDAY_MIN_DAYS and g["p"].sum() > 0:
                raw = float(g["y"].sum() / g["p"].sum())
                lift = 1 + (raw - 1) * n / (n + HOLIDAY_SHRINK_DAYS)
                self.holiday[kind] = {"lift": round(float(min(max(lift, PROMO_LIFT_BOUNDS[0]), PROMO_LIFT_BOUNDS[1])), 3),
                                      "days": n, "raw": round(raw, 3)}
        for kind, mask in (("own", df["own"]), ("sibling", df["sib"] & ~df["own"])):
            for item, g in df[mask].groupby("item"):
                n = int(g["target"].nunique())     # a date appears once per horizon; count dates
                if n < PROMO_MIN_DAYS or g["p"].sum() <= 0:
                    continue
                raw = float(g["y"].sum() / g["p"].sum())
                lift = 1 + (raw - 1) * n / (n + PROMO_SHRINK_DAYS)
                lift = float(min(max(lift, PROMO_LIFT_BOUNDS[0]), PROMO_LIFT_BOUNDS[1]))
                self.lift.setdefault(item, {})[kind] = {"lift": round(lift, 3), "days": n, "raw": round(raw, 3)}

    def factors(self, item: str, feats: pd.DataFrame) -> np.ndarray:
        cal = self.lift.get(item, {})
        own = feats["own_promo"].to_numpy() > 0
        sib = (feats["active_promo_in_group_count"].to_numpy() > 0) & ~own
        f = np.ones(len(feats))
        if "own" in cal:
            f[own] = cal["own"]["lift"]
        if "sibling" in cal:
            f[sib] = cal["sibling"]["lift"]
        if "holiday" in self.holiday:
            f[feats["is_holiday"].to_numpy() > 0] *= self.holiday["holiday"]["lift"]
        if "eve" in self.holiday:
            f[(feats["is_holiday_eve"].to_numpy() > 0) & (feats["is_holiday"].to_numpy() == 0)] *= self.holiday["eve"]["lift"]
        return f

    def predict(self, alpha: float, item: str, feats: pd.DataFrame) -> np.ndarray:
        return self.models[alpha].predict(feats) * self.factors(item, feats)

    def predict_many(self, alpha: float, items: np.ndarray, feats: pd.DataFrame) -> np.ndarray:
        """predict() for rows of many items in one model call (inputs are built row by row, so results match)."""
        out = self.models[alpha].predict(feats).astype(float)
        for item in pd.unique(items):
            idx = np.flatnonzero(items == item)
            out[idx] = out[idx] * self.factors(item, feats.iloc[idx].reset_index(drop=True))
        return out


def _fit_models(train: pd.DataFrame) -> Optional[ModelBundle]:
    return _fit_many([train])[0]


# XGBoost releases the GIL while it builds trees, so independent fits (each backtest window x each quantile) can run
# side by side. The custom objective runs in Python every round, so more than 2 threads only queue for the GIL
# (measured: 16 fits 3.4 s on 1 thread, 2.1 s on 2, 2.7 s on 8). Every model keeps nthread=1 and its seed, so results
# are the same as fitting one by one.
FIT_WORKERS = max(1, min(2, os.cpu_count() or 1))


def _fit_many(trains: List[pd.DataFrame]) -> List[Optional[ModelBundle]]:
    alphas = sorted(set(TIER_ALPHA.values()))
    jobs = [(i, a) for i, t in enumerate(trains) if len(t) >= 50 for a in alphas]
    fitted: Dict[Tuple[int, float], QuantileXGB] = {}
    if FIT_WORKERS > 1 and len(jobs) > 1:
        with ThreadPoolExecutor(max_workers=min(FIT_WORKERS, len(jobs))) as ex:
            futures = {(i, a): ex.submit(QuantileXGB(a).fit, trains[i]) for i, a in jobs}
            fitted = {k: f.result() for k, f in futures.items()}
    else:
        fitted = {(i, a): QuantileXGB(a).fit(trains[i]) for i, a in jobs}
    return [ModelBundle({a: fitted[(i, a)] for a in alphas}, t) if len(t) >= 50 else None
            for i, t in enumerate(trains)]


# ---------------------------------------------------------------------------
# Metrics
# ---------------------------------------------------------------------------

def error_metrics(actual: np.ndarray, pred: np.ndarray) -> dict:
    actual = np.asarray(actual, dtype=float)
    pred = np.asarray(pred, dtype=float)
    if len(actual) == 0:
        return {"n": 0, "mae": None, "wape": None, "bias_pct": None}
    abs_err = np.abs(actual - pred)
    total = actual.sum()
    return {
        "n": int(len(actual)),
        "mae": round(float(abs_err.mean()), 3),
        # WAPE = sum|error| / sum(actual); undefined when nothing was sold
        "wape": round(float(abs_err.sum() / total), 4) if total > 0 else None,
        # Bias > 0 means over-forecasting (risk of overproduction / waste)
        "bias_pct": round(float((pred - actual).sum() / total), 4) if total > 0 else None,
    }


def _coverage(actual, pred) -> Optional[float]:
    a, p = np.asarray(actual, float), np.asarray(pred, float)
    return round(float((a <= p + 1e-9).mean()), 4) if len(a) else None


def backtest(data: _Data) -> dict:
    """Rolling-origin backtest over the last BACKTEST_ORIGINS weeks."""
    qty, price, open_days = data.qty, data.price, data.open_days
    last = open_days[-1]
    # Adaptive: as many weekly origins as the history allows (2 to BACKTEST_ORIGINS), each with 2+ weeks before it
    span = (last - open_days[0]).days + 1
    n_origins = max(2, min(BACKTEST_ORIGINS, (span - 14) // 7))
    origins = [last - timedelta(days=7 * k) for k in range(n_origins, 0, -1)]
    open_set = set(open_days)
    records = []  # (item, actual, naive, weekday avg, xgb median, xgb q75, scale, tier, was_imputed)
    xgb_available = True
    bundles = _fit_many([_training_rows(data, origin, BACKTEST_HORIZON) for origin in origins])
    for origin, models in zip(origins, bundles):
        if models is None:
            xgb_available = False
        tiers = velocity_tiers(qty, origin)
        batch_rows, batch_meta = [], []      # every item's rows for this window, predicted in one call below
        for item in qty.columns:
            s, p = qty[item], price[item]
            stats = origin_stats(s, p, origin, data.level_skip)
            if len(stats["hist"]) < 7:
                continue
            rows, meta = [], []
            for h in range(1, BACKTEST_HORIZON + 1):
                t = origin + timedelta(days=h)
                if t not in open_set:
                    continue
                y = s.get(t)
                if y is None or pd.isna(y):
                    continue
                rows.append(target_features(stats, origin, t, data.promos.features(item, t), data.days.features(t)))
                meta.append((t, float(y), seasonal_naive(stats, t), weekday_average(stats, t)))
            if not rows:
                continue
            scale = max(stats["mean_28"] if not np.isnan(stats["mean_28"]) else 1.0, 1.0)
            tier = tiers.get(item, {}).get("tier", "C")
            batch_rows.extend(rows)
            batch_meta.extend((item, t, y, naive, wavg, scale, tier) for t, y, naive, wavg in meta)
        if not batch_rows:
            continue
        med = q75 = [None] * len(batch_rows)
        if models is not None:
            f = pd.DataFrame(batch_rows)
            items = np.array([m[0] for m in batch_meta], dtype=object)
            med = list(models.predict_many(0.50, items, f))
            q75 = list(models.predict_many(0.75, items, f))
        for (item, t, y, naive, wavg, scale, tier), m, q in zip(batch_meta, med, q75):
            records.append((item, y, naive, wavg, m, q, scale, tier, (t, item) in data.imputed))

    if not records:
        return {"available": False}

    df = pd.DataFrame(records, columns=["item", "actual", "naive", "wavg", "xgb", "xgb_q75", "scale", "tier",
                                        "was_imputed"])
    has_xgb = xgb_available and df["xgb"].notna().all()
    result = {
        "available": True,
        "origins": [o.isoformat() for o in origins],
        "seasonal_naive": error_metrics(df["actual"], df["naive"]),
        "weekday_average": error_metrics(df["actual"], df["wavg"]),
        "xgboost": error_metrics(df["actual"], df["xgb"].astype(float)) if has_xgb else None,
        "imputed_points": int(df["was_imputed"].sum()),
    }
    if has_xgb:
        tiered = np.where(df["tier"] == "A", df["xgb_q75"].astype(float), df["xgb"].astype(float))
        result["xgboost_tiered"] = error_metrics(df["actual"], tiered)
        a = df[df["tier"] == "A"]
        # Calibration: the 75th-percentile model under-covers on short histories. The shift (in units of each item's
        # 28-day average) that makes the backtest cover 75% of days is applied to Tier A forecasts.
        shift = None
        if len(a) >= TIER_A_MIN_CALIBRATION_POINTS:
            shift = float(np.quantile((a["actual"] - a["xgb_q75"].astype(float)) / a["scale"], TIER_ALPHA["A"]))
            shift = float(min(max(shift, -TIER_A_MAX_SHIFT), TIER_A_MAX_SHIFT))
        calibrated = (a["xgb_q75"].astype(float) + (shift or 0.0) * a["scale"]).clip(lower=0)
        result["tier_a"] = {
            "alpha": TIER_ALPHA["A"],
            "items": int(a["item"].nunique()),
            "points": int(len(a)),
            # share of days on which the forecast covered actual demand (no stockout if prepped to forecast)
            "coverage_q75": _coverage(a["actual"], a["xgb_q75"]),
            "coverage_median": _coverage(a["actual"], a["xgb"]),
            "calibration_shift": None if shift is None else round(shift, 4),
            "coverage_calibrated": _coverage(a["actual"], calibrated) if shift is not None else None,
            "q75": error_metrics(a["actual"], a["xgb_q75"].astype(float)),
        }
    by_item = {}
    for item, g in df.groupby("item"):
        by_item[item] = {
            "seasonal_naive": error_metrics(g["actual"], g["naive"]),
            "weekday_average": error_metrics(g["actual"], g["wavg"]),
            "xgboost": error_metrics(g["actual"], g["xgb"].astype(float)) if has_xgb else None,
            "tier": g["tier"].iloc[-1],
        }
    result["by_item"] = by_item
    result["_frame"] = df  # used for intervals; stripped before persisting
    return result


BASELINE_LABEL = {"seasonal_naive": "same weekday last week", "weekday_average": "average of the last 4 same weekdays"}


def choose_method(bt: dict, baselines: Optional[Tuple[str, ...]] = None) -> Tuple[str, str]:
    """Lowest backtest WAPE among XGBoost and the baselines. XGBoost has to beat the best baseline to be used."""
    if not bt.get("available"):
        return "seasonal_naive", "Backtest not possible yet; using same-weekday-last-week baseline."
    base = {m: (bt.get(m) or {}).get("wape") for m in (baselines or BASELINES) if m in BASELINES}
    base = {m: w for m, w in base.items() if w is not None}
    if not base:
        return "seasonal_naive", "Backtest not possible yet; using same-weekday-last-week baseline."
    best = min(base, key=lambda m: (base[m], m != "seasonal_naive"))
    bw = base[best]
    xgb = bt.get("xgboost")
    if not xgb or xgb["wape"] is None:
        return best, f"Not enough training rows for XGBoost; using the {BASELINE_LABEL[best]} baseline ({bw:.1%} WAPE)."
    if xgb["wape"] < bw:
        return "xgboost", f"XGBoost backtest WAPE {xgb['wape']:.1%} beat the best baseline ({BASELINE_LABEL[best]}, {bw:.1%})."
    return best, f"Baseline ({BASELINE_LABEL[best]}) backtest WAPE {bw:.1%} was not beaten by XGBoost ({xgb['wape']:.1%})."


def residual_quantiles(bt: dict, method: str) -> Optional[Tuple[float, float]]:
    df = bt.get("_frame")
    if df is None:
        return None
    col = METHOD_COLUMN.get(method, "naive")
    d = df.dropna(subset=[col])
    if len(d) < MIN_RESIDUALS_FOR_INTERVAL:
        return None
    scaled = (d["actual"] - d[col].astype(float)) / d["scale"]
    return float(np.quantile(scaled, 0.10)), float(np.quantile(scaled, 0.90))


# ---------------------------------------------------------------------------
# Main entry point
# ---------------------------------------------------------------------------

def _sufficiency(n: int) -> str:
    if n >= SUFFICIENT_ITEM_DAYS:
        return "sufficient"
    if n >= LIMITED_ITEM_DAYS:
        return "limited"
    return "insufficient"


def daypart_shares(sales: pd.DataFrame, item: str, last: date) -> Dict[str, float]:
    d = sales[(sales["menu_item_name"] == item)]
    d = d[pd.to_datetime(d["sale_date"]).dt.date > last - timedelta(days=56)]
    if d.empty or "daypart" not in d.columns:
        return {"all_day": 1.0}
    tot = d.groupby(d["daypart"].fillna("all_day"))["quantity"].sum()
    if tot.sum() <= 0:
        return {"all_day": 1.0}
    return {k: round(float(v / tot.sum()), 4) for k, v in tot.items()}


def prepare(sales: pd.DataFrame, ctx: Optional[ForecastContext] = None):
    """Clean demand and build the daily matrices. Returns (cleaning result, _Data)."""
    ctx = ctx or ForecastContext()
    cleaning = clean_demand(sales, ctx.depletion, ctx.hourly)
    qty, price, open_days = build_daily_matrix(cleaning.sales)
    data = _Data(qty=qty, price=price, open_days=open_days,
                 promos=PromoBook(cleaning.sales, qty, price, ctx), imputed=cleaning.imputed_cells(),
                 days=DayContext(ctx.weather),
                 level_skip=np.array(sorted(d.toordinal() for d in ctx.level_skip_days)) if ctx.level_skip_days else None)
    return cleaning, data


def forecast_location(sales: pd.DataFrame, start: date, horizon_days: int,
                      context: Optional[ForecastContext] = None, method: Optional[str] = None) -> ForecastOutput:
    """
    sales: DataFrame[sale_date, menu_item_name, quantity, (daypart), (revenue), (on_promotion)]
    start: first forecast date (normally tomorrow in the location's time zone)
    context: substitution groups, planned promos, ingredient stockout dates, hourly sales (all optional)
    method: use this method without a backtest (the per-channel forecasts reuse the method the total's backtest
            chose; they are reconciled to the total anyway, so a second backtest per channel adds time, not accuracy)
    """
    context = context or ForecastContext()
    closures = context.closures or {}
    if sales is not None and not sales.empty and closures:
        # A day the store was closed (or closed early) says nothing about demand: leave it out of training
        sd = pd.to_datetime(sales["sale_date"]).dt.date
        sales = sales[~sd.isin(set(closures))]
    if sales is None or sales.empty:
        return ForecastOutput(method="none", reason="No item sales recorded for this location.",
                              history_days=0, horizon_days=horizon_days, horizon_note=None, metrics={})

    cleaning, data = prepare(sales, context)
    clean_sales = cleaning.sales
    qty, price, open_days = data.qty, data.price, data.open_days
    history_days = len(open_days)
    horizon_note = None
    if horizon_days > 14 and history_days < MIN_DAYS_FOR_30_DAY_HORIZON:
        horizon_note = (f"Horizon limited to 14 days: {history_days} days of history, "
                        f"{MIN_DAYS_FOR_30_DAY_HORIZON} needed for 30-day forecasts.")
        horizon_days = 14

    origin = open_days[-1]
    # Targets are always strictly after the last observed day
    first_target = max(start, origin + timedelta(days=1))
    targets = [first_target + timedelta(days=i) for i in range(horizon_days)]
    closed = closed_weekdays(open_days)
    tiers = velocity_tiers(qty, origin)
    data.days.mark_targets(targets)

    models = None
    train = pd.DataFrame()
    if history_days < MIN_DAYS_FOR_MODEL:
        method, reason, bt, q = "cold_start", (
            f"Only {history_days} days of sales history ({MIN_DAYS_FOR_MODEL} needed for a model). "
            "Using each item's median daily sales; treat as a starting point."
        ), {"available": False}, None
    else:
        if method in METHOD_COLUMN:
            bt, reason = {"available": False}, f"Same method as the total forecast ({method})."
        else:
            bt = backtest(data)
            method, reason = choose_method(bt, context.baselines)
        if method == "xgboost":
            train = _training_rows(data, origin, max(horizon_days, BACKTEST_HORIZON))
            models = _fit_models(train)
            if models is None:
                method, reason = choose_method({**bt, "xgboost": None}, context.baselines)
        q = residual_quantiles(bt, method)
    tier_a_shift = ((bt.get("tier_a") or {}).get("calibration_shift") or 0.0) if method == "xgboost" else 0.0

    by_reason: Dict[str, int] = {}
    for r in cleaning.records:
        by_reason[r["reason"]] = by_reason.get(r["reason"], 0) + 1
    metrics = {k: v for k, v in bt.items() if k != "_frame"}
    metrics["cleaning"] = {"imputed_cells": len(cleaning.records), "imputed_item_days": len(data.imputed),
                           "by_reason": by_reason,
                           "imputed_training_rows": int(train["was_imputed"].sum()) if len(train) else 0}
    metrics["quantile"] = {"tier_alpha": TIER_ALPHA, "applies": method == "xgboost"}
    metrics["tier_counts"] = {t: sum(1 for v in tiers.values() if v["tier"] == t) for t in "ABC"}
    metrics["weather"] = data.days.summary(targets)

    # Data quality: recent open days with no sales at all, and the store's own closures
    from app.ml import forecast_quality as fq
    missing = fq.missing_open_days(open_days, closed, closures)
    metrics["data_quality"] = {"missing_recent_days": [d.isoformat() for d in missing],
                               "closures_excluded": sum(1 for d in closures if d <= origin),
                               "future_closures": sorted(d.isoformat() for d in closures if d in set(targets))}
    # Backtest errors of the chosen method, in units of each item's 28-day average: any service level is
    # median + that quantile of the item-day errors (empirical, so it matches how the model actually missed)
    resid = None
    frame = bt.get("_frame") if isinstance(bt, dict) else None
    if frame is not None and method in METHOD_COLUMN:
        col = METHOD_COLUMN[method]
        d = frame.dropna(subset=[col])
        if len(d) >= MIN_RESIDUALS_FOR_INTERVAL:
            resid = ((d["actual"] - d[col].astype(float)) / d["scale"]).to_numpy(float)
    sl_used = 0
    centers_by_item: Dict[str, List[float]] = {}      # expected demand per item and target day (for share_buffers)

    out = ForecastOutput(method=method, reason=reason, history_days=history_days,
                         horizon_days=horizon_days, horizon_note=horizon_note, metrics=metrics,
                         imputations=cleaning.records, tiers=tiers,
                         days=[data.days.info(t) for t in targets], weather=data.days.summary(targets))
    if method == "xgboost":
        out.training_rows = len(train)
        metrics["promo_calibration"] = models.lift
        metrics["holiday_calibration"] = models.holiday

    imputed_by_item: Dict[str, Set[date]] = {}
    for d, item in data.imputed:
        imputed_by_item.setdefault(item, set()).add(d)

    for item in qty.columns:
        s, p = qty[item], price[item]
        stats = origin_stats(s, p, origin, data.level_skip)
        n = len(stats["hist"])
        if n == 0:
            out.skipped_items.append(item)
            continue
        suff = _sufficiency(n)
        item_avg = float(stats["hist"].mean()) if n else 0.0
        tier = tiers.get(item, {}).get("tier", "C")
        alpha = TIER_ALPHA[tier]
        group = data.promos.group.get(item)
        imp_days = imputed_by_item.get(item, set())
        item_ctx = {"tier": tier, "group": group, "imputed_days": len(imp_days),
                    "imputed_recent": sum(1 for d in imp_days if d > origin - timedelta(days=28)),
                    "hist_promo_days": data.promos.hist_promo_days.get(item, 0),
                    "promo_lift": (models.lift.get(item, {}) if models is not None else {})}

        promo_feats = {t: data.promos.features(item, t) for t in targets}
        day_feats = {t: data.days.features(t) for t in targets}
        xgb_med, xgb_q, promo_effect, weather_effect, holiday_effect = {}, {}, {}, {}, {}
        if method == "xgboost" and suff != "insufficient":
            open_targets = [t for t in targets if t.weekday() not in closed]
            if open_targets:
                f = pd.DataFrame([target_features(stats, origin, t, promo_feats[t], day_feats[t]) for t in open_targets])
                xgb_med = dict(zip(open_targets, models.predict(0.50, item, f)))
                xgb_q = dict(zip(open_targets, models.predict(alpha, item, f)))
                if tier == "A" and tier_a_shift:
                    scale_a = max(stats["mean_28"] if not np.isnan(stats["mean_28"]) else 1.0, 1.0)
                    xgb_q = {t: max(0.0, float(v) + tier_a_shift * scale_a) for t, v in xgb_q.items()}
                # Promo effect shown to the manager = forecast with the promos vs the same day without them
                promo_rows = (f["own_promo"] > 0) | (f["active_promo_in_group_count"] > 0)
                if promo_rows.any():
                    f0 = f[promo_rows].copy()
                    f0[["own_promo", "active_promo_in_group_count", "group_max_discount_pct"]] = 0
                    base0 = models.predict(0.50, item, f0)
                    for t, b0 in zip([t for t, m in zip(open_targets, promo_rows) if m], base0):
                        promo_effect[t] = (float(xgb_med[t]) / b0 - 1.0) if b0 > 0 else None
                # Weather effect = forecast vs the same day at the store's seasonal norm; holiday effect = vs no holiday
                widx = [i for i, t in enumerate(open_targets) if data.days.notable_weather(t) and data.days.typical(t)]
                if widx:
                    fw = f.iloc[widx].copy()
                    for k in WEATHER_FEATURES:
                        fw[k] = [data.days.typical(open_targets[i])[k] for i in widx]
                    for t, b0 in zip([open_targets[i] for i in widx], models.predict(0.50, item, fw)):
                        weather_effect[t] = (float(xgb_med[t]) / b0 - 1.0) if b0 > 0 else None
                hidx = [i for i, t in enumerate(open_targets) if day_feats[t]["is_holiday"] or day_feats[t]["is_holiday_eve"]]
                if hidx:
                    fh = f.iloc[hidx].copy()
                    fh[HOLIDAY_FEATURES] = 0
                    for t, b0 in zip([open_targets[i] for i in hidx], models.predict(0.50, item, fh)):
                        holiday_effect[t] = (float(xgb_med[t]) / b0 - 1.0) if b0 > 0 else None

        preds, lows, highs, expl, centers = [], [], [], [], []
        item_alpha = None
        sl = (context.service_levels or {}).get(_key(item)) if method in METHOD_COLUMN else None
        sl = sl if (sl and resid is not None and suff != "insufficient") else None
        if sl:
            sl_used += 1
        bt_item = ((bt.get("by_item") or {}).get(item) or {}) if isinstance(bt, dict) else {}
        item_wape = ((bt_item.get(method if method in METHOD_COLUMN else "seasonal_naive") or {}).get("wape"))
        recent = stats["hist"].iloc[-7:] if n else None
        stale = bool(n >= 14 and recent is not None and float(recent.sum()) == 0 and item_avg > 0)
        for t in targets:
            if t in closures:
                preds.append(0.0); lows.append(0.0); highs.append(0.0); centers.append(0.0)
                expl.append({"closed": True, "note": f"Store closed: {closures[t] or 'closure entered by a manager'}.",
                             "action": "Nothing to prep.", "reliability": {"level": "high", "score": 100, "reasons": []}})
                continue
            if t.weekday() in closed:
                preds.append(0.0); lows.append(0.0); highs.append(0.0); centers.append(0.0)
                expl.append({"closed": True, "note": f"No sales recorded on {t.strftime('%A')}s in the last 8 weeks."})
                continue
            center = None
            if method == "cold_start" or suff == "insufficient":
                yhat = float(stats["hist"].median())
                item_method = "cold_start"
            elif method == "xgboost":
                center = float(xgb_med[t])
                yhat = float(xgb_q[t])
                item_method = "xgboost"
                item_alpha = alpha
                if sl:
                    # Cost-based service level replaces the fixed tier level for dishes with known costs
                    scale_s = max(stats["mean_28"] if not np.isnan(stats["mean_28"]) else 1.0, 1.0)
                    yhat = max(0.0, center + float(np.quantile(resid, sl["alpha"])) * scale_s)
                    item_alpha = sl["alpha"]
            else:
                fn = BASELINES.get(method, BASELINES["seasonal_naive"])[1]
                yhat = fn(stats, t)
                item_method = method if method in BASELINES else "seasonal_naive"
                if sl:
                    center = yhat
                    scale_s = max(stats["mean_28"] if not np.isnan(stats["mean_28"]) else 1.0, 1.0)
                    yhat = max(0.0, center + float(np.quantile(resid, sl["alpha"])) * scale_s)
                    item_alpha = sl["alpha"]

            lo = hi = None
            if q is not None and item_method != "cold_start":
                c = yhat if center is None else center
                scale = max(stats["mean_28"] if not np.isnan(stats["mean_28"]) else 1.0, 1.0)
                lo = max(0.0, c + q[0] * scale)
                hi = max(lo, c + q[1] * scale, yhat)
            preds.append(round(yhat, 2))
            centers.append(yhat if center is None else center)       # expected demand, before the buffer
            lows.append(None if lo is None else round(lo, 2))
            highs.append(None if hi is None else round(hi, 2))
            ex = _explain(item, t, stats, item_avg, yhat, lo, hi, suff, n, item_method,
                          {**item_ctx, "promo_effect": promo_effect.get(t), "service_level": sl,
                           "weather_effect": weather_effect.get(t), "holiday_effect": holiday_effect.get(t)},
                          promo_feats[t], center,
                          item_alpha if (item_method == "xgboost" or (sl and item_method in BASELINES)) else None,
                          data.days.info(t))
            ex["reliability"] = fq.reliability(n, item_wape, lo, hi, yhat, item_ctx["imputed_recent"],
                                               len(missing), item_method)
            warnings = []
            if missing:
                warnings.append(f"No sales recorded on {len(missing)} recent open day{'s' if len(missing) > 1 else ''} "
                                f"({', '.join(d.strftime('%d-%m-%Y') for d in missing[-3:])}). If the store was closed, "
                                "mark it closed; otherwise add the missing sales.")
            if stale:
                warnings.append("Not sold in the last 7 open days. If it is off the menu, remove it; "
                                "otherwise check that its sales are being recorded.")
            ex["warnings"] = warnings
            expl.append(ex)
        centers_by_item[item] = centers

        out.items.append(ItemResult(
            item=item, dates=targets, predicted=preds, lower=lows, upper=highs,
            sufficiency=suff, history_days=n, explanations=expl,
            daypart_share=daypart_shares(clean_sales, item, origin),
            velocity_tier=tier, quantile_alpha=item_alpha, substitution_group=group,
            imputed_days=len(imp_days), volume_28d=tiers.get(item, {}).get("volume_28d", 0.0),
        ))
    metrics["service_levels_used"] = sl_used
    metrics["shared_buffer"] = share_buffers(out.items, centers_by_item)
    return out


def share_buffers(items: List["ItemResult"], centers: Dict[str, List[float]]) -> dict:
    """
    Risk pooling across the day's dishes. Each dish's buffer (prep above its expected demand, from its service level)
    is sized as if that dish had to cover its own bad day alone. Guests switch dishes when one runs out, and not
    every dish has its busy day at once, so for the store the buffers add like independent errors:
        shared buffer = sqrt(sum of each dish's buffer squared)      (not the plain sum)
    It is split back in proportion to each dish's own buffer, so best-sellers still get most of it. Expected
    demand is not changed. Days with a single buffered dish are unchanged.
    Returns {"days": n, "kept_share": total buffer kept / total buffer before} for the run's metrics.
    """
    if not items:
        return {"days": 0, "kept_share": None}
    before = after = 0.0
    days = 0
    for j in range(len(items[0].dates)):
        rows = []
        for it in items:
            c = centers.get(it.item)
            if not c or j >= len(it.predicted) or it.predicted[j] is None or j >= len(c):
                continue
            b = max(0.0, float(it.predicted[j]) - float(c[j]))
            if b > 0:
                rows.append((it, float(c[j]), b))
        total = sum(b for _, _, b in rows)
        if len(rows) < 2 or total <= 0:
            continue
        pooled = math.sqrt(sum(b * b for _, _, b in rows))
        factor = pooled / total
        for it, c, b in rows:
            new = round(c + b * factor, 2)
            it.predicted[j] = new
            ex = it.explanations[j] if j < len(it.explanations) else None
            if isinstance(ex, dict):
                ex["shared_buffer"] = {"own_buffer": round(b, 2), "after_sharing": round(b * factor, 2)}
        before += total
        after += pooled
        days += 1
    return {"days": days, "kept_share": round(after / before, 3) if before else None}


def _explain(item, t, stats, item_avg, yhat, lo, hi, suff, n, method,
             item_ctx: Optional[dict] = None, promo: Optional[dict] = None,
             center: Optional[float] = None, alpha: Optional[float] = None,
             day_info: Optional[dict] = None) -> dict:
    item_ctx, promo = item_ctx or {}, promo or {}
    f = target_features(stats, t - timedelta(days=1), t)  # comparison values only
    hist = stats["hist"]
    same = hist[[d.weekday() == t.weekday() for d in hist.index]]
    drivers = []
    if item_avg > 0 and len(same) >= 2:
        effect = float(same.iloc[-8:].mean()) / item_avg - 1
        if abs(effect) >= 0.10:
            drivers.append(f"{t.strftime('%A')}s run {abs(effect):.0%} {'above' if effect > 0 else 'below'} this item's daily average.")
    if stats["price_ratio"] and abs(stats["price_ratio"] - 1) >= 0.05:
        drivers.append(f"Latest price is {stats['price_ratio'] - 1:+.0%} vs this item's usual price.")
    if not np.isnan(stats["mean_7"]) and not np.isnan(stats["mean_28"]) and stats["mean_28"] > 0:
        trend = stats["mean_7"] / stats["mean_28"] - 1
        if abs(trend) >= 0.10:
            drivers.append(f"Last 7 days are {abs(trend):.0%} {'up' if trend > 0 else 'down'} vs the 28-day average.")

    tags: List[str] = []
    effect = item_ctx.get("promo_effect")      # forecast with promos Ã· same day without them âˆ’ 1
    effect_txt = (f"; the forecast is {abs(effect):.0%} {'higher' if effect >= 0 else 'lower'} than the same day "
                  "without promos" if effect is not None and abs(effect) >= 0.01 else "")
    if promo.get("own_promo"):
        disc = promo.get("_own_discount") or 0.0
        what = f"{disc:.0%} off" if disc else "promotion"
        tags.append(f"Promo: {what}")
        days = ((item_ctx.get("promo_lift") or {}).get("own") or {}).get("days") or item_ctx.get("hist_promo_days", 0)
        if method == "xgboost" and days >= PROMO_MIN_DAYS:
            drivers.append(f"Planned {what}: lift learned from this item's {days} past promo days{effect_txt}.")
        else:
            drivers.append(f"Planned {what}: little promo history for this item, so the lift is uncertain. "
                           "Add a multiplier on the override if you expect a big jump.")
    sibs = promo.get("_siblings_on_promo") or []
    if sibs:
        group = item_ctx.get("group") or "same group"
        disc = promo.get("group_max_discount_pct") or 0.0
        shown = ", ".join(sibs[:3]) + (f" +{len(sibs) - 3} more" if len(sibs) > 3 else "")
        head = (f"{shown} {'is' if len(sibs) == 1 else 'are'} on promo"
                f"{f' (up to {disc:.0%} off)' if disc else ''} in the '{group}' group")
        if promo.get("own_promo"):
            drivers.append(f"{head}.")
        elif effect_txt:
            drivers.append(f"{head}, which pulls demand away from this item{effect_txt}.")
        else:
            drivers.append(f"{head}. No past promos in this group to measure how much demand it pulls from "
                           "this item yet, so the forecast is not lowered.")
        tags.append(f"Group promo: {len(sibs)} sibling{'s' if len(sibs) != 1 else ''}")
    # Holidays and weather. A day tag is always listed under day_tags (the /forecast header uses it); it also goes on
    # this item's chip when it is a holiday or when it moves this item's forecast by 3% or more.
    day_info = day_info or {}
    label = market_info(current_market())["holiday_label"]
    h_eff, w_eff = item_ctx.get("holiday_effect"), item_ctx.get("weather_effect")

    def _vs(e, what):
        return f"the forecast is {abs(e):.0%} {'higher' if e >= 0 else 'lower'} than {what}"
    if day_info.get("is_holiday") or day_info.get("is_holiday_eve"):
        nm = day_info.get("holiday_name") if day_info.get("is_holiday") else day_info.get("next_holiday_name")
        kind = label if day_info.get("is_holiday") else f"Day before {label}"
        if h_eff is not None and abs(h_eff) >= 0.02:
            drivers.append(f"{kind}: {nm}. Learned from past holidays in this store's history: "
                           f"{_vs(h_eff, 'the same day without the holiday')}.")
        else:
            drivers.append(f"{kind}: {nm}. Holiday history is limited, so the model has little to go on; "
                           "review this quantity.")
        tags.append(day_info["tags"][0] if day_info.get("tags") else f"Holiday: {nm}")
    wtag = next((x for x in day_info.get("tags", []) if x.startswith(("Rain", "Hot", "Cold"))), None)
    if wtag:
        wx = day_info.get("weather") or {}
        what = {"rain": "Rain expected", "hot": "Hot day", "cold": "Cold day"}.get(wx.get("kind"), "Weather")
        if w_eff is not None and abs(w_eff) >= 0.02:
            drivers.append(f"{what} ({wx.get('label', wtag)}): {_vs(w_eff, 'on a typical day this time of year')}.")
            if abs(w_eff) >= 0.03:
                tags.append(wtag)
        elif method == "xgboost":
            drivers.append(f"{what} ({wx.get('label', wtag)}): little effect on this item in past weather.")
        else:
            drivers.append(f"{what} ({wx.get('label', wtag)}). This forecast method does not adjust for weather.")
    if item_ctx.get("imputed_recent"):
        k = item_ctx["imputed_recent"]
        drivers.append(f"{k} sold-out day{'s' if k != 1 else ''} in the last 4 weeks "
                       "{} counted at estimated demand, not recorded sales.".format("were" if k != 1 else "was"))
        tags.append(f"Stockouts filled: {k}")
    sl = item_ctx.get("service_level")
    if sl and alpha and center is not None:
        keep = "keeps to tomorrow, so most of a leftover is used" if sl["keeps_overnight"] else "doesn't keep overnight"
        from app.markets import format_money
        cur = market_info(current_market())["currency"]
        drivers.append(f"Prep set at the {alpha:.0%} demand level (middle estimate {center:.0f}): running out loses "
                       f"{format_money(sl['shortage_cost'], cur)} of profit per serving, a leftover costs "
                       f"{format_money(sl['overage_cost'], cur)} ({keep}).")
    elif alpha and alpha > 0.5 and center is not None:
        drivers.append(f"Top 20% Hero: set at the {alpha:.0%} demand level (median estimate {center:.0f}) "
                       "so this item runs out less often.")

    if lo is not None:
        confidence = f"80% of past errors would put actual sales between {lo:.0f} and {hi:.0f}."
    else:
        confidence = "No range shown: not enough backtest history to estimate one reliably."

    prep = int(np.ceil(yhat))
    if method == "cold_start":
        action = f"Prep about {prep}. Based on only {n} days of sales, so watch the first services closely."
    elif hi is not None and hi > yhat * 1.3:
        action = f"Prep {prep}; have ingredients ready to make up to {int(np.ceil(hi))} if demand runs high."
    else:
        action = f"Prep {prep}."

    tier = item_ctx.get("tier")
    return {
        "comparison": {
            "same_day_last_week": None if not len(same) else float(same.iloc[-1]),
            "same_weekday_4w_avg": round(f["same_dow_mean_4w"], 1) if not np.isnan(f["same_dow_mean_4w"]) else None,
            "avg_28_day": round(stats["mean_28"], 1) if not np.isnan(stats["mean_28"]) else None,
        },
        "drivers": drivers,
        "model_tags": tags,
        "day_tags": day_info.get("tags", []),
        "confidence": confidence,
        "data_sufficiency": suff,
        "history_days": n,
        "method": method,
        "action": action,
        "velocity_tier": tier,
        "tier_label": TIER_LABEL.get(tier) if tier else None,
        "quantile_alpha": alpha,
        "median_qty": None if center is None else round(center, 2),
        "substitution_group": item_ctx.get("group"),
        "imputed_days": item_ctx.get("imputed_days", 0),
        "promo": {"effect_pct": None if effect is None else round(effect, 3),
                  "own_promo": int(promo.get("own_promo", 0)),
                  "active_promo_in_group_count": int(promo.get("active_promo_in_group_count", 0)),
                  "group_max_discount_pct": float(promo.get("group_max_discount_pct", 0.0))},
    }
