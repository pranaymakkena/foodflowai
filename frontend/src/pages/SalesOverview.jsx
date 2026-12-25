import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Chart as ChartJS, ArcElement, BarElement, CategoryScale, Legend, LinearScale, Tooltip } from 'chart.js';
import { Bar, Doughnut } from 'react-chartjs-2';
import { ChevronDown, Download, Search, Store, X } from 'lucide-react';
import { api, parseApiError } from '../api/api';
import { money } from '../utils/market';
import { Card, ErrorBox, PageHeader, Spinner, btnGhost, input } from '../components/ui';

ChartJS.register(ArcElement, BarElement, CategoryScale, LinearScale, Tooltip, Legend);

// Offline = dine-in + counter pickup / parcel. Online = delivery apps (Zomato, Swiggy, ...).
const MODE = {
  offline: { label: 'Offline', icon: '🍽', color: '#0f766e', hint: 'Dine-in and counter pickup / parcel' },
  online: { label: 'Online', icon: '🛵', color: '#ea580c', hint: 'Delivery apps such as Zomato and Swiggy' },
  untagged: { label: 'Not tagged', icon: '❔', color: '#a8a29e', hint: 'Imported without an order type' },
};
const CHANNEL_COLOR = { DINE_IN: '#0f766e', PICKUP: '#5eead4', DELIVERY_3PD: '#ea580c', ALL: '#a8a29e' };
const CHANNEL_ICON = { DINE_IN: '🍽', PICKUP: '🛍', DELIVERY_3PD: '🛵', ALL: '❔' };
const PERIODS = [[7, '7 days'], [30, '30 days'], [90, '90 days'], [180, '6 months'], [365, '1 year']];
const PAGE = 20;
const NO_LABELS = { datalabels: { display: false } };       // the app registers chartjs-plugin-datalabels globally

const num = (v) => (v == null ? '—' : Math.round(v).toLocaleString('en-IN'));
const share = (v) => (v == null ? '—' : `${Math.round(v * 100)}%`);

function weekStart(iso) {
  const d = new Date(`${iso}T00:00:00`);
  d.setDate(d.getDate() - ((d.getDay() + 6) % 7));            // back to Monday
  return d.toISOString().slice(0, 10);
}

function Toggle({ value, onChange, options, label }) {
  return (
    <div role="radiogroup" aria-label={label} className="inline-flex max-w-full overflow-x-auto rounded-xl border border-slate-200 bg-white p-1 gap-1">
      {options.map(([v, text]) => (
        <button key={v} type="button" role="radio" aria-checked={value === v} onClick={() => onChange(v)}
          className={`px-3 min-h-[40px] rounded-lg text-sm font-semibold whitespace-nowrap ${value === v ? 'bg-stone-900 text-white' : 'text-stone-600 hover:bg-stone-100'}`}>
          {text}
        </button>))}
    </div>
  );
}

