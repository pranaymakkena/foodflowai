"""
Item-level sales entry and demand forecasting.

  POST /sales/items                 manual entry (one or many rows)
  GET  /sales/items                 list item sales
  POST /forecast/generate           train + backtest + forecast, stores a versioned run
  GET  /forecast                    latest stored forecasts for a location
  GET  /forecast/accuracy           forecast vs actual for past dates
  GET  /forecast/runs               model versions and their backtest metrics
"""
import json
from datetime import date, timedelta
from typing import List, Optional

import pandas as pd
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.database import get_db
from app.middleware import CurrentUser, RoleRequired
from app.ml.item_forecast import (NOT_USED, TIER_ALPHA, TIER_LABEL, ForecastContext, error_metrics, forecast_location,
                                  prepare, velocity_tiers)
from app.ml import channel_forecast as cf
from app.analogs import apply_analogs
from app.channel_mix import ALL, CHANNEL_LABEL, location_mix, public_mix, share_for, valid_channel
from app.forecast_context import build_context, substitution_groups
from app.ml.day_context import DayContext
from app.models.db_models import (
    DemandImputation, ForecastJob, ForecastRun, ItemForecast, ItemSale, Location, LocationWeatherDaily, Menu, MenuItem,
    User, AuditLog,
)
from app.demand_adjust import effective_forecasts
from app.markets import org_market, use_market, use_region
from app.us_calendar import local_today

router = APIRouter(tags=["forecast"])

DAYPARTS = {"breakfast", "lunch", "dinner", "late_night", "all_day"}


from app.access import get_location_or_404, require_feature  # noqa: E402



# ---------------------------------------------------------------------------
# Item sales
# ---------------------------------------------------------------------------

class ItemSaleIn(BaseModel):
    sale_date: date
    menu_item_name: str = Field(min_length=1, max_length=200)
    quantity: float = Field(ge=0)
    daypart: str = "all_day"
    revenue: Optional[float] = Field(default=None, ge=0)
    on_promotion: bool = False
    channel: str = "ALL"      # ALL (no breakdown) | DINE_IN | PICKUP | DELIVERY_3PD

    @field_validator("channel")
    @classmethod
    def _channel(cls, v):
        return valid_channel(v)

    @field_validator("daypart")
    @classmethod
    def _daypart(cls, v):
        v = (v or "all_day").strip().lower()
        if v not in DAYPARTS:
            raise ValueError(f"daypart must be one of {sorted(DAYPARTS)}")
        return v


class ItemSalesBatch(BaseModel):
    location_id: int
    rows: List[ItemSaleIn] = Field(min_length=1, max_length=500)
    replace_existing: bool = False   # overwrite matching date/item/daypart instead of skipping


@router.post("/sales/items")
def add_item_sales(
    req: ItemSalesBatch,
    current_user: User = Depends(RoleRequired("owner", "admin", "manager", "kitchen_staff")),
    db: Session = Depends(get_db),
):
    get_location_or_404(db, current_user, req.location_id)
    created = updated = skipped = 0
    for r in req.rows:
        name = r.menu_item_name.strip()
        existing = db.query(ItemSale).filter(
            ItemSale.organization_id == current_user.organization_id,
            ItemSale.location_id == req.location_id,
            ItemSale.sale_date == r.sale_date,
            ItemSale.daypart == r.daypart,
            ItemSale.channel == r.channel,
            func.lower(ItemSale.menu_item_name) == name.lower(),
        ).first()
        if existing:
            if req.replace_existing:
                existing.quantity = r.quantity
                existing.revenue = r.revenue
                existing.on_promotion = r.on_promotion
                updated += 1
            else:
                skipped += 1
            continue
        db.add(ItemSale(
            organization_id=current_user.organization_id, location_id=req.location_id,
            sale_date=r.sale_date, daypart=r.daypart, menu_item_name=name,
            quantity=r.quantity, revenue=r.revenue, on_promotion=r.on_promotion, channel=r.channel, source="manual",
        ))
        db.flush()
        created += 1
    db.commit()
    return {"created": created, "updated": updated, "skipped_duplicates": skipped}


