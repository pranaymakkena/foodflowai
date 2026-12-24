import React from 'react';

function getDemandBadge(avg) {
  if (avg >= 380) return { label: '🔥 High',   cls: 'bg-red-100 text-red-600 border border-red-200' };
  if (avg >= 260) return { label: '⚡ Medium', cls: 'bg-yellow-100 text-yellow-700 border border-yellow-200' };
  return             { label: '📉 Low',    cls: 'bg-sky-100 text-sky-600 border border-sky-200' };
}

export default function PopularityTable({ items }) {
  if (!items || items.length === 0) {
    return <p className="text-stone-400 text-sm font-semibold">No menu data available yet.</p>;
  }

  return (
    <div className="overflow-x-auto">
      <table className="w-full text-sm">
        <thead>
          <tr className="border-b border-stone-100">
            <th className="text-left py-2 pr-4 text-[11px] font-black uppercase tracking-widest text-stone-400">Menu Item</th>
            <th className="text-right py-2 pr-4 text-[11px] font-black uppercase tracking-widest text-stone-400">Avg Demand</th>
            <th className="text-right py-2 text-[11px] font-black uppercase tracking-widest text-stone-400">Popularity</th>
          </tr>
        </thead>
        <tbody>
          {items.map(item => {
            const { label, cls } = getDemandBadge(item.avg_demand);
            return (
              <tr key={item.item} className="border-b border-stone-50 hover:bg-stone-50 transition-colors">
                <td className="py-3 pr-4 font-bold text-stone-900">{item.item}</td>
                <td className="py-3 pr-4 text-right font-black text-stone-700">{item.avg_demand}</td>
                <td className="py-3 text-right">
                  <span className={`px-2.5 py-1 rounded-full text-xs font-bold ${cls}`}>{label}</span>
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