function BranchPicker({ branches, selected, setSelected }) {
  const [open, setOpen] = useState(false);
  const [q, setQ] = useState('');
  const ref = useRef(null);
  useEffect(() => {
    const close = (e) => { if (ref.current && !ref.current.contains(e.target)) setOpen(false); };
    document.addEventListener('mousedown', close);
    return () => document.removeEventListener('mousedown', close);
  }, []);
  const shown = branches.filter((b) => `${b.name} ${b.city || ''} ${b.region || ''}`.toLowerCase().includes(q.trim().toLowerCase()));
  const toggle = (id) => setSelected((s) => { const n = new Set(s); if (n.has(id)) n.delete(id); else n.add(id); return n; });
  const label = selected.size === 0 ? `All branches (${branches.length})` : `${selected.size} of ${branches.length} branches`;
  return (
    <div className="relative" ref={ref}>
      <button type="button" onClick={() => setOpen((o) => !o)} aria-expanded={open} className={`${btnGhost} w-full sm:w-auto justify-between`}>
        <Store className="w-4 h-4" aria-hidden /> {label} <ChevronDown className="w-4 h-4" aria-hidden />
      </button>
      {open && (
        <div className="absolute z-30 mt-2 w-[min(22rem,92vw)] bg-white border border-slate-200 rounded-2xl shadow-xl p-3">
          <label className="relative block">
            <Search className="w-4 h-4 absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" aria-hidden />
            <input className={`${input} w-full pl-9`} placeholder="Search branch, city or region" value={q}
              onChange={(e) => setQ(e.target.value)} autoFocus />
          </label>
          <div className="flex gap-2 my-2 text-sm">
            <button type="button" className="font-semibold text-orange-600 min-h-[36px]"
              onClick={() => setSelected((s) => new Set([...s, ...shown.map((b) => b.id)]))}>Select {q ? 'matching' : 'all'} ({shown.length})</button>
            <span className="text-slate-300">|</span>
            <button type="button" className="font-semibold text-slate-600 min-h-[36px]" onClick={() => setSelected(new Set())}>Clear (show all)</button>
          </div>
          <ul className="max-h-72 overflow-y-auto divide-y divide-slate-50">
            {shown.map((b) => (
              <li key={b.id}>
                <label className="flex items-center gap-3 px-1 min-h-[44px] cursor-pointer">
                  <input type="checkbox" className="w-5 h-5 accent-orange-500" checked={selected.has(b.id)} onChange={() => toggle(b.id)} />
                  <span className="min-w-0"><span className="block font-semibold text-slate-800 truncate">{b.name}</span>
                    <span className="block text-xs text-slate-500">{[b.city, b.region].filter(Boolean).join(' · ') || ' '}</span></span>
                </label>
              </li>))}
            {shown.length === 0 && <li className="py-3 text-sm text-slate-500">No branch matches.</li>}
          </ul>
        </div>)}
    </div>
  );
}

function SplitBar({ qty }) {
  const total = (qty.offline || 0) + (qty.online || 0) + (qty.untagged || 0);
  if (!total) return <div className="h-2.5 rounded-full bg-slate-100" />;
  return (
    <div className="flex h-2.5 rounded-full overflow-hidden bg-slate-100" aria-hidden>
      {['offline', 'online', 'untagged'].map((m) => qty[m] > 0 && (
        <div key={m} style={{ width: `${(qty[m] / total) * 100}%`, background: MODE[m].color }} />))}
    </div>
  );
}