@router.get("/sales/items")
def list_item_sales(
    location_id: int,
    days: int = 30,
    current_user: User = Depends(CurrentUser()),
    db: Session = Depends(get_db),
):
    loc = get_location_or_404(db, current_user, location_id)
    since = local_today(loc.timezone) - timedelta(days=min(max(days, 1), 730))
    rows = db.query(ItemSale).filter(
        ItemSale.organization_id == current_user.organization_id,
        ItemSale.location_id == location_id,
        ItemSale.sale_date >= since,
    ).order_by(ItemSale.sale_date.desc()).limit(2000).all()
    return [{
        "id": r.id, "sale_date": r.sale_date.isoformat(), "daypart": r.daypart,
        "menu_item_name": r.menu_item_name, "quantity": r.quantity, "revenue": r.revenue,
        "channel": r.channel, "source": r.source,
    } for r in rows]


# ---------------------------------------------------------------------------
# Forecast generation
# ---------------------------------------------------------------------------

class GenerateRequest(BaseModel):
    location_id: int
    horizon_days: int = Field(default=7, ge=1, le=30)


def _sales_frame(db: Session, org_id: int, location_id: int, with_channel: bool = False) -> pd.DataFrame:
    cols = [ItemSale.sale_date, ItemSale.menu_item_name, ItemSale.daypart, ItemSale.quantity, ItemSale.revenue,
            ItemSale.on_promotion] + ([ItemSale.channel] if with_channel else [])
    rows = db.query(*cols).filter(
        ItemSale.organization_id == org_id,
        ItemSale.location_id == location_id,
    ).all()
    names = ["sale_date", "menu_item_name", "daypart", "quantity", "revenue", "on_promotion"] + (["channel"] if with_channel else [])
    return pd.DataFrame(rows, columns=names)


def _channel_forecasts(db: Session, org_id: int, loc, run_id: int, out, ctx, start: date, horizon: int,
                       market: str) -> dict:
    """Forecast each channel on its own history and store it reconciled to the total (app.ml.channel_forecast)."""
    sales = _sales_frame(db, org_id, loc.id, with_channel=True)
    today = local_today(loc.timezone)
    info = {**cf.readiness(sales, today), "channels": {}}
    if not info["ready"] or out.method == "analog":
        return info
    totals = {(d, it.item.strip().lower()): p for it in out.items for d, p in zip(it.dates, it.predicted)}
    names = {it.item.strip().lower(): it.item for it in out.items}
    raw = {}
    ctx_c = ForecastContext(groups=ctx.groups, future_promos=ctx.future_promos, depletion=ctx.depletion,
                            hourly=None, weather=ctx.weather, closures=ctx.closures,
                            level_skip_days=ctx.level_skip_days)
    with use_market(market), use_region(loc.state):
        for ch, frame in cf.channel_frames(sales, today).items():
            if frame.empty:
                continue
            oc = forecast_location(frame, start, horizon, ctx_c, method=out.method)
            if oc.method == "none":
                continue
            raw[ch] = {(d, i.item.strip().lower()): p for i in oc.items for d, p in zip(i.dates, i.predicted)}
            info["channels"][ch] = {"method": oc.method, "items": len(oc.items),
                                    "backtest_wape": (oc.metrics.get(oc.method) or {}).get("wape")}
    rec = cf.reconcile(totals, raw)
    for (d, k), per in rec.items():
        for ch, q in per.items():
            db.add(ItemForecast(
                organization_id=org_id, location_id=loc.id, forecast_run_id=run_id, forecast_date=d,
                menu_item_name=names.get(k, k), channel=ch, predicted_qty=q, method="channel_model",
                explanation=json.dumps({"channel_model": True, "raw_qty": round(raw.get(ch, {}).get((d, k), 0.0), 2),
                                        "total_qty": totals[(d, k)]}),
            ))
    info["reconciled_items"] = len({k for _, k in rec})
    return info


