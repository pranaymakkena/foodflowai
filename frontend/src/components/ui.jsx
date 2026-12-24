import React from 'react';
import { AlertCircle } from 'lucide-react';

import { fmtDateLocal, getMarket, money } from '../utils/market';
import { useT } from '../i18n/LanguageContext';
import { pageText } from '../i18n/pageText';

// Titles and labels are written in English and shown in the chosen language when listed in i18n/pageText.js
function useTx() {
  const { lang } = useT();
  return (s) => pageText(lang, s);
}

// Money and dates follow the signed-in organization's market (US: $ and US dates; India: ₹ with lakh grouping).
// `usd` is the long-standing name used across pages; it formats in the organization's own currency.
export const usd = (v, digits = 0) => money(v, digits);
export { money };
export const pct = (v, d = 1) => (v === null || v === undefined ? '—' : `${(v * 100).toFixed(d)}%`);
export const fmtDate = (iso) => fmtDateLocal(iso);

export function PageHeader({ title, subtitle, children }) {
  const tx = useTx();
  return (
    <div className="flex flex-wrap items-start justify-between gap-3">
      <div>
        <h1 className="text-2xl font-black text-slate-900">{tx(title)}</h1>
        {subtitle && <p className="text-slate-500 text-sm mt-1">{tx(subtitle)}</p>}
      </div>
      {children && <div className="flex flex-wrap gap-2">{children}</div>}
    </div>
  );
}

export function Card({ title, children, className = '', action }) {
  const tx = useTx();
  return (
    <section className={`bg-white rounded-2xl border border-slate-200 p-5 ${className}`}>
      {(title || action) && (
        <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
          {title && <h2 className="font-black text-slate-900">{tx(title)}</h2>}
          {action}
        </div>
      )}
      {children}
    </section>
  );
}

// Colour meaning across the app: green = good, yellow/orange = watch, red = act now, blue = information.
export function Stat({ label, value, sub, tone = 'slate', icon }) {
  const tx = useTx();
  const tones = { slate: 'text-slate-900', green: 'text-green-700', red: 'text-red-600', orange: 'text-orange-600',
    yellow: 'text-yellow-700', blue: 'text-blue-700' };
  const edges = { slate: 'border-slate-200', green: 'border-green-200', red: 'border-red-200', orange: 'border-orange-200',
    yellow: 'border-yellow-200', blue: 'border-blue-200' };
  return (
    <div className={`bg-white rounded-2xl border p-4 min-w-0 ${edges[tone] || edges.slate}`}>
      <p className="text-xs font-bold text-slate-500 uppercase tracking-wider flex items-center gap-1.5">
        {icon && <span className="text-base leading-none normal-case" aria-hidden>{icon}</span>}{tx(label)}</p>
      <p className={`text-xl sm:text-2xl font-black mt-1 whitespace-nowrap tabular-nums ${tones[tone]}`}>{value}</p>
      {sub && <p className="text-xs text-slate-500 mt-0.5">{sub}</p>}
    </div>
  );
}

export function ErrorBox({ message }) {
  if (!message) return null;
  return (
    <div role="alert" className="flex items-center gap-2 p-3 bg-red-50 border border-red-200 rounded-xl text-sm text-red-700">
      <AlertCircle className="w-4 h-4 flex-shrink-0" /> {message}
    </div>
  );
}

export function Spinner() {
  return (
    <div className="flex justify-center items-center min-h-40" aria-label="Loading">
      <div className="w-8 h-8 border-4 border-orange-200 border-t-orange-500 rounded-full animate-spin" />
    </div>
  );
}

export function Empty({ title, children }) {
  return (
    <div className="bg-white rounded-2xl border border-slate-200 p-8 text-center">
      <p className="font-bold text-slate-800">{title}</p>
      {children && <div className="text-sm text-slate-500 mt-1">{children}</div>}
    </div>
  );
}

// Buttons and fields are at least 48px tall on phones and tablets (easy to tap), 40px on desktop.
export const btn = 'inline-flex items-center justify-center gap-2 bg-orange-500 hover:bg-orange-600 disabled:opacity-50 text-white font-bold px-4 py-2 min-h-[48px] xl:min-h-[40px] rounded-xl text-sm';
export const btnGhost = 'inline-flex items-center justify-center gap-2 border border-slate-200 hover:bg-slate-50 text-slate-700 font-semibold px-4 py-2 min-h-[48px] xl:min-h-[40px] rounded-xl text-sm';
export const input = 'border border-slate-200 rounded-xl px-3 py-2 min-h-[48px] xl:min-h-[40px] text-base sm:text-sm bg-white focus:outline-none focus:border-orange-400 focus:ring-2 focus:ring-orange-100';

// Velocity tier per location (trailing 28 days): A = top 20% of items, B = next 50%, C = bottom 30%.
const TIER_STYLE = {
  A: { cls: 'bg-orange-100 text-orange-800 border-orange-200', label: 'Top 20% Hero',
       title: 'Tier A: top 20% of items by units in the last 28 days. Forecast at the 75th percentile so it runs out less often.' },
  B: { cls: 'bg-slate-100 text-slate-700 border-slate-200', label: 'Standard',
       title: 'Tier B: the middle 50% of items by units in the last 28 days. Forecast at the median.' },
  C: { cls: 'bg-slate-50 text-slate-500 border-slate-200', label: 'Slow Mover',
       title: 'Tier C: bottom 30% of items by units in the last 28 days. Forecast at the median.' },
};

