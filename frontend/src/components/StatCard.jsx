import React from 'react';

const STYLES = {
  orange: { card: 'bg-orange-50 border-orange-200',   value: 'text-brand-500',   badge: 'bg-orange-100 text-brand-600' },
  red:    { card: 'bg-red-50 border-red-200',         value: 'text-red-600',     badge: 'bg-red-100 text-red-700' },
  green:  { card: 'bg-green-50 border-green-200',     value: 'text-green-600',   badge: 'bg-green-100 text-green-700' },
  yellow: { card: 'bg-yellow-50 border-yellow-200',   value: 'text-yellow-600',  badge: 'bg-yellow-100 text-yellow-700' },
  blue:   { card: 'bg-sky-50 border-sky-100',         value: 'text-sky-600',     badge: 'bg-sky-100 text-sky-700' },
};

export default function StatCard({ icon, label, value, sub, color = 'orange', badge }) {
  const s = STYLES[color] ?? STYLES.orange;
  return (
    <div className={`rounded-2xl border p-4 sm:p-5 min-w-0 ${s.card}`}>
      <div className="flex items-start justify-between mb-2">
        <p className="text-xs sm:text-[11px] font-bold uppercase tracking-widest text-stone-400">{label}</p>
        <span className="text-2xl sm:text-xl leading-none" aria-hidden="true">{icon}</span>
      </div>
      <p className={`text-2xl sm:text-3xl font-black ${s.value} leading-tight whitespace-nowrap tabular-nums`}>{value}</p>
      {sub && <p className="text-sm sm:text-xs text-stone-400 mt-1.5">{sub}</p>}
      {badge && (
        <span className={`inline-block mt-2 text-xs sm:text-[11px] font-bold px-2 py-0.5 rounded-full ${s.badge}`}>
          {badge}
        </span>
      )}
    </div>
  );
}