def _save_imputations(db: Session, org_id: int, location_id: int, run_id: int, records: List[dict]) -> None:
    """Replace this location's stockout imputations with the ones used for this run."""
    db.query(DemandImputation).filter(
        DemandImputation.organization_id == org_id, DemandImputation.location_id == location_id,
    ).delete(synchronize_session=False)
    for r in records:
        db.add(DemandImputation(
            organization_id=org_id, location_id=location_id, sale_date=r["sale_date"], daypart=r["daypart"],
            menu_item_name=r["menu_item_name"], sold_qty=r["sold_qty"], imputed_qty=r["imputed_qty"],
            reason=r["reason"], detail=json.dumps(r.get("detail") or {}, default=str), was_imputed=True,
            forecast_run_id=run_id,
        ))


JOB_STALE_MINUTES = 15       # a job still "running" after this long died with its worker


def _job_out(j: ForecastJob) -> dict:
    return {"job_id": j.id, "location_id": j.location_id, "status": j.status, "created_at": j.created_at,
            "started_at": j.started_at, "finished_at": j.finished_at, "error": j.error,
            "result": json.loads(j.result) if j.result else None}


def _run_job(job_id: int) -> None:
    """Background task: run one forecast job in its own session and store the response or the error."""
    from datetime import datetime, timezone
    from app.database import SessionLocal
    db = SessionLocal()
    try:
        job = db.query(ForecastJob).filter(ForecastJob.id == job_id).first()
        if job is None or job.status != "queued":
            return
        job.status, job.started_at = "running", datetime.now(timezone.utc)
        db.commit()
        user = db.query(User).filter(User.id == job.user_id).first()
        try:
            result = _generate(db, user, GenerateRequest(location_id=job.location_id, horizon_days=job.horizon_days))
            job = db.query(ForecastJob).filter(ForecastJob.id == job_id).first()
            job.status, job.result = "done", json.dumps(result, default=str)
        except HTTPException as exc:
            db.rollback()
            job = db.query(ForecastJob).filter(ForecastJob.id == job_id).first()
            job.status, job.error = "error", str(exc.detail)
        except Exception as exc:                               # keep the worker alive; show a readable error
            db.rollback()
            import logging
            logging.getLogger("uvicorn.error").exception("[Forecast] job %s failed", job_id)
            job = db.query(ForecastJob).filter(ForecastJob.id == job_id).first()
            job.status, job.error = "error", f"Forecast failed ({type(exc).__name__}). Try again."
        job.finished_at = datetime.now(timezone.utc)
        db.commit()
    finally:
        db.close()


@router.post("/forecast/generate")
def generate_forecast(
    req: GenerateRequest,
    background_tasks: BackgroundTasks,
    background: bool = False,
    current_user: User = Depends(RoleRequired("owner", "admin", "manager")),
    _plan: User = Depends(require_feature("forecasting")),
    db: Session = Depends(get_db),
):
    """
    Train, backtest and forecast. With ?background=true the work runs after the response and the call returns a job
    to poll (GET /forecast/jobs/{id}); large locations take tens of seconds, which is too long to hold a request open.
    """
    if not background:
        return _generate(db, current_user, req)
    from datetime import datetime, timezone
    loc = get_location_or_404(db, current_user, req.location_id)
    now = datetime.now(timezone.utc)
    busy = db.query(ForecastJob).filter(ForecastJob.organization_id == current_user.organization_id,
                                        ForecastJob.location_id == loc.id,
                                        ForecastJob.status.in_(("queued", "running"))).all()
    for j in busy:
        started = j.started_at or j.created_at
        if started is not None and started.tzinfo is None:
            started = started.replace(tzinfo=timezone.utc)
        if started is not None and now - started > timedelta(minutes=JOB_STALE_MINUTES):
            j.status, j.error, j.finished_at = "error", "The forecast stopped before finishing. Try again.", now
        else:
            db.commit()
            return _job_out(j)                     # already running for this location: follow that one
    job = ForecastJob(organization_id=current_user.organization_id, location_id=loc.id, user_id=current_user.id,
                      horizon_days=req.horizon_days, status="queued")
    db.add(job)
    db.commit()
    db.refresh(job)
    background_tasks.add_task(_run_job, job.id)
    return _job_out(job)


@router.get("/forecast/jobs/{job_id}")
def forecast_job(job_id: int, current_user: User = Depends(CurrentUser()), db: Session = Depends(get_db)):
    j = db.query(ForecastJob).filter(ForecastJob.id == job_id,
                                     ForecastJob.organization_id == current_user.organization_id).first()
    if j is None:
        raise HTTPException(status_code=404, detail="Forecast job not found")
    get_location_or_404(db, current_user, j.location_id)
    return _job_out(j)


def _generate(db: Session, current_user: User, req: GenerateRequest) -> dict:
    loc = get_location_or_404(db, current_user, req.location_id)
    # Forecast from today, so the morning prep list has a forecast for the day it is cooked for. Any sales already
    # entered for today are left out of training (a part-day would look like a slow day).
    start = local_today(loc.timezone)
    sales = _sales_frame(db, current_user.organization_id, loc.id)
    if not sales.empty:
        sales = sales[sales["sale_date"] < start]
    horizon_end = start + timedelta(days=req.horizon_days + 14)
    ctx = build_context(db, current_user.organization_id, loc.id, start, horizon_end, include_weather=True,
                        include_service_levels=True)
    market = org_market(db, current_user.organization_id)
    with use_market(market), use_region(loc.state):
        out = forecast_location(sales, start, req.horizon_days, ctx)
        targets = out.items[0].dates if out.items else [start + timedelta(days=i) for i in range(req.horizon_days)]
        if out.days:
            day_infos = {date.fromisoformat(d["date"]): d for d in out.days}
        else:
            dc = DayContext(ctx.weather)
            dc.mark_targets(targets)
            day_infos = {t: dc.info(t) for t in targets}
            out.weather = dc.summary(targets)

        def _compute(other_id: int):
            """Fresh forecast for another store, for analogs whose stored forecast does not cover these days."""
            other = _sales_frame(db, current_user.organization_id, other_id)
            if other.empty:
                return None
            octx = build_context(db, current_user.organization_id, other_id, start, horizon_end, include_weather=True)
            res = forecast_location(other, start, req.horizon_days, octx)
            return None if res.method == "none" else res

        # New store / new item: below 28 days of sales, forecast from the analog store or item x its scale factor
        analog_out = apply_analogs(db, current_user.organization_id, loc,
                                   None if out.method == "none" else out, start, req.horizon_days, _compute, day_infos)
    if analog_out is not None:
        weather_summary = out.weather
        out = analog_out
        if not out.days:
            out.days = [day_infos[t] for t in sorted(day_infos)]
        if not out.weather:
            out.weather = weather_summary

    if out.method == "none" or (out.method == "analog" and not out.items):
        return {
            "location_id": loc.id, "method": "none", "reason": out.reason or "No item sales recorded for this location.",
            "items": [], "next_step": "Import item-level sales or enter them manually to get forecasts.",
        }

    last_version = db.query(func.max(ForecastRun.version)).filter(
        ForecastRun.organization_id == current_user.organization_id,
        ForecastRun.location_id == loc.id,
    ).scalar() or 0
    run = ForecastRun(
        organization_id=current_user.organization_id, location_id=loc.id,
        version=last_version + 1, method_selected=out.method,
        history_days=out.history_days, items_count=len(out.items),
        training_rows=out.training_rows,
        metrics=json.dumps({"reason": out.reason, "backtest": out.metrics, "features_not_used": _not_used(out),
                            "weather": out.weather}),
    )
    db.add(run)
    db.flush()
    _save_imputations(db, current_user.organization_id, loc.id, run.id, out.imputations)

    # Replace any not-yet-happened forecasts for this location; past ones are kept for accuracy tracking
    first_date = out.items[0].dates[0] if out.items else start
    db.query(ItemForecast).filter(
        ItemForecast.organization_id == current_user.organization_id,
        ItemForecast.location_id == loc.id,
        ItemForecast.forecast_date >= first_date,
    ).delete(synchronize_session=False)

    for it in out.items:
        for d, p, lo, hi, ex in zip(it.dates, it.predicted, it.lower, it.upper, it.explanations):
            db.add(ItemForecast(
                organization_id=current_user.organization_id, location_id=loc.id,
                forecast_run_id=run.id, forecast_date=d, menu_item_name=it.item,
                predicted_qty=p, lower_qty=lo, upper_qty=hi,
                method=ex.get("method", out.method), data_sufficiency=it.sufficiency,
                explanation=json.dumps({**ex, "daypart_share": it.daypart_share, "analog": it.analog,
                                        "velocity_tier": it.velocity_tier,
                                        "tier_label": TIER_LABEL.get(it.velocity_tier),
                                        "quantile_alpha": ex.get("quantile_alpha"),
                                        "substitution_group": it.substitution_group,
                                        "imputed_days": it.imputed_days}),
            ))
    channel_info = _channel_forecasts(db, current_user.organization_id, loc, run.id, out, ctx, start,
                                      req.horizon_days, market)
    m = json.loads(run.metrics)
    m["channel_models"] = channel_info
    run.metrics = json.dumps(m, default=str)
    db.add(AuditLog(organization_id=current_user.organization_id, user_id=current_user.id,
                    action="generate_forecast", entity_type="ForecastRun", entity_id=run.id))
    db.commit()

    # Active promo / spike overrides apply after the model
    last_date = max((d for it in out.items for d in it.dates), default=first_date)
    from app.channel_mix import model_shares
    mshares = model_shares(db, current_user.organization_id, loc.id, first_date, last_date)
    adjusted = {(e["date"], e["menu_item_name"].strip().lower()): e
                for e in effective_forecasts(db, current_user.organization_id, loc.id, first_date, last_date)}

    return {
        "location_id": loc.id,
        "forecast_run_id": run.id,
        "model_version": run.version,
        "method": out.method,
        "reason": out.reason,
        "history_days": out.history_days,
        "horizon_days": out.horizon_days,
        "horizon_note": out.horizon_note,
        "backtest": out.metrics,
        "features_not_used": _not_used(out),
        "channel_models": channel_info,
        "weather": out.weather,
        "days_context": out.days,
        "skipped_items": out.skipped_items,
        "imputed_cells": len(out.imputations),
        "tier_counts": out.metrics.get("tier_counts"),
        # Forecasts are total demand. Each item's dine-in / pickup / 3PD share (for the channel filter) comes from its
        # last 8 weeks of channel-tagged POS sales; unavailable until a POS has tagged some.
        "channel_mix": public_mix(location_mix(db, current_user.organization_id, loc.id, local_today(loc.timezone)),
                                  [it.item for it in out.items]),
        "items": [_with_channel_shares(_item_payload(it, adjusted), mshares) for it in out.items],
    }