export function TierBadge({ tier, className = '' }) {
  const t = TIER_STYLE[tier];
  if (!t) return null;
  return (
    <span title={t.title} className={`text-xs font-bold px-2 py-0.5 rounded-full border whitespace-nowrap ${t.cls} ${className}`}>
      {t.label}
    </span>
  );
}

export function GroupBadge({ group, className = '' }) {
  if (!group) return null;
  return (
    <span title="Substitution group: a promo on one item in this group lowers the forecast for the others"
      className={`text-xs font-semibold px-2 py-0.5 rounded-full border border-indigo-200 bg-indigo-50 text-indigo-700 whitespace-nowrap ${className}`}>
      Group: {group.replace(/-/g, ' ')}
    </span>
  );
}

// Explanation tags: model tags (promos, group promos, filled stockouts) and manager overrides
const tagTone = (t) => {
  if (/^Holiday/.test(t)) return 'bg-purple-50 text-purple-700 border-purple-200';
  if (/^Rain/.test(t)) return 'bg-blue-50 text-blue-700 border-blue-200';
  if (/^Hot/.test(t)) return 'bg-red-50 text-red-700 border-red-200';
  if (/^Cold/.test(t)) return 'bg-cyan-50 text-cyan-700 border-cyan-200';
  if (/^Analog/.test(t)) return 'bg-teal-50 text-teal-700 border-teal-200';
  if (/^Stockouts filled/.test(t)) return 'bg-sky-50 text-sky-700 border-sky-200';
  if (/^Group promo/.test(t)) return 'bg-indigo-50 text-indigo-700 border-indigo-200';
  if (/Intraday Spike|Viral/i.test(t)) return 'bg-rose-50 text-rose-700 border-rose-200';
  return 'bg-amber-50 text-amber-800 border-amber-200';
};

export function TagPills({ tags, small = false }) {
  if (!tags?.length) return null;
  return (
    <div className="flex flex-wrap gap-1">
      {tags.map((t) => (
        <span key={t} className={`${small ? 'text-[10px] px-1.5' : 'text-xs px-2'} font-semibold py-0.5 rounded-full border ${tagTone(t)}`}>{t}</span>
      ))}
    </div>
  );
}

const DP_LABEL = { breakfast: 'Breakfast', lunch: 'Lunch', dinner: 'Dinner', late_night: 'Late night', all_day: 'All day' };

// Prep labor for the day, split over the dayparts the food is sold in
export function LaborCard({ labor, className = '' }) {
  if (!labor || !labor.total_minutes) return null;
  return (
    <div className={`bg-white rounded-2xl border border-slate-200 p-4 ${className}`}>
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <p className="text-sm font-bold text-slate-700">Prep labor</p>
        <p className="text-xl font-black text-slate-900">{labor.total_hours.toFixed(1)} h</p>
      </div>
      <div className="mt-2 flex flex-wrap gap-2">
        {labor.by_daypart.map((d) => (
          <span key={d.daypart} className="text-xs font-semibold px-2.5 py-1 rounded-full bg-slate-100 text-slate-700">
            {DP_LABEL[d.daypart] || d.daypart} {d.hours.toFixed(1)} h
          </span>
        ))}
      </div>
      <p className="text-xs text-slate-400 mt-2">Servings to make × prep minutes per serving, split by when each dish sells.</p>
    </div>
  );
}

// Sales channel filter. Forecasts are total demand; a channel shows each item's share of it from its POS channel mix.
export const CHANNELS = [['ALL', 'All'], ['DINE_IN', 'Dine-in'], ['PICKUP', 'Pickup'], ['DELIVERY_3PD', 'Delivery apps']];

export function ChannelPills({ value, onChange, available, className = '' }) {
  return (
    <div className={`flex flex-wrap items-center gap-2 ${className}`}>
      <div role="radiogroup" aria-label="Sales channel" className="flex flex-wrap gap-1.5">
        {CHANNELS.map(([k, label]) => {
          const off = k !== 'ALL' && !available;
          return (
            <button key={k} type="button" role="radio" aria-checked={value === k} disabled={off}
              title={off ? 'Needs POS sales tagged with a channel (connect Square)' : undefined}
              onClick={() => onChange(k)}
              className={`px-3 min-h-[40px] rounded-full text-sm font-bold border ${value === k ? 'bg-slate-900 text-white border-slate-900' : 'border-slate-200 text-slate-600 hover:bg-slate-50'} disabled:opacity-40 disabled:cursor-not-allowed`}>
              {label}
            </button>
          );
        })}
      </div>
      {!available && (getMarket() === 'IN' ? (
        <span className="text-xs text-slate-400">Channel views need sales with an order type (dine in, pick up, delivery, Zomato, Swiggy). <a href="/import" className="underline font-semibold">Import a Petpooja or billing report</a></span>
      ) : (
        <span className="text-xs text-slate-400">Channel views need sales tagged dine-in, pickup or delivery. <a href="/integrations" className="underline font-semibold">Connect Square</a> or <a href="/import" className="underline font-semibold">import a report with an order type</a></span>
      ))}
    </div>
  );
}