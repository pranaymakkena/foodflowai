import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Download } from 'lucide-react';
import { api, parseApiError } from '../api/api';
import { Card, Empty, ErrorBox, PageHeader, Spinner, Stat, btnGhost, input, pct, usd } from '../components/ui';
import { fmtDateLocal, isoLocal } from '../utils/market';

const iso = (d) => isoLocal(d);           // local date, not UTC (toISOString gives yesterday before 5:30 am in India)

export default function HQDashboard() {
  const today = new Date();
  const [start, setStart] = useState(iso(new Date(today.getTime() - 29 * 864e5)));
  const [end, setEnd] = useState(iso(today));
  const [regionId, setRegionId] = useState('');
  const [category, setCategory] = useState('');
  const [data, setData] = useState(null);
  const [error, setError] = useState('');
  const [sortKey, setSortKey] = useState('sales_usd');

  const query = useCallback(() => {
    const p = new URLSearchParams({ start, end });
    if (regionId) p.set('region_id', regionId);
    if (category) p.set('category', category);
    return p.toString();
  }, [start, end, regionId, category]);

  useEffect(() => {
    setError('');
    api.get(`/hq/overview?${query()}`).then((r) => setData(r.data)).catch((e) => setError(parseApiError(e, 'Could not load the dashboard')));
  }, [query]);

  const exportCsv = async () => {
    try {
      const r = await api.get(`/hq/overview.csv?${query()}`, { responseType: 'blob' });
      const url = URL.createObjectURL(r.data);
      Object.assign(document.createElement('a'), { href: url, download: `foodflow_locations_${fmtDateLocal(start)}_${fmtDateLocal(end)}.csv` }).click();
      URL.revokeObjectURL(url);
    } catch (e) { setError(parseApiError(e, 'Export failed')); }
  };

  if (error && !data) return <div className="max-w-6xl mx-auto py-4 px-4 space-y-4"><PageHeader title="Franchise overview" /><ErrorBox message={error} />
    {error.includes('plan') && <Link to="/plans" className="text-orange-600 font-semibold underline text-sm">See plans</Link>}</div>;
  if (!data) return <Spinner />;

  const t = data.totals;
  const rows = [...data.locations].sort((a, b) => (b[sortKey] ?? -Infinity) - (a[sortKey] ?? -Infinity));
  const th = (key, label) => (
    <th className="pb-2 text-right cursor-pointer select-none" onClick={() => setSortKey(key)} aria-sort={sortKey === key ? 'descending' : 'none'}>
      {label}{sortKey === key ? ' ↓' : ''}
    </th>
  );

  return (
    <div className="max-w-6xl mx-auto space-y-5 py-4 px-4">
      <PageHeader title="Franchise overview" subtitle={`${t.locations} location${t.locations === 1 ? '' : 's'} · ${fmtDateLocal(data.start)} to ${fmtDateLocal(data.end)}`}>
        <input type="date" value={start} onChange={(e) => setStart(e.target.value)} className={input} aria-label="Start date" />
        <input type="date" value={end} onChange={(e) => setEnd(e.target.value)} className={input} aria-label="End date" />
        {data.regions.length > 0 && (
          <select value={regionId} onChange={(e) => setRegionId(e.target.value)} className={input} aria-label="Region">
            <option value="">All regions</option>
            {data.regions.map((r) => <option key={r.id} value={r.id}>{r.name}</option>)}
          </select>
        )}
        <input value={category} onChange={(e) => setCategory(e.target.value)} placeholder="Menu category" className={`${input} w-36`} aria-label="Menu category" />
        <button onClick={exportCsv} className={btnGhost}><Download className="w-4 h-4" /> Export CSV</button>
      </PageHeader>
      <ErrorBox message={error} />

      {t.locations === 0 ? (
        <Empty title="No locations yet">Add locations in Settings to compare them here.</Empty>
      ) : (
        <>
          <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-3">
            <Stat label="Sales" value={usd(t.sales_usd)} sub={t.units_sold ? `${Math.round(t.units_sold).toLocaleString()} items` : 'no sales data'} />
            <Stat label="Forecast next 7d" value={usd(t.forecast_sales_next_7d_usd)} />
            <Stat label="Food purchases" value={usd(t.food_purchases_usd)} sub={t.food_purchases_usd == null ? 'log deliveries in Stock' : null} />
            <Stat label="Inventory on hand" value={usd(t.inventory_value_usd)} />
            <Stat label="Waste cost" value={usd(t.waste_cost_usd)} tone={t.waste_cost_usd ? 'red' : 'slate'} />
            <Stat label="Waste % of sales" value={t.waste_pct_of_sales == null ? '—' : `${t.waste_pct_of_sales}%`} />
          </div>

          <Card title={`Alerts (${data.alerts.length})`}>
            {data.alerts.length === 0 ? <p className="text-sm text-slate-500">Nothing needs attention right now.</p> : (
              <ul className="space-y-2">
                {data.alerts.map((a, i) => (
                  <li key={i} className={`text-sm rounded-xl px-3 py-2 ${a.severity === 'high' ? 'bg-red-50 text-red-800' : 'bg-amber-50 text-amber-800'}`}>{a.message}</li>
                ))}
              </ul>
            )}
          </Card>

          <Card title="Location comparison">
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="text-xs font-bold text-slate-500 uppercase tracking-wider border-b border-slate-100">
                    <th className="pb-2 text-left">Location</th>
                    {th('sales_usd', 'Sales')}{th('forecast_sales_next_7d_usd', 'Fcst 7d')}{th('waste_cost_usd', 'Waste')}
                    {th('waste_pct_of_sales', 'Waste %')}{th('forecast_wape', 'Fcst error')}{th('inventory_value_usd', 'Stock value')}{th('low_stock_items', 'Low')}
                  </tr>
                </thead>
                <tbody>
                  {rows.map((r) => (
                    <tr key={r.location_id} className="border-b border-slate-50">
                      <td className="py-2 font-semibold text-slate-800">
                        <Link to={`/store?location=${r.location_id}`} className="hover:underline">{r.name}</Link>
                        <span className="block text-xs text-slate-400">{[r.city, r.state].filter(Boolean).join(', ')}{r.region ? ` · ${r.region}` : ''}</span>
                      </td>
                      <td className="py-2 text-right">{usd(r.sales_usd)}</td>
                      <td className="py-2 text-right">{usd(r.forecast_sales_next_7d_usd)}</td>
                      <td className="py-2 text-right">{usd(r.waste_cost_usd)}</td>
                      <td className="py-2 text-right">{r.waste_pct_of_sales == null ? '—' : `${r.waste_pct_of_sales}%`}</td>
                      <td className="py-2 text-right" title={r.forecast_bias_pct != null ? `bias ${pct(r.forecast_bias_pct)}` : ''}>{pct(r.forecast_wape)}</td>
                      <td className="py-2 text-right">{usd(r.inventory_value_usd)}</td>
                      <td className={`py-2 text-right font-bold ${r.low_stock_items ? 'text-red-600' : 'text-slate-400'}`}>{r.low_stock_items}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <p className="text-xs text-slate-400 mt-2">"—" means no data recorded for that location in this period, not zero. Forecast error is WAPE on days with sales entered.</p>
          </Card>
        </>
      )}
    </div>
  );
}