def _with_channel_shares(payload: dict, mshares: dict) -> dict:
    """Per day: the reconciled channel-model split, when the channel models cover that item and day."""
    k = payload["menu_item_name"].strip().lower()
    for d in payload["days"]:
        d["channel_shares"] = mshares.get((date.fromisoformat(d["date"]), k))
    return payload


def _not_used(out) -> list:
    """Data the forecast ran without: local events always, weather when the store has no weather source."""
    no_weather = (out.weather or {}).get("mode") == "none"
    return (["weather"] if no_weather else []) + list(NOT_USED)


def _item_payload(it, adjusted: Optional[dict] = None) -> dict:
    """predicted/lower/upper include any active overrides; baseline_qty is the model's own number."""
    adjusted = adjusted or {}
    days = []
    for d, p, lo, hi, ex in zip(it.dates, it.predicted, it.lower, it.upper, it.explanations):
        e = adjusted.get((d, it.item.strip().lower()))
        days.append({
            "date": d.isoformat(),
            "predicted_qty": e["predicted_qty"] if e else p,
            "lower_qty": e["lower_qty"] if e else lo,
            "upper_qty": e["upper_qty"] if e else hi,
            "baseline_qty": p,
            "explanation_tags": e["explanation_tags"] if e else list(ex.get("model_tags") or []),
            "explanation": ex,
        })
    return {
        "menu_item_name": it.item,
        "data_sufficiency": it.sufficiency,
        "history_days": it.history_days,
        "daypart_share": it.daypart_share,
        "velocity_tier": it.velocity_tier,
        "tier_label": TIER_LABEL.get(it.velocity_tier),
        "quantile_alpha": it.quantile_alpha,
        "substitution_group": it.substitution_group,
        "imputed_days": it.imputed_days,
        "volume_28d": it.volume_28d,
        "analog": it.analog,
        "days": days,
    }


