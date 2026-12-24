import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { api, parseApiError } from '../api/api';
import { AlertCircle, ChevronDown, ChevronUp, CloudRain, PartyPopper, RefreshCw, Snowflake, Sun } from 'lucide-react';
import useLocations, { LocationPicker, NoLocations } from '../hooks/useLocations';
import { ChannelPills, GroupBadge, TagPills, TierBadge } from '../components/ui';

const pct = (v) => (v === null || v === undefined ? '—' : `${(v * 100).toFixed(1)}%`);
const num = (v, d = 1) => (v === null || v === undefined ? '—' : Number(v).toFixed(d));
const dayLabel = (iso) => new Date(`${iso}T12:00:00`).toLocaleDateString('en-US', { weekday: 'short', month: 'numeric', day: 'numeric' });

const SUFFICIENCY = {
  sufficient: { cls: 'bg-green-100 text-green-700', label: '8+ weeks of data' },
  limited: { cls: 'bg-amber-100 text-amber-700', label: 'Limited history' },
  insufficient: { cls: 'bg-red-100 text-red-700', label: 'New item: rough estimate' },
};

const METHOD_LABEL = {
  xgboost: 'XGBoost model',
  seasonal_naive: 'Same weekday last week',
  weekday_average: 'Average of the last 4 same weekdays',
  cold_start: 'Starter estimate (median)',
  analog: 'Analog (comparable store or item)',
};

const WEATHER_ICON = { rain: CloudRain, hot: Sun, cold: Snowflake };
const CHANNEL_NAME = { DINE_IN: 'dine-in', PICKUP: 'pickup', DELIVERY_3PD: 'delivery apps' };