export default function SalesOverview() {
  const [days, setDays] = useState(30);
  const [city, setCity] = useState('');
  const [regionId, setRegionId] = useState('');
  const [selected, setSelected] = useState(new Set());
  const [mode, setMode] = useState('all');            // all | offline | online
  const [metric, setMetric] = useState('qty');        // qty | revenue
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [q, setQ] = useState('');
  const [sort, setSort] = useState({ key: 'total', dir: -1 });
  const [page, setPage] = useState(0);
  const [allDishes, setAllDishes] = useState(false);

  const load = useCallback(async () => {
    setLoading(true); setError('');
    const p = new URLSearchParams({ days: String(days) });
    if (city) p.set('city', city);
    if (regionId) p.set('region_id', regionId);
    if (selected.size) p.set('location_ids', [...selected].join(','));
    try { setData((await api.get(`/sales-overview?${p}`)).data); setPage(0); }
    catch (e) { setError(parseApiError(e, 'Could not load sales.')); }
    finally { setLoading(false); }
  }, [days, city, regionId, selected]);
  useEffect(() => { load(); }, [load]);

  const modes = mode === 'all' ? ['offline', 'online', 'untagged'] : [mode];
  const pick = useCallback((row) => (metric === 'qty' ? row.qty : row.revenue) || {}, [metric]);
  const value = useCallback((row) => modes.reduce((s, m) => s + (pick(row)[m] || 0), 0), [modes, pick]);
  const fmt = (v) => (metric === 'qty' ? num(v) : money(v));
  const unit = metric === 'qty' ? 'plates' : 'revenue';

  // Day-by-day chart: weekly bars when the period is long, so a year stays readable
  const trend = useMemo(() => {
    if (!data) return null;
    const weekly = data.daily.length > 90;
    const buckets = new Map();
    for (const d of data.daily) {
      const k = weekly ? weekStart(d.date) : d.date;
      const b = buckets.get(k) || { offline: 0, online: 0, untagged: 0 };
      const src = metric === 'qty' ? d.qty : d.revenue;
      for (const m of Object.keys(b)) b[m] += src[m] || 0;
      buckets.set(k, b);
    }
    const keys = [...buckets.keys()];
    const lbl = (k) => new Date(`${k}T00:00:00`).toLocaleDateString('en-IN', { day: 'numeric', month: 'short' });
    return {
      weekly,
      data: {
        labels: keys.map((k) => (weekly ? `Week of ${lbl(k)}` : lbl(k))),
        datasets: modes.filter((m) => m !== 'untagged' || keys.some((k) => buckets.get(k).untagged > 0)).map((m) => ({
          label: `${MODE[m].icon} ${MODE[m].label}`, data: keys.map((k) => buckets.get(k)[m]), backgroundColor: MODE[m].color, stack: 's',
        })),
      },
    };
  }, [data, metric, modes]);

  const branchesSorted = useMemo(() => {
    if (!data) return [];
    const term = q.trim().toLowerCase();
    const rows = data.branches.filter((b) => !term || `${b.name} ${b.city || ''} ${b.region || ''}`.toLowerCase().includes(term));
    const key = {
      name: (b) => b.name.toLowerCase(), city: (b) => (b.city || '').toLowerCase(),
      offline: (b) => pick(b).offline || 0, online: (b) => pick(b).online || 0,
      online_share: (b) => (b.online_share == null ? -1 : b.online_share), total: value,
    }[sort.key];
    return [...rows].sort((a, b) => (key(a) > key(b) ? 1 : key(a) < key(b) ? -1 : 0) * sort.dir);
  }, [data, q, sort, pick, value]);

  const topBranches = useMemo(() => {
    if (!data) return null;
    const rows = [...data.branches].sort((a, b) => value(b) - value(a)).filter((b) => value(b) > 0).slice(0, 15);
    return {
      labels: rows.map((b) => b.name),
      datasets: modes.filter((m) => m !== 'untagged' || rows.some((b) => pick(b).untagged > 0)).map((m) => ({
        label: `${MODE[m].icon} ${MODE[m].label}`, data: rows.map((b) => pick(b)[m] || 0), backgroundColor: MODE[m].color, stack: 's',
      })),
    };
  }, [data, modes, pick, value]);

  if (loading && !data) return <Spinner />;
  const t = data?.totals;
  const tm = (m) => (metric === 'qty' ? t.by_mode[m].qty : t.by_mode[m].revenue);
  const channels = (data?.by_channel || []).filter((c) => mode === 'all' || c.mode === mode).filter((c) => c[metric] > 0);
  const channelTotal = channels.reduce((s, c) => s + c[metric], 0);
  const dishes = (data?.dishes || []).map((d) => ({ ...d, v: value(d) })).filter((d) => d.v > 0).sort((a, b) => b.v - a.v);
  const pages = Math.max(1, Math.ceil(branchesSorted.length / PAGE));
  const stack = { x: { stacked: true, grid: { display: false } }, y: { stacked: true, beginAtZero: true } };
  const tip = { callbacks: { label: (c) => `${c.dataset.label}: ${fmt(c.raw)}` } };

  const exportCsv = () => {
    const head = ['Branch', 'City', 'Region', 'Offline plates', 'Online plates', 'Not tagged plates', 'Online share',
      'Offline revenue', 'Online revenue', 'Not tagged revenue', 'Total plates', 'Total revenue'];
    const esc = (v) => `"${String(v ?? '').replace(/"/g, '""')}"`;
    const lines = branchesSorted.map((b) => [b.name, b.city, b.region, b.qty.offline, b.qty.online, b.qty.untagged,
      b.online_share == null ? '' : (b.online_share * 100).toFixed(1), b.revenue.offline, b.revenue.online,
      b.revenue.untagged, b.total_qty, b.total_revenue].map(esc).join(','));
    const url = URL.createObjectURL(new Blob([[head.map(esc).join(','), ...lines].join('\n')], { type: 'text/csv' }));
    const a = document.createElement('a');
    a.href = url; a.download = `branches_${data.period.start}_to_${data.period.end}.csv`; a.click();
    URL.revokeObjectURL(url);
  };
  const th = (key, text, right = true) => (
    <th className={`py-2 px-2 font-semibold ${right ? 'text-right' : 'text-left'}`}>
      <button type="button" className="inline-flex items-center gap-1 min-h-[36px] hover:text-slate-900"
        onClick={() => setSort((s) => ({ key, dir: s.key === key ? -s.dir : key === 'name' || key === 'city' ? 1 : -1 }))}>
        {text}{sort.key === key && <span aria-hidden>{sort.dir > 0 ? '▲' : '▼'}</span>}
      </button>
    </th>);

  return (
    <div className="max-w-7xl mx-auto space-y-5">
      <PageHeader title="Online vs offline" subtitle="Sales by order type across branches. Offline = dine-in and counter parcel. Online = delivery apps." />

      {/* Filters */}
      <div className="flex flex-wrap items-center gap-2">
        <Toggle label="Period" value={days} onChange={setDays} options={PERIODS} />
        <BranchPicker branches={data?.filters.branches || []} selected={selected} setSelected={setSelected} />
        {(data?.filters.cities || []).length > 1 && (
          <select className={input} value={city} onChange={(e) => setCity(e.target.value)} aria-label="City">
            <option value="">All cities</option>
            {data.filters.cities.map((c) => <option key={c} value={c}>{c}</option>)}
          </select>)}
        {(data?.filters.regions || []).length > 0 && (
          <select className={input} value={regionId} onChange={(e) => setRegionId(e.target.value)} aria-label="Region">
            <option value="">All regions</option>
            {data.filters.regions.map((r) => <option key={r.id} value={r.id}>{r.name}</option>)}
          </select>)}
        {(selected.size > 0 || city || regionId) && (
          <button type="button" className={btnGhost} onClick={() => { setSelected(new Set()); setCity(''); setRegionId(''); }}>
            <X className="w-4 h-4" aria-hidden /> Clear filters
          </button>)}
      </div>
      <div className="flex flex-wrap items-center gap-2">
        <Toggle label="Order type" value={mode} onChange={setMode}
          options={[['all', 'All orders'], ['offline', `${MODE.offline.icon} Offline`], ['online', `${MODE.online.icon} Online`]]} />
        <Toggle label="Measure" value={metric} onChange={setMetric} options={[['qty', 'Plates'], ['revenue', '₹ Revenue']]} />
        {loading && <span className="text-sm text-slate-500">Updating…</span>}
      </div>
      {error && <ErrorBox message={error} />}

      {data && (<>
        {/* Totals */}
        <div className="grid grid-cols-2 lg:grid-cols-5 gap-3">
          {[
            { label: `${mode === 'all' ? 'Total' : MODE[mode].label} ${unit}`, value: fmt(modes.reduce((s, m) => s + tm(m), 0)), sub: `${data.period.days} days · ${t.branches_with_sales} of ${t.branches_selected} branches with sales` },
            { label: `${MODE.offline.icon} Offline`, value: fmt(tm('offline')), sub: MODE.offline.hint, color: MODE.offline.color },
            { label: `${MODE.online.icon} Online`, value: fmt(tm('online')), sub: MODE.online.hint, color: MODE.online.color },
            { label: 'Online share', value: share(t.online_share), sub: 'Of plates with an order type' },
            { label: `${MODE.untagged.icon} Not tagged`, value: share(t.tagged_share == null ? null : 1 - t.tagged_share), sub: 'Import a report with "Order Type" to split these' },
          ].map((s) => (
            <div key={s.label} className="bg-white rounded-2xl border border-slate-200 p-4 min-w-0" style={s.color ? { borderLeft: `6px solid ${s.color}` } : undefined}>
              <p className="text-xs font-black uppercase tracking-wider text-slate-500">{s.label}</p>
              <p className="text-2xl font-black text-slate-900 mt-1 truncate">{s.value}</p>
              <p className="text-xs text-slate-500 mt-1">{s.sub}</p>
            </div>))}
        </div>

        {t.qty === 0 ? (
          <Card><p className="text-slate-600">No sales in this period for the chosen branches. Import item sales on the Import data page.</p></Card>
        ) : (<>
          <div className="grid gap-5 lg:grid-cols-3">
            <Card title={trend.weekly ? `Week by week (${unit})` : `Day by day (${unit})`} className="lg:col-span-2">
              <div className="h-72"><Bar data={trend.data} options={{ responsive: true, maintainAspectRatio: false, scales: stack,
                plugins: { ...NO_LABELS, tooltip: { mode: 'index', ...tip }, legend: { position: 'bottom' } } }} /></div>
            </Card>
            <Card title="By order type">
              <div className="h-56"><Doughnut data={{ labels: channels.map((c) => `${CHANNEL_ICON[c.channel] || ''} ${c.label}`),
                datasets: [{ data: channels.map((c) => c[metric]), backgroundColor: channels.map((c) => CHANNEL_COLOR[c.channel] || '#a8a29e') }] }}
                options={{ responsive: true, maintainAspectRatio: false, cutout: '60%', plugins: { ...NO_LABELS, legend: { display: false }, tooltip: tip } }} /></div>
              <ul className="mt-3 space-y-1.5 text-sm">
                {channels.map((c) => (
                  <li key={c.channel} className="flex items-center justify-between gap-2">
                    <span className="flex items-center gap-2"><span className="w-3 h-3 rounded-sm" style={{ background: CHANNEL_COLOR[c.channel] }} aria-hidden />
                      {CHANNEL_ICON[c.channel]} {c.label}</span>
                    <span className="font-semibold">{fmt(c[metric])} <span className="text-slate-400">({Math.round((c[metric] / channelTotal) * 100)}%)</span></span>
                  </li>))}
              </ul>
            </Card>
          </div>

          <div className="grid gap-5 lg:grid-cols-3">
            <Card title={`Top ${topBranches.labels.length} branches`} className="lg:col-span-2">
              <div style={{ height: Math.max(180, topBranches.labels.length * 30 + 60) }}>
                <Bar data={topBranches} options={{ indexAxis: 'y', responsive: true, maintainAspectRatio: false,
                  scales: { x: { stacked: true, beginAtZero: true }, y: { stacked: true, grid: { display: false } } },
                  plugins: { ...NO_LABELS, tooltip: { mode: 'index', ...tip }, legend: { position: 'bottom' } } }} />
              </div>
            </Card>
            <Card title="By meal period">
              <div className="h-64"><Bar data={{ labels: data.dayparts.map((p) => p.daypart.replace('_', ' ').replace(/^./, (c) => c.toUpperCase())),
                datasets: modes.filter((m) => m !== 'untagged' || data.dayparts.some((p) => p.qty.untagged > 0)).map((m) => ({
                  label: `${MODE[m].icon} ${MODE[m].label}`, data: data.dayparts.map((p) => p.qty[m] || 0), backgroundColor: MODE[m].color, stack: 's' })) }}
                options={{ responsive: true, maintainAspectRatio: false, scales: stack,
                  plugins: { ...NO_LABELS, legend: { position: 'bottom' }, tooltip: { mode: 'index', callbacks: { label: (c) => `${c.dataset.label}: ${num(c.raw)} plates` } } } }} /></div>
            </Card>
          </div>

          {/* Every branch: search, sort, pages, CSV */}
          <Card title={`All branches (${branchesSorted.length})`} action={
            <button type="button" className={btnGhost} onClick={exportCsv}><Download className="w-4 h-4" aria-hidden /> CSV</button>}>
            <label className="relative block mb-3 max-w-sm">
              <Search className="w-4 h-4 absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" aria-hidden />
              <input className={`${input} w-full pl-9`} placeholder="Search branches" value={q} onChange={(e) => { setQ(e.target.value); setPage(0); }} />
            </label>
            <div className="overflow-x-auto -mx-2">
              <table className="w-full text-sm min-w-[640px]">
                <thead className="text-slate-500 border-b border-slate-100"><tr>
                  {th('name', 'Branch', false)}{th('city', 'City', false)}
                  {th('offline', `${MODE.offline.icon} Offline`)}{th('online', `${MODE.online.icon} Online`)}
                  {th('online_share', 'Online share')}{th('total', `${mode === 'all' ? 'Total' : MODE[mode].label} ${unit}`)}
                </tr></thead>
                <tbody>
                  {branchesSorted.slice(page * PAGE, page * PAGE + PAGE).map((b) => (
                    <tr key={b.id} className="border-b border-slate-50 hover:bg-orange-50/40">
                      <td className="py-2 px-2"><button type="button" className="font-semibold text-slate-800 hover:text-orange-600 text-left min-h-[36px]"
                        title="Show only this branch" onClick={() => setSelected(new Set([b.id]))}>{b.name}</button></td>
                      <td className="py-2 px-2 text-slate-600">{b.city || '—'}</td>
                      <td className="py-2 px-2 text-right">{fmt(pick(b).offline)}</td>
                      <td className="py-2 px-2 text-right">{fmt(pick(b).online)}</td>
                      <td className="py-2 px-2"><div className="flex items-center justify-end gap-2">
                        <div className="w-20"><SplitBar qty={b.qty} /></div><span className="w-10 text-right font-semibold">{share(b.online_share)}</span></div></td>
                      <td className="py-2 px-2 text-right font-black">{fmt(value(b))}</td>
                    </tr>))}
                  {branchesSorted.length === 0 && <tr><td colSpan={6} className="py-4 px-2 text-slate-500">No branch matches.</td></tr>}
                </tbody>
              </table>
            </div>
            {pages > 1 && (
              <div className="flex items-center justify-between mt-3 text-sm">
                <button type="button" className={btnGhost} disabled={page === 0} onClick={() => setPage((p) => p - 1)}>← Previous</button>
                <span className="text-slate-600">Page {page + 1} of {pages}</span>
                <button type="button" className={btnGhost} disabled={page >= pages - 1} onClick={() => setPage((p) => p + 1)}>Next →</button>
              </div>)}
          </Card>

          <Card title={`Dishes by ${unit}`} action={dishes.length > 12 && (
            <button type="button" className="text-sm font-semibold text-orange-600 min-h-[40px]" onClick={() => setAllDishes((v) => !v)}>
              {allDishes ? 'Show top 12' : `Show all ${dishes.length}`}</button>)}>
            <ul className="divide-y divide-slate-50">
              {(allDishes ? dishes : dishes.slice(0, 12)).map((d) => {
                const tagged = (d.qty.offline || 0) + (d.qty.online || 0);
                return (
                  <li key={d.name} className="py-2 grid grid-cols-[1fr_auto] sm:grid-cols-[14rem_1fr_auto] items-center gap-x-4 gap-y-1">
                    <span className="font-semibold text-slate-800 truncate">{d.name}</span>
                    <span className="hidden sm:block"><SplitBar qty={d.qty} /></span>
                    <span className="text-right text-sm"><b>{fmt(d.v)}</b>
                      <span className="text-slate-500"> · {MODE.online.icon} {tagged ? Math.round((d.qty.online / tagged) * 100) : 0}% online</span></span>
                  </li>);
              })}
            </ul>
          </Card>
        </>)}
        <p className="text-xs text-slate-400">
          {data.period.start} to {data.period.end}. Plates are summed per day, dish and order type in the database, so this page stays fast with
          thousands of orders and hundreds of branches.
        </p>
      </>)}
    </div>
  );
}