def _scaled(e: dict, share: Optional[float]) -> dict:
    """Quantities of an effective forecast row multiplied by a channel share (None share is only used when empty)."""
    s = 1.0 if share is None else share
    f = lambda v: None if v is None else round(v * s, 2)
    return {"predicted_qty": f(e["predicted_qty"]), "lower_qty": f(e["lower_qty"]), "upper_qty": f(e["upper_qty"]),
            "baseline_qty": f(e["baseline_qty"])}


def _days_context(db: Session, org_id: int, loc: Location, start: date, end: date) -> list:
    """Holiday flags and stored weather (no network) for each day, for the /forecast header strip."""
    rows = db.query(LocationWeatherDaily).filter(
        LocationWeatherDaily.location_id == loc.id,
        LocationWeatherDaily.date >= start - timedelta(days=400), LocationWeatherDaily.date <= end).all()
    weather = {r.date: {"temp_max_f": r.temp_max_f, "temp_min_f": r.temp_min_f, "precip_prob": r.precip_prob,
                        "precip_mm": r.precip_mm, "weather_code": r.weather_code, "source": r.source} for r in rows}
    days = [start + timedelta(days=i) for i in range((end - start).days + 1)]
    with use_market(org_market(db, org_id)), use_region(loc.state):
        dc = DayContext(weather)
        dc.mark_targets(days)
        return [dc.info(d) for d in days]


@router.get("/forecast")
def get_forecasts(
    location_id: int,
    start: Optional[date] = None,
    days: int = 7,
    channel: str = "ALL",
    current_user: User = Depends(CurrentUser()),
    db: Session = Depends(get_db),
):
    """
    Stored forecasts with overrides and nowcasts applied. channel=ALL is total demand; DINE_IN, PICKUP or DELIVERY_3PD
    returns each item's share of it (its recent channel mix). Without channel-tagged POS sales the channel views are
    unavailable (channel_available false, no rows) instead of guessing a split.
    """
    try:
        channel = valid_channel(channel)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    loc = get_location_or_404(db, current_user, location_id)
    start = start or local_today(loc.timezone)       # today first: the morning prep list is made from it
    end = start + timedelta(days=min(max(days, 1), 30) - 1)
    mix = location_mix(db, current_user.organization_id, location_id, local_today(loc.timezone))
    from app.channel_mix import model_shares, share_for_day
    mshares = model_shares(db, current_user.organization_id, location_id, start, end)
    channel_available = channel == ALL or bool(mix.get("available")) or bool(mshares)
    # Stored model forecasts with active overrides and intraday nowcasts applied
    rows = effective_forecasts(db, current_user.organization_id, location_id, start, end)
    if not channel_available:
        rows = []
    run = db.query(ForecastRun).filter(
        ForecastRun.organization_id == current_user.organization_id,
        ForecastRun.location_id == location_id,
    ).order_by(ForecastRun.version.desc()).first()
    from app.routers.forecast_quality import feedback_summary, location_drift
    today = local_today(loc.timezone)
    data_quality = None
    if run and run.metrics:
        try:
            data_quality = (json.loads(run.metrics).get("backtest") or {}).get("data_quality")
        except (TypeError, ValueError):
            data_quality = None
    return {
        "location_id": location_id,
        "feedback_summary": feedback_summary(db, current_user.organization_id, location_id, today - timedelta(days=28)),
        "drift": location_drift(db, current_user.organization_id, location_id, today),
        "data_quality": data_quality,
        "channel": channel, "channel_label": CHANNEL_LABEL[channel], "channel_available": channel_available,
        "channel_mix": public_mix(mix, sorted({e["menu_item_name"] for e in rows})),
        "days_context": _days_context(db, current_user.organization_id, loc, start, end),
        "start": start.isoformat(), "end": end.isoformat(),
        "latest_run": None if not run else {
            "id": run.id, "version": run.version, "method": run.method_selected,
            "created_at": run.created_at, "history_days": run.history_days,
        },
        "channel_models_available": bool(mshares),
        "forecasts": [{
            "date": e["date"].isoformat(), "menu_item_name": e["menu_item_name"], "channel": channel,
            "channel_share": share_for_day(mshares, mix, e["date"], e["menu_item_name"], channel)[0],
            "channel_source": share_for_day(mshares, mix, e["date"], e["menu_item_name"], channel)[1],
            **_scaled(e, share_for_day(mshares, mix, e["date"], e["menu_item_name"], channel)[0]),
            "explanation_tags": e["explanation_tags"],
            "velocity_tier": e["velocity_tier"], "tier_label": e["tier_label"],
            "quantile_alpha": e["quantile_alpha"], "substitution_group": e["substitution_group"],
            "imputed_days": e["imputed_days"], "analog": e["analog"],
            "method": e["row"].method, "data_sufficiency": e["row"].data_sufficiency,
            "explanation": json.loads(e["row"].explanation) if e["row"].explanation else None,
        } for e in rows],
    }