// One chip per forecast day: holiday / holiday-eve badge and the day's weather (live forecast, history, or seasonal norm)
function DayStrip({ days, weather }) {
  if (!days?.length) return null;
  return (
    <div className="bg-white rounded-2xl border border-slate-200 p-4">
      <div className="flex flex-wrap items-baseline justify-between gap-2 mb-2">
        <h2 className="font-black text-slate-900 text-sm">Weather and holidays</h2>
        {weather?.label && <p className="text-xs text-slate-400">{weather.label}</p>}
      </div>
      <div className="flex gap-2 overflow-x-auto pb-1">
        {days.map((d) => {
          const w = d.weather;
          const Icon = WEATHER_ICON[w?.kind] || null;
          const tone = w?.kind === 'rain' ? 'border-blue-200 bg-blue-50' : w?.kind === 'hot' ? 'border-red-200 bg-red-50'
            : w?.kind === 'cold' ? 'border-cyan-200 bg-cyan-50' : 'border-slate-200';
          return (
            <div key={d.date} className={`min-w-[112px] rounded-xl border px-2.5 py-2 ${tone}`}>
              <p className="text-[11px] font-semibold text-slate-500">{dayLabel(d.date)}</p>
              {w ? (
                <p className={`mt-0.5 text-xs flex items-center gap-1 ${w.source === 'seasonal' ? 'text-slate-400 italic' : 'text-slate-700 font-semibold'}`}>
                  {Icon && <Icon className="w-3.5 h-3.5 shrink-0" />}{w.label}
                </p>
              ) : <p className="mt-0.5 text-xs text-slate-300">no weather</p>}
              {(d.is_holiday || d.is_holiday_eve) && (
                <p className="mt-1 inline-flex items-center gap-1 text-[11px] font-bold px-1.5 py-0.5 rounded-full bg-purple-100 text-purple-700"
                  title={d.is_holiday ? d.holiday_name : `Day before ${d.next_holiday_name}`}>
                  <PartyPopper className="w-3 h-3" />{d.is_holiday ? d.holiday_name : `Eve: ${d.next_holiday_name}`}
                </p>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}

function MetricsTable({ backtest }) {
  if (!backtest?.available) {
    return <p className="text-sm text-slate-500">Backtesting starts once there are 4 weeks of sales history.</p>;
  }
  const rows = [['Baseline (same weekday last week)', backtest.seasonal_naive],
    ...(backtest.weekday_average ? [['Baseline (last 4 same weekdays)', backtest.weekday_average]] : []), ['XGBoost', backtest.xgboost]];
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-sm">
        <thead>
          <tr className="text-xs font-bold text-slate-500 uppercase tracking-wider border-b border-slate-100">
            <th className="pb-2 text-left">Method</th>
            <th className="pb-2 text-right" title="Average units the forecast missed by">MAE</th>
            <th className="pb-2 text-right" title="Total error ÷ total units sold">WAPE</th>
            <th className="pb-2 text-right" title="Positive = over-forecast (waste risk), negative = under-forecast (stockout risk)">Bias</th>
          </tr>
        </thead>
        <tbody>
          {rows.map(([label, m]) => (
            <tr key={label} className="border-b border-slate-50">
              <td className="py-2 font-semibold text-slate-700">{label}</td>
              <td className="py-2 text-right">{m ? num(m.mae) : 'not enough data'}</td>
              <td className="py-2 text-right">{m ? pct(m.wape) : '—'}</td>
              <td className="py-2 text-right">{m ? pct(m.bias_pct) : '—'}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="text-xs text-slate-400 mt-2">
        Measured by forecasting the last {backtest.origins?.length || 4} weeks from past data only, {backtest.seasonal_naive?.n} item-days compared.
        {backtest.imputed_points ? ` ${backtest.imputed_points} of them were sold-out days scored against estimated demand.` : ''}
      </p>
      {backtest.tier_a?.points > 0 && (
        <p className="text-xs text-slate-600 mt-2">
          <span className="font-semibold">Top 20% Heroes:</span> the 75th-percentile model covered demand on{' '}
          <strong>{pct(backtest.tier_a.coverage_q75)}</strong> of past days, against {pct(backtest.tier_a.coverage_median)} for a median forecast
          ({backtest.tier_a.items} item{backtest.tier_a.items === 1 ? '' : 's'}, {backtest.tier_a.points} item-days).
          {backtest.tier_a.calibration_shift != null && (
            <> Hero forecasts are adjusted by that gap so they aim to cover 75% of days
              ({pct(backtest.tier_a.coverage_calibrated)} on the same past days).</>
          )}
        </p>
      )}
    </div>
  );
}

// Reliability uses an icon and a word as well as colour, so it reads without colour vision
const RELIABILITY = {
  high: { icon: '●', label: 'High reliability', cls: 'bg-green-50 border-green-300 text-green-800' },
  medium: { icon: '◐', label: 'Medium reliability', cls: 'bg-yellow-50 border-yellow-300 text-yellow-900' },
  low: { icon: '○', label: 'Low reliability', cls: 'bg-red-50 border-red-300 text-red-800' },
};
const VERDICTS = [['too_high', '⬇️', 'Too high'], ['about_right', '👍', 'About right'], ['too_low', '⬆️', 'Too low']];
const FB_REASONS = [['', 'Why? (optional)'], ['event', 'Local event'], ['weather', 'Weather'], ['promo', 'Promotion'],
  ['staffing', 'Short-staffed'], ['stockout', 'Ran out of stock'], ['menu_change', 'Menu change'], ['other', 'Other']];

function FeedbackBar({ locationId, date, item, summary }) {
  const [verdict, setVerdict] = useState(null);
  const [reason, setReason] = useState('');
  const [msg, setMsg] = useState('');
  const send = async (v, r = reason) => {
    setMsg('');
    try {
      await api.post('/forecast/feedback', { location_id: locationId, forecast_date: date, menu_item_name: item, verdict: v, reason: r || null });
      setVerdict(v); setMsg('Thanks, noted.');
    } catch (e) { setMsg(parseApiError(e, 'Could not save')); }
  };
  const past = summary ? Object.entries(summary).filter(([, n]) => n > 0) : [];
  return (
    <div className="mt-3 flex flex-wrap items-center gap-2 text-sm">
      <span className="font-semibold text-slate-600">Was {dayLabel(date)} right?</span>
      {VERDICTS.map(([v, ic, l]) => (
        <button key={v} type="button" onClick={() => send(v)} aria-pressed={verdict === v}
          className={`flex items-center gap-1 rounded-xl border px-3 min-h-[40px] font-semibold ${verdict === v ? 'border-orange-500 bg-orange-50 text-orange-800' : 'border-slate-200 text-slate-700 hover:bg-slate-50'}`}>
          <span aria-hidden>{ic}</span>{l}
        </button>))}
      {verdict && verdict !== 'about_right' && (
        <select value={reason} onChange={(e) => { setReason(e.target.value); send(verdict, e.target.value); }} aria-label="Reason"
          className="border border-slate-200 rounded-xl px-2 min-h-[40px] text-sm">
          {FB_REASONS.map(([k, l]) => <option key={k} value={k}>{l}</option>)}
        </select>)}
      {msg && <span className="text-xs text-green-700">{msg}</span>}
      {past.length > 0 && (
        <span className="text-xs text-slate-500">Last 4 weeks: {past.map(([v, n]) => `${n}× ${VERDICTS.find((x) => x[0] === v)?.[2].toLowerCase()}`).join(', ')}</span>)}
    </div>
  );
}

function ItemCard({ item, channel = 'ALL', mix, locationId, feedback }) {
  // Forecasts are total demand. A channel shows this item's share of it (its last 8 weeks of channel-tagged sales).
  // Channel models (when the store has enough order-type history) give a split per day; otherwise the recent mix
  const mixShare = channel === 'ALL' ? 1 : (mix?.items?.[item.menu_item_name]?.[channel] ?? 0);
  const dayShare = (d) => (channel === 'ALL' ? 1 : (d?.channel_shares ? (d.channel_shares[channel] ?? 0) : mixShare));
  const fromModels = channel !== 'ALL' && item.days.some((d) => d.channel_shares);
  const share = mixShare;
  const scaled = (v, d) => (v === null || v === undefined ? v : v * (d ? dayShare(d) : share));
  const [open, setOpen] = useState(false);
  const s = SUFFICIENCY[item.data_sufficiency] || SUFFICIENCY.limited;
  const first = item.days.find((d) => !d.explanation?.closed) || item.days[0];
  const ex = first?.explanation || {};
  return (
    <div className="bg-white rounded-2xl border border-slate-200 p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2 flex-wrap">
          <h3 className="font-black text-slate-900">{item.menu_item_name}</h3>
          <TierBadge tier={item.velocity_tier} />
          {item.analog && (
            <span title={`Estimated from ${item.analog.source_item} at ${item.analog.source_location} x ${item.analog.scale}. Its own forecast takes over after 28 days of its own sales.`}
              className="text-xs font-bold px-2 py-0.5 rounded-full border border-teal-200 bg-teal-50 text-teal-700 whitespace-nowrap">
              Based on {item.analog.source_item}{item.analog.kind === 'store' ? ` at ${item.analog.source_location}` : ''} x {item.analog.scale}
            </span>
          )}
          <GroupBadge group={item.substitution_group} />
          <span className={`text-xs font-bold px-2 py-0.5 rounded-full ${s.cls}`}>{s.label}</span>
          {ex.reliability && (
            <span title={ex.reliability.reasons.join('; ') || 'Plenty of history and past forecasts were close'}
              className={`text-xs font-bold px-2 py-0.5 rounded-full border ${RELIABILITY[ex.reliability.level].cls}`}>
              <span aria-hidden>{RELIABILITY[ex.reliability.level].icon}</span> {RELIABILITY[ex.reliability.level].label}
            </span>)}
        </div>
        <button onClick={() => setOpen((o) => !o)} className="text-xs font-semibold text-slate-500 hover:text-slate-800 flex items-center gap-1"
          aria-expanded={open}>
          Why these numbers {open ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />}
        </button>
      </div>

      <div className="mt-3 flex gap-2 overflow-x-auto pb-1">
        {item.days.map((d) => (
          <div key={d.date} className={`min-w-[84px] rounded-xl border px-2 py-2 text-center ${d.explanation?.closed ? 'bg-slate-50 border-slate-100' : 'border-slate-200'}`}>
            <p className="text-[11px] font-semibold text-slate-500">{dayLabel(d.date)}</p>
            {d.explanation?.closed ? (
              <p className="text-xs text-slate-400 mt-1">Closed</p>
            ) : (
              <>
                <p className="text-lg font-black text-slate-900">{Math.ceil(scaled(d.predicted_qty, d))}</p>
                <p className="text-[11px] text-slate-400">
                  {d.lower_qty !== null && d.lower_qty !== undefined ? `${Math.round(scaled(d.lower_qty, d))}–${Math.round(scaled(d.upper_qty, d))}` : 'no range'}
                </p>
                {channel !== 'ALL' && <p className="text-[10px] text-slate-400">{Math.round(dayShare(d) * 100)}% of total</p>}
                {d.baseline_qty !== undefined && Math.abs(d.predicted_qty - d.baseline_qty) >= 0.5 && (
                  <p className="text-[10px] text-slate-400" title="Model forecast before manager overrides">model {Math.ceil(scaled(d.baseline_qty, d))}</p>
                )}
                {/* Item-wide facts (filled stockouts, analog source) are shown once on the card, not on every day */}
                {d.explanation_tags?.filter((t) => !/^(Stockouts filled|Analog)/.test(t)).length > 0 && (
                  <div className="mt-1 flex justify-center">
                    <TagPills small tags={d.explanation_tags.filter((t) => !/^(Stockouts filled|Analog)/.test(t))} />
                  </div>
                )}
              </>
            )}
          </div>
        ))}
      </div>

      {channel !== 'ALL' ? (
        <p className="mt-3 text-xs text-slate-500">
          {fromModels
            ? <>Showing {CHANNEL_NAME[channel]} from this channel's own forecast (its own weekday, weather and holiday pattern), scaled so the three channels add up to the total.</>
            : <>Showing the {CHANNEL_NAME[channel]} share: <strong>{Math.round(share * 100)}%</strong> of this item's demand
              {mix?.items?.[item.menu_item_name]?.basis === 'location' ? ' (little channel history for this item, so the store-wide split is used)' : ''}.</>}
          {' '}Prep and purchasing use the total.
        </p>
      ) : ex.action && (
        <p className="mt-3 text-sm font-semibold text-slate-800">
          {dayLabel(first.date)}:{' '}
          {first.baseline_qty !== undefined && Math.abs(first.predicted_qty - first.baseline_qty) >= 0.5
            // A manager override or intraday spike changed the number: prep follows the adjusted forecast
            ? `Prep ${Math.ceil(first.predicted_qty)} (model ${Math.ceil(first.baseline_qty)}, adjusted by ${(first.explanation_tags || []).filter((t) => !/^(Stockouts filled|Group promo|Analog|Rain|Hot|Cold|Holiday)/.test(t)).join(', ') || 'an override'}).`
            : ex.action}
        </p>
      )}
      {ex.warnings?.length > 0 && (
        <ul className="mt-2 space-y-1">
          {ex.warnings.map((w) => (
            <li key={w} className="flex gap-2 rounded-xl border border-yellow-300 bg-yellow-50 px-3 py-2 text-xs text-yellow-900">
              <span aria-hidden>⚠️</span><span>{w}</span></li>))}
        </ul>)}
      {locationId && first && !first.explanation?.closed && channel === 'ALL' && (
        <FeedbackBar locationId={locationId} date={first.date} item={item.menu_item_name} summary={feedback} />)}
      {item.imputed_days > 0 && (
        <p className="mt-1 text-xs text-sky-700">
          {item.imputed_days} sold-out day{item.imputed_days === 1 ? '' : 's'} in this item's history {item.imputed_days === 1 ? 'was' : 'were'} counted at estimated demand, not recorded sales.
        </p>
      )}

      {open && (
        <div className="mt-3 border-t border-slate-100 pt-3 grid gap-3 sm:grid-cols-2 text-sm">
          <div>
            <p className="text-xs font-bold text-slate-500 uppercase tracking-wider mb-1">Compared with</p>
            <ul className="text-slate-700 space-y-0.5">
              <li>Same day last week: <strong>{num(ex.comparison?.same_day_last_week, 0)}</strong></li>
              <li>Same weekday, 4-week average: <strong>{num(ex.comparison?.same_weekday_4w_avg)}</strong></li>
              <li>28-day daily average: <strong>{num(ex.comparison?.avg_28_day)}</strong></li>
            </ul>
          </div>
          <div>
            <p className="text-xs font-bold text-slate-500 uppercase tracking-wider mb-1">What's driving it</p>
            {ex.drivers?.length ? (
              <ul className="text-slate-700 list-disc list-inside space-y-0.5">{ex.drivers.map((d, i) => <li key={i}>{d}</li>)}</ul>
            ) : <p className="text-slate-500">No unusual factors for this day.</p>}
          </div>
          <div className="sm:col-span-2 text-slate-600">
            {ex.reliability && (
              <p><span className="font-semibold">Reliability:</span> {RELIABILITY[ex.reliability.level].label.replace(' reliability', '')}
                {ex.reliability.reasons.length ? ` because of ${ex.reliability.reasons.join('; ')}.` : ': plenty of history and past forecasts were close.'}</p>)}
            <p><span className="font-semibold">Uncertainty:</span> {ex.confidence}</p>
            <p><span className="font-semibold">Method:</span> {METHOD_LABEL[ex.method] || ex.method} · {item.history_days} days of history
              {item.quantile_alpha ? ` · forecast at the ${Math.round(item.quantile_alpha * 100)}th percentile of demand` : ''}</p>
            {Object.keys(item.daypart_share || {}).length > 1 && (
              <p><span className="font-semibold">Daypart split:</span> {Object.entries(item.daypart_share).map(([k, v]) => `${k.replace('_', ' ')} ${Math.round(v * 100)}%`).join(', ')}</p>
            )}
          </div>
        </div>
      )}
    </div>
  );
}

function QualityBanner({ quality }) {
  if (!quality) return null;
  const d = quality.drift;
  const missing = quality.data_quality?.missing_recent_days || [];
  return (
    <div className="space-y-2">
      {d && d.status === 'drift' && (
        <div role="alert" className="flex gap-3 rounded-2xl border-2 border-red-300 bg-red-50 p-4 text-sm text-red-900">
          <span className="text-2xl leading-none" aria-hidden>📉</span>
          <div><p className="font-black">Forecast accuracy has slipped</p><p>{d.message}</p></div>
        </div>)}
      {d && d.status === 'ok' && (
        <div className="flex gap-2 rounded-xl border border-green-200 bg-green-50 px-3 py-2 text-sm text-green-900">
          <span aria-hidden>✅</span><span>{d.message}</span></div>)}
      {missing.length > 0 && (
        <div className="flex gap-3 rounded-2xl border-2 border-yellow-300 bg-yellow-50 p-4 text-sm text-yellow-900">
          <span className="text-2xl leading-none" aria-hidden>⚠️</span>
          <div>
            <p className="font-black">{missing.length} recent open day{missing.length > 1 ? 's have' : ' has'} no sales recorded</p>
            <p>{missing.map((x) => dayLabel(x)).join(', ')}. If the store was closed, add a closure below so those days aren't read as low demand. Otherwise <Link to="/import" className="underline font-semibold">import the missing sales</Link>.</p>
          </div>
        </div>)}
    </div>
  );
}

function Closures({ locationId }) {
  const [rows, setRows] = useState([]);
  const [f, setF] = useState({ start_date: '', end_date: '', reason: '' });
  const [err, setErr] = useState('');
  const load = useCallback(() => {
    if (!locationId) return;
    api.get(`/forecast/closures?location_id=${locationId}`).then((r) => setRows(r.data)).catch(() => setRows([]));
  }, [locationId]);
  useEffect(() => { load(); }, [load]);
  const add = async (e) => {
    e.preventDefault(); setErr('');
    try {
      await api.post('/forecast/closures', { location_id: locationId, start_date: f.start_date, end_date: f.end_date || null, reason: f.reason || null });
      setF({ start_date: '', end_date: '', reason: '' }); load();
    } catch (e2) { setErr(parseApiError(e2, 'Could not save')); }
  };
  const remove = async (id) => { try { await api.delete(`/forecast/closures/${id}`); load(); } catch (e2) { setErr(parseApiError(e2, 'Could not delete')); } };
  const inp = 'border border-slate-200 rounded-xl px-3 min-h-[44px] text-sm';
  return (
    <div className="bg-white rounded-2xl border border-slate-200 p-5">
      <h2 className="font-black text-slate-900 mb-1">🚪 Store closed days</h2>
      <p className="text-sm text-slate-500 mb-3">Past closures are left out of training. Upcoming closures forecast zero, so nothing is prepped or ordered. Update the forecast after adding one.</p>
      <form onSubmit={add} className="flex flex-wrap items-end gap-2 text-sm">
        <label className="flex flex-col gap-1 font-semibold text-slate-600">From<input required type="date" className={inp} value={f.start_date} onChange={(e) => setF({ ...f, start_date: e.target.value })} /></label>
        <label className="flex flex-col gap-1 font-semibold text-slate-600">To (optional)<input type="date" className={inp} value={f.end_date} min={f.start_date || undefined} onChange={(e) => setF({ ...f, end_date: e.target.value })} /></label>
        <label className="flex flex-col gap-1 font-semibold text-slate-600 flex-1 min-w-[10rem]">Reason<input className={inp} value={f.reason} maxLength={120} placeholder="e.g. Diwali, renovation, power cut" onChange={(e) => setF({ ...f, reason: e.target.value })} /></label>
        <button className="bg-orange-500 hover:bg-orange-600 text-white font-bold px-4 min-h-[44px] rounded-xl">Add closure</button>
      </form>
      {err && <p className="text-sm text-red-600 mt-2">{err}</p>}
      {rows.length > 0 && (
        <ul className="mt-3 divide-y divide-slate-100 text-sm">
          {rows.map((c) => (
            <li key={c.id} className="py-2 flex items-center justify-between gap-2">
              <span><strong>{dayLabel(c.start_date)}{c.days > 1 ? ` – ${dayLabel(c.end_date)}` : ''}</strong>{c.reason ? ` · ${c.reason}` : ''}</span>
              <button type="button" onClick={() => remove(c.id)} className="text-xs font-semibold text-red-600 min-h-[40px] px-2">Remove</button>
            </li>))}
        </ul>)}
    </div>
  );
}

export default function Forecast() {
  const { locations, locationId, setLocationId, location, loading: locLoading } = useLocations();
  const [horizon, setHorizon] = useState(7);
  const [result, setResult] = useState(null);
  const [channel, setChannel] = useState('ALL');
  const [runs, setRuns] = useState([]);
  const [accuracy, setAccuracy] = useState(null);
  const [quality, setQuality] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  const loadHistory = useCallback(async () => {
    if (!locationId) return;
    try {
      const [r, a, q] = await Promise.all([
        api.get(`/forecast/runs?location_id=${locationId}&limit=10`),
        api.get(`/forecast/accuracy?location_id=${locationId}&days=28`),
        api.get(`/forecast?location_id=${locationId}&days=1`),
      ]);
      setRuns(r.data);
      setAccuracy(a.data);
      setQuality(q.data);
    } catch (e) {
      setError(parseApiError(e, 'Could not load forecast history'));
    }
  }, [locationId]);

  useEffect(() => { setResult(null); setChannel('ALL'); loadHistory(); }, [loadHistory]);

  const generate = async () => {
    setBusy(true);
    setError('');
    try {
      // Runs in the background on the server (large locations take a while); poll until it finishes
      let { data: job } = await api.post('/forecast/generate?background=true', { location_id: locationId, horizon_days: horizon });
      const started = Date.now();
      while (job.status === 'queued' || job.status === 'running') {
        if (Date.now() - started > 10 * 60 * 1000) throw new Error('The forecast is taking unusually long. Check back in a few minutes.');
        await new Promise((r) => setTimeout(r, 2000));
        ({ data: job } = await api.get(`/forecast/jobs/${job.job_id}`));
      }
      if (job.status === 'error') throw new Error(job.error || 'Forecast failed');
      setResult(job.result);
      loadHistory();
    } catch (e) {
      if (!e.response) { setError(e.message); return; }
      setError(parseApiError(e, 'Forecast failed'));
    } finally {
      setBusy(false);
    }
  };

  if (!locLoading && locations.length === 0) return <div className="max-w-5xl mx-auto py-4 px-4"><NoLocations /></div>;

  const latestRun = runs[0];
  const backtest = result?.backtest || latestRun?.metrics?.backtest;

  return (
    <div className="max-w-5xl mx-auto space-y-6 py-4 px-4">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-black text-slate-900">Demand forecast</h1>
          <p className="text-slate-500 text-sm mt-1">
            Units of each menu item you're likely to sell{location ? ` at ${location.name}` : ''}, by day.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <LocationPicker locations={locations} locationId={locationId} setLocationId={setLocationId} />
          <select value={horizon} onChange={(e) => setHorizon(Number(e.target.value))} aria-label="Forecast horizon"
            className="border border-slate-200 rounded-xl px-3 py-2 text-sm font-semibold focus:outline-none focus:border-orange-400">
            <option value={1}>Tomorrow</option>
            <option value={7}>Next 7 days</option>
            <option value={14}>Next 14 days</option>
            <option value={30}>Next 30 days</option>
          </select>
          <button onClick={generate} disabled={busy || !locationId}
            className="flex items-center gap-2 bg-orange-500 hover:bg-orange-600 disabled:opacity-50 text-white font-bold px-4 py-2 rounded-xl text-sm">
            <RefreshCw className={`w-4 h-4 ${busy ? 'animate-spin' : ''}`} />
            {busy ? 'Training & forecasting…' : 'Update forecast'}
          </button>
        </div>
      </div>

      {error && (
        <div className="flex items-center gap-2 p-3 bg-red-50 border border-red-200 rounded-xl text-sm text-red-700">
          <AlertCircle className="w-4 h-4" /> {error}
        </div>
      )}

      <QualityBanner quality={quality} />

      {result?.method === 'none' && (
        <div className="bg-white rounded-2xl border border-slate-200 p-8 text-center">
          <p className="font-bold text-slate-800">No item sales yet for this location</p>
          <p className="text-sm text-slate-500 mt-1">Forecasts need sales by menu item. Import a POS item sales report to get started.</p>
          <Link to="/import" className="inline-block mt-4 px-5 py-2.5 bg-orange-500 text-white font-bold rounded-xl text-sm hover:bg-orange-600">Import item sales</Link>
        </div>
      )}

      {!result && (
        <div className="bg-white rounded-2xl border border-slate-200 p-5 text-sm text-slate-600">
          {latestRun
            ? <>Last forecast: model v{latestRun.version} ({METHOD_LABEL[latestRun.method] || latestRun.method}), {new Date(latestRun.created_at).toLocaleString('en-US')}. FoodSavo retrains every store daily, and sooner if accuracy slips. Click <strong>Update forecast</strong> to refresh now.</>
            : <>Click <strong>Update forecast</strong> to train on this location's sales history. This takes a few seconds.</>}
        </div>
      )}

      {result && result.method !== 'none' && (
        <>
          <div className="bg-white rounded-2xl border border-slate-200 p-5 space-y-1 text-sm">
            <p className="font-bold text-slate-900">
              Model v{result.model_version}: {METHOD_LABEL[result.method] || result.method}
            </p>
            <p className="text-slate-600">{result.reason}</p>
            {result.horizon_note && <p className="text-amber-700">{result.horizon_note}</p>}
            {result.tier_counts && (
              <p className="text-slate-600">
                {result.tier_counts.A} Top 20% Hero{result.tier_counts.A === 1 ? '' : 'es'}, {result.tier_counts.B} Standard, {result.tier_counts.C} Slow Mover
                {result.backtest?.service_levels_used
                  ? `. ${result.backtest.service_levels_used} dish${result.backtest.service_levels_used === 1 ? ' is' : 'es are'} prepped at a level set by its own costs (running out vs throwing away); the rest use the Hero / median rule.`
                  : result.method === 'xgboost' ? '. Heroes are forecast at the 75th percentile, the rest at the median.' : '.'}
                {result.imputed_cells > 0 && ` ${result.imputed_cells} sold-out item-dayparts were filled with estimated demand before training.`}
              </p>
            )}
            {result.channel_models && (
              <p className="text-slate-600">
                <span className="font-semibold">Channels:</span>{' '}
                {result.channel_models.ready
                  ? `dine-in, pickup and delivery apps are forecast separately (${result.channel_models.reason}) and scaled to add up to the total.`
                  : result.channel_models.reason}
              </p>)}
            <p className="text-slate-400 text-xs">Not used (no data source connected): {result.features_not_used.join(', ').replace(/_/g, ' ')}.</p>
            {result.weather?.mode === 'none' && (
              <p className="text-amber-700 text-xs">No weather for this store. Add its latitude and longitude in <Link to="/settings" className="underline font-semibold">Settings</Link> to use weather.</p>
            )}
          </div>
          <DayStrip days={result.days_context} weather={result.weather} />
          <ChannelPills value={channel} onChange={setChannel} available={!!result.channel_mix?.available} />
          <div className="space-y-3">
            {result.items.map((it) => <ItemCard key={it.menu_item_name} item={it} channel={channel} mix={result.channel_mix}
              locationId={locationId} feedback={quality?.feedback_summary?.[it.menu_item_name.trim().toLowerCase()]} />)}
          </div>
        </>
      )}

      <Closures locationId={locationId} />

      <div className="grid gap-6 lg:grid-cols-2">
        <div className="bg-white rounded-2xl border border-slate-200 p-5">
          <h2 className="font-black text-slate-900 mb-3">Backtest accuracy</h2>
          <MetricsTable backtest={backtest} />
        </div>

        <div className="bg-white rounded-2xl border border-slate-200 p-5">
          <h2 className="font-black text-slate-900 mb-3">Forecast vs actual (last 28 days)</h2>
          {!accuracy || accuracy.compared_points === 0 ? (
            <p className="text-sm text-slate-500">{accuracy?.note || 'Loading…'}</p>
          ) : (
            <>
              <p className="text-sm text-slate-700 mb-3">
                Off by <strong>{pct(accuracy.overall.wape)}</strong> overall, bias <strong>{pct(accuracy.overall.bias_pct)}</strong>
                {accuracy.overall.bias_pct > 0.05 ? ' (over-forecasting: waste risk)' : accuracy.overall.bias_pct < -0.05 ? ' (under-forecasting: stockout risk)' : ''}.
              </p>
              <div className="max-h-56 overflow-y-auto">
                <table className="w-full text-sm">
                  <thead><tr className="text-xs font-bold text-slate-500 uppercase tracking-wider border-b border-slate-100">
                    <th className="pb-2 text-left">Day</th><th className="pb-2 text-right">Forecast</th><th className="pb-2 text-right">Actual</th>
                  </tr></thead>
                  <tbody>
                    {accuracy.by_day.slice(-14).reverse().map((d) => (
                      <tr key={d.date} className="border-b border-slate-50">
                        <td className="py-1.5">{dayLabel(d.date)}</td>
                        <td className="py-1.5 text-right">{Math.round(d.predicted)}</td>
                        <td className="py-1.5 text-right font-semibold">{Math.round(d.actual)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
