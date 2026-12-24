import React, { useState, useEffect } from 'react';
import { api } from '../api/api';
import StatCard from '../components/StatCard';
import QuickTipsBar from '../components/QuickTipsBar';
import { formatWeight, fromLbs, money, weightUnit } from '../utils/market';

// Safe number formatter — returns fallback (default '0') if value is null/undefined/NaN
function safeNum(val, decimals = 0, fallback = '0') {
  const n = parseFloat(val);
  if (val == null || isNaN(n)) return fallback;
  return decimals > 0 ? n.toFixed(decimals) : String(Math.round(n));
}

function EmptyBanner({ message }) {
  return (
    <div className="bg-stone-50 border border-stone-200 rounded-2xl p-6 text-center">
      <p className="text-stone-400 font-semibold text-sm">
        📭 {message || 'No data available for this period yet. Log some meals to see analytics here.'}
      </p>
    </div>
  );
}

export default function Analytics() {
  const [days, setDays]           = useState(30);
  const [location, setLocation]   = useState(null);
  const [locations, setLocations] = useState([]);
  const [analytics, setAnalytics] = useState(null);
  const [accuracy, setAccuracy]   = useState(null);
  const [waste, setWaste]         = useState(null);
  const [foodCost, setFoodCost]   = useState(null);
  const [loading, setLoading]     = useState(true);
  const orgId = localStorage.getItem('organization_id');

  useEffect(() => {
    api.get(`/organizations/${orgId}/locations`)
      .then(r => {
        if (r.data?.length) {
          setLocations(r.data);
          setLocation(r.data[0].id);
        } else {
          // If no locations, load org-level analytics
          fetchAnalytics(null, days);
        }
      })
      .catch(() => {
        fetchAnalytics(null, days);
      });
  }, [orgId]);

  const fetchAnalytics = (locId, d) => {
    setLoading(true);
    const locParam = locId ? `location_id=${locId}&` : '';
    Promise.all([
      api.get(`/analytics/summary?${locParam}days=${d}`),
      api.get(`/analytics/predictions/accuracy?${locParam}days=${d}`),
      api.get(`/analytics/waste?${locParam}days=${d}`),
      api.get(`/analytics/food-cost?${locParam}days=${d}`),
    ])
      .then(([s, a, w, c]) => {
        setAnalytics(s.data?.error ? null : s.data);
        setAccuracy(a.data);
        setWaste(w.data?.error ? null : w.data);
        setFoodCost(c.data?.error ? null : c.data);
      })
      .catch((err) => {
        console.error('[Analytics] Error:', err);
      })
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    if (location !== null) {
      fetchAnalytics(location, days);
    } else {
      fetchAnalytics(null, days);
    }
  }, [location, days]);

  const selectCls = "border border-stone-200 text-stone-700 bg-white rounded-xl px-3 py-2 text-sm font-semibold focus:outline-none focus:border-brand-500";

  const tips = [
    { icon: '💰', title: 'Cost Optimization', desc: 'Focus on items with highest waste costs' },
    { icon: '📊', title: 'MAPE Metric', desc: 'Lower MAPE = better prediction accuracy' },
    { icon: '🎯', title: 'Target Waste', desc: 'Aim for <5% waste rate industry best practice' },
    { icon: '💡', title: 'Trend Analysis', desc: 'Use 30/90 day views to spot seasonal patterns' },
  ];

  return (
    <div className="space-y-7">

      <QuickTipsBar title="💡 Analytics Tips" tips={tips} />

      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-3xl font-black text-stone-900">
            Analytics &amp; <span className="text-brand-500">Insights</span>
          </h1>
          <p className="text-stone-500 text-sm mt-1">Track demand, waste, costs, and prediction accuracy</p>
        </div>
        <div className="flex flex-wrap gap-2">
          {locations.length > 0 && (
            <select value={location || ''} onChange={e => setLocation(parseInt(e.target.value))} className={selectCls}>
              {locations.map(l => <option key={l.id} value={l.id}>{l.name}</option>)}
            </select>
          )}
          <select value={days} onChange={e => setDays(parseInt(e.target.value))} className={selectCls}>
            <option value={7}>Last 7 days</option>
            <option value={30}>Last 30 days</option>
            <option value={90}>Last 90 days</option>
          </select>
        </div>
      </div>

      {loading ? (
        <div className="flex items-center justify-center h-40">
          <span className="text-brand-500 font-bold animate-pulse">Loading analytics…</span>
        </div>
      ) : (
        <>
          {/* Summary cards */}
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
            <StatCard
              icon="🍲" label="Meals Served"
              value={safeNum(analytics?.total_meals_served)}
              sub={analytics?.period ?? `Last ${days} days`}
              color="orange"
            />
            <StatCard
              icon="🗑️" label="Total Waste"
              value={formatWeight(analytics?.total_waste_lbs ?? 0)}
              sub={`${safeNum(analytics?.waste_percentage, 1)}% waste rate`}
              color="red"
            />
            <StatCard
              icon="💸" label="Waste Cost"
              value={money(analytics?.estimated_waste_cost_usd ?? 0)}
              sub="Estimated loss"
              color="red"
            />
            <StatCard
              icon="📊" label="Data Points"
              value={safeNum(analytics?.total_records)}
              sub="Records tracked"
              color="green"
            />
          </div>

          {/* Accuracy */}
          {accuracy && (accuracy.data_points ?? 0) > 0 ? (
            <div className="bg-white rounded-2xl border border-stone-200 p-6 shadow-sm">
              <h2 className="font-black text-stone-900">Prediction Accuracy</h2>
              <p className="text-sm text-stone-500 mb-4">{accuracy.note || 'Meal-count predictions compared with actual guests.'}</p>
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
                {[
                  { l: accuracy.source === 'backtest' ? 'Dish-days tested' : 'Data Points', v: safeNum(accuracy.data_points), bg: 'bg-sky-50 border-sky-100', tc: 'text-sky-700', note: null },
                  { l: 'MAE',         v: `±${safeNum(accuracy.mae, 1)}`,         bg: 'bg-green-50 border-green-100', tc: 'text-green-700',  note: accuracy.interpretation?.mae },
                  { l: accuracy.metric_label || 'MAPE', v: `${safeNum(accuracy.mape, 1)}%`, bg: 'bg-green-50 border-green-100', tc: 'text-green-700', note: accuracy.interpretation?.mape },
                  { l: 'Bias',        v: safeNum(accuracy.bias, 1),              bg: 'bg-sky-50 border-sky-100',    tc: 'text-sky-700',    note: accuracy.interpretation?.bias },
                ].map(({ l, v, bg, tc, note }) => (
                  <div key={l} className={`rounded-xl p-3 sm:p-4 border min-w-0 ${bg}`}>
                    <p className="text-[11px] font-black uppercase tracking-widest text-stone-400 mb-1">{l}</p>
                    <p className={`text-lg sm:text-2xl font-black whitespace-nowrap ${tc}`}>{v}</p>
                    {note && <p className="text-xs text-stone-500 mt-1 font-semibold">{note}</p>}
                  </div>
                ))}
              </div>
            </div>
          ) : (
            <div className="bg-white rounded-2xl border border-stone-200 p-6 shadow-sm">
              <h2 className="font-black text-stone-900 mb-3">Prediction Accuracy</h2>
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
                {['Data Points', 'MAE', 'MAPE', 'Bias'].map(l => (
                  <div key={l} className="rounded-xl p-4 border bg-stone-50 border-stone-100">
                    <p className="text-[11px] font-black uppercase tracking-widest text-stone-400 mb-1">{l}</p>
                    <p className="text-2xl font-black text-stone-300">0</p>
                    <p className="text-xs text-stone-400 mt-1 font-semibold">Import sales and update the forecast to see accuracy</p>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Waste breakdown */}
          {waste?.by_item ? (
            <div className="bg-white rounded-2xl border border-stone-200 p-6 shadow-sm">
              <h2 className="font-black text-stone-900 mb-4">Waste Breakdown</h2>
              <div className="grid grid-cols-3 gap-4 mb-4">
                {[
                  { l: '🥩 Main',   v: formatWeight(waste.by_item.main_lbs ?? 0) },
                  { l: '🥗 Sides',   v: formatWeight(waste.by_item.side_lbs ?? 0) },
                  { l: '🥖 Starches', v: formatWeight(waste.by_item.starch_lbs ?? 0) },
                ].map(({ l, v }) => (
                  <div key={l} className="bg-red-50 rounded-xl p-4 border border-red-100">
                    <p className="text-[11px] font-black uppercase tracking-widest text-stone-400 mb-1">{l}</p>
                    <p className="text-2xl font-black text-red-500">{v}</p>
                  </div>
                ))}
              </div>
              <div className={`p-4 rounded-xl border-2 flex items-center justify-between ${
                waste.status === 'good' ? 'bg-green-50 border-green-200' :
                waste.status === 'needs_improvement' ? 'bg-yellow-50 border-yellow-200' :
                'bg-red-50 border-red-200'
              }`}>
                <div>
                  <p className="text-xs font-black uppercase tracking-widest text-stone-400 mb-1">Waste Rate</p>
                  <p className="text-2xl font-black text-stone-900">{safeNum(waste.waste_percentage, 1)}%</p>
                  <p className="text-xs text-stone-400 font-semibold mt-0.5">Target: {waste.target_waste_pct ?? 5}%</p>
                </div>
                <span className={`px-4 py-2 rounded-full text-sm font-black ${
                  waste.status === 'good' ? 'bg-green-200 text-green-800' :
                  waste.status === 'needs_improvement' ? 'bg-yellow-200 text-yellow-800' :
                  'bg-red-200 text-red-800'
                }`}>
                  {waste.status === 'good' ? '✓ Excellent' : waste.status === 'needs_improvement' ? '⚠ Needs Work' : '✕ Critical'}
                </span>
              </div>
            </div>
          ) : (
            <div className="bg-white rounded-2xl border border-stone-200 p-6 shadow-sm">
              <h2 className="font-black text-stone-900 mb-3">Waste Breakdown</h2>
              <EmptyBanner message="No waste records found for this period. Submit meal feedback to track waste." />
            </div>
          )}

          {/* Food cost */}
          <div className="bg-white rounded-2xl border border-stone-200 p-6 shadow-sm">
            <h2 className="font-black text-stone-900 mb-4">Food Cost Analysis</h2>
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
              {[
                { l: 'Total Meals',   v: safeNum(foodCost?.total_meals),                              bg: 'bg-violet-50 border-violet-100', tc: 'text-violet-700' },
                { l: 'Total Cost',    v: money(foodCost?.total_cost_estimated_usd ?? 0),         bg: 'bg-violet-50 border-violet-100', tc: 'text-violet-700' },
                { l: 'Cost Per Meal', v: money(foodCost?.cost_per_meal_usd ?? 0, 2),               bg: 'bg-sky-50 border-sky-100',       tc: 'text-sky-700'    },
                { l: 'Main Dish Cost',  v: money(foodCost?.breakdown?.main_cost_usd ?? 0),        bg: 'bg-brand-50 border-brand-100',   tc: 'text-brand-600'  },
              ].map(({ l, v, bg, tc }) => (
                <div key={l} className={`rounded-xl p-3 sm:p-4 border min-w-0 ${bg}`}>
                  <p className="text-[11px] font-black uppercase tracking-widest text-stone-400 mb-1">{l}</p>
                  <p className={`text-lg sm:text-2xl font-black whitespace-nowrap ${tc}`}>{v}</p>
                </div>
              ))}
            </div>
            {!foodCost && (
              <p className="text-xs text-stone-400 mt-4 font-semibold text-center">
                Log meal data to calculate food cost estimates.
              </p>
            )}
          </div>
        </>
      )}
    </div>
  );
}