@router.get("/forecast/velocity-tiers")
def get_velocity_tiers(
    location_id: int,
    current_user: User = Depends(CurrentUser()),
    db: Session = Depends(get_db),
):
    """
    Velocity tiers computed now from the trailing 28 days of stockout-cleaned sales: Tier A = top 20% of items
    ("Top 20% Hero", forecast at the 75th percentile), B = next 50% ("Standard"), C = bottom 30% ("Slow Mover").
    Menu items with no sales in the window are listed as C.
    """
    loc = get_location_or_404(db, current_user, location_id)
    org_id = current_user.organization_id
    groups = substitution_groups(db, org_id, loc.id)
    menu_names = [n for (n,) in db.query(MenuItem.dish_name).join(Menu, Menu.id == MenuItem.menu_id).filter(
        Menu.organization_id == org_id, Menu.location_id == loc.id)]
    sales = _sales_frame(db, org_id, loc.id)
    tiers, as_of, imputed = {}, None, {}
    if not sales.empty:
        today = local_today(loc.timezone)
        cleaning, data = prepare(sales, build_context(db, org_id, loc.id, today, today, include_promos=False))
        as_of = data.open_days[-1]
        tiers = velocity_tiers(data.qty, as_of)
        window_start = as_of - timedelta(days=28)
        for d, item in data.imputed:
            if d > window_start:
                imputed[item] = imputed.get(item, 0) + 1
    out = []
    seen = set()
    for item, t in tiers.items():
        seen.add(item.strip().lower())
        out.append({"menu_item_name": item, **t, "quantile_alpha": TIER_ALPHA[t["tier"]],
                    "substitution_group": groups.get(item.strip().lower()),
                    "imputed_days_28d": imputed.get(item, 0)})
    for n in sorted(set(menu_names)):
        if n.strip().lower() not in seen:
            seen.add(n.strip().lower())
            out.append({"menu_item_name": n, "tier": "C", "label": TIER_LABEL["C"], "rank": None,
                        "volume_28d": 0.0, "volume_share": 0.0, "quantile_alpha": TIER_ALPHA["C"],
                        "substitution_group": groups.get(n.strip().lower()), "imputed_days_28d": 0})
    return {
        "location_id": loc.id,
        "as_of": as_of.isoformat() if as_of else None,
        "window_days": 28,
        "labels": TIER_LABEL,
        "tier_alpha": TIER_ALPHA,
        "counts": {k: sum(1 for r in out if r["tier"] == k) for k in "ABC"},
        "items": out,
    }


@router.get("/forecast/imputations")
def list_imputations(
    location_id: int,
    current_user: User = Depends(CurrentUser()),
    db: Session = Depends(get_db),
):
    """Stockout days replaced with estimated demand in the latest forecast run (was_imputed=True)."""
    get_location_or_404(db, current_user, location_id)
    rows = db.query(DemandImputation).filter(
        DemandImputation.organization_id == current_user.organization_id,
        DemandImputation.location_id == location_id,
    ).order_by(DemandImputation.sale_date.desc(), DemandImputation.menu_item_name).limit(1000).all()
    return [{
        "sale_date": r.sale_date.isoformat(), "daypart": r.daypart, "menu_item_name": r.menu_item_name,
        "sold_qty": r.sold_qty, "imputed_qty": r.imputed_qty, "reason": r.reason, "was_imputed": r.was_imputed,
        "detail": json.loads(r.detail) if r.detail else None, "forecast_run_id": r.forecast_run_id,
    } for r in rows]


@router.get("/forecast/accuracy")
def forecast_accuracy(
    location_id: int,
    days: int = 28,
    current_user: User = Depends(CurrentUser()),
    db: Session = Depends(get_db),
):
    """Compare stored forecasts with what was actually sold, for past dates."""
    loc = get_location_or_404(db, current_user, location_id)
    today = local_today(loc.timezone)
    since = today - timedelta(days=min(max(days, 1), 365))
    fc = db.query(ItemForecast).filter(
        ItemForecast.organization_id == current_user.organization_id,
        ItemForecast.location_id == location_id,
        ItemForecast.channel == "ALL",                  # totals; channel rows are a split of them
        ItemForecast.forecast_date >= since,
        ItemForecast.forecast_date < today,
    ).all()
    actual_rows = db.query(
        ItemSale.sale_date, ItemSale.menu_item_name, func.sum(ItemSale.quantity),
    ).filter(
        ItemSale.organization_id == current_user.organization_id,
        ItemSale.location_id == location_id,
        ItemSale.sale_date >= since,
        ItemSale.sale_date < today,
    ).group_by(ItemSale.sale_date, ItemSale.menu_item_name).all()
    actual = {(d, n.lower()): float(q) for d, n, q in actual_rows}
    open_days = {d for d, _, _ in actual_rows}

    pairs = []
    for f in fc:
        if f.forecast_date not in open_days:
            continue  # no sales data entered for that day yet; can't judge the forecast
        a = actual.get((f.forecast_date, f.menu_item_name.lower()), 0.0)
        pairs.append((f.forecast_date, f.menu_item_name, a, f.predicted_qty))

    if not pairs:
        return {"location_id": location_id, "compared_points": 0, "overall": error_metrics([], []),
                "by_item": [], "by_day": [],
                "note": "No past forecasts with matching sales yet. Generate a forecast, then enter sales as days pass."}

    df = pd.DataFrame(pairs, columns=["date", "item", "actual", "predicted"])
    by_item = [{"menu_item_name": item, **error_metrics(g["actual"], g["predicted"])}
               for item, g in df.groupby("item")]
    by_item.sort(key=lambda r: (r["wape"] is None, -(r["wape"] or 0)))
    by_day = [{"date": d.isoformat(), "actual": float(g["actual"].sum()), "predicted": round(float(g["predicted"].sum()), 1)}
              for d, g in df.groupby("date")]
    return {
        "location_id": location_id,
        "compared_points": len(df),
        "overall": error_metrics(df["actual"], df["predicted"]),
        "by_item": by_item,
        "by_day": by_day,
    }


@router.get("/forecast/runs")
def forecast_runs(
    location_id: int,
    limit: int = 20,
    current_user: User = Depends(CurrentUser()),
    db: Session = Depends(get_db),
):
    get_location_or_404(db, current_user, location_id)
    runs = db.query(ForecastRun).filter(
        ForecastRun.organization_id == current_user.organization_id,
        ForecastRun.location_id == location_id,
    ).order_by(ForecastRun.version.desc()).limit(min(limit, 100)).all()
    return [{
        "id": r.id, "version": r.version, "method": r.method_selected,
        "history_days": r.history_days, "items_count": r.items_count,
        "training_rows": r.training_rows, "created_at": r.created_at,
        "metrics": json.loads(r.metrics) if r.metrics else None,
    } for r in runs]
