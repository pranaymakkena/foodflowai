import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Download, Printer } from 'lucide-react';
import { api, parseApiError } from '../api/api';
import useLocations, { LocationPicker } from '../hooks/useLocations';
import { Card, ErrorBox, PageHeader, Spinner, Stat, btn, btnGhost, fmtDate, input, usd } from '../components/ui';
import { fromLbs, isoLocal, weightUnit } from '../utils/market';
import { useAuth } from '../context/AuthContext';

const thisMonth = () => isoLocal().slice(0, 7);

export default function ROIDashboard() {
  const { user } = useAuth();
  const canEdit = ['owner', 'admin'].includes(user?.role);
  const { locations, locationId, setLocationId } = useLocations();
  const [scope, setScope] = useState('org');     // org | location
  const [days, setDays] = useState(30);
  const [roi, setRoi] = useState(null);
  const [baseline, setBaseline] = useState(undefined);
  const [monthly, setMonthly] = useState(null);
  const [form, setForm] = useState({ start_date: '', end_date: '', manual_waste_cost_usd: '' });
  const [month, setMonth] = useState(thisMonth());
  const [error, setError] = useState('');
  const loc = scope === 'location' ? locationId : null;

  const load = useCallback(async () => {
    setError('');
    const q = loc ? `location_id=${loc}&` : '';
    try {
      const [r, b, m] = await Promise.all([
        api.get(`/roi/summary?${q}comparison_days=${days}`),
        api.get(`/roi/baseline?${q}`),
        api.get(`/roi/monthly-breakdown?${q}months=6`),
      ]);
      setRoi(r.data); setBaseline(b.data); setMonthly(m.data);
    } catch (e) { setError(parseApiError(e, 'Could not load ROI')); }
  }, [loc, days]);

  useEffect(() => { load(); }, [load]);

  const saveBaseline = async (e) => {
    e.preventDefault();
    try {
      await api.post('/roi/baseline', {
        location_id: loc, start_date: form.start_date, end_date: form.end_date,
        manual_waste_cost_usd: form.manual_waste_cost_usd === '' ? null : Number(form.manual_waste_cost_usd),
      });
      load();
    } catch (err) { setError(parseApiError(err, 'Could not save baseline')); }
  };

  const download = async (kind) => {
    const q = `month=${month}${loc ? `&location_id=${loc}` : ''}`;
    try {
      const r = await api.get(`/roi/report.${kind}?${q}`, { responseType: kind === 'csv' ? 'blob' : 'text' });
      if (kind === 'csv') {
        const url = URL.createObjectURL(r.data);
        Object.assign(document.createElement('a'), { href: url, download: `foodflow_roi_${month}.csv` }).click();
        URL.revokeObjectURL(url);
      } else {
        const w = window.open('', '_blank', 'noopener');
        if (w) { w.document.write(r.data); w.document.close(); }
      }
    } catch (err) { setError(parseApiError(err, 'Report unavailable')); }
  };

  if (!roi) return <div className="max-w-5xl mx-auto py-4 px-4"><ErrorBox message={error} />{!error && <Spinner />}</div>;
  const verified = roi.verified_savings_usd != null;

  return (
    <div className="max-w-5xl mx-auto space-y-5 py-4 px-4">
      <PageHeader title="Financial impact" subtitle="Waste cost compared with your baseline, and what FoodFlow AI costs you.">
        <select value={scope} onChange={(e) => setScope(e.target.value)} className={input} aria-label="Scope">
          <option value="org">All locations</option><option value="location">One location</option>
        </select>
        {scope === 'location' && <LocationPicker locations={locations} locationId={locationId} setLocationId={setLocationId} />}
        <select value={days} onChange={(e) => setDays(Number(e.target.value))} className={input} aria-label="Period">
          {[30, 60, 90].map((d) => <option key={d} value={d}>Last {d} days</option>)}
        </select>
      </PageHeader>
      <ErrorBox message={error} />

      <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
        <Stat label="Verified savings" value={usd(roi.verified_savings_usd)} tone={verified && roi.verified_savings_usd > 0 ? 'green' : 'slate'}
          sub={verified ? roi.savings_method : 'not enough evidence yet'} />
        <Stat label="Estimated savings" value={usd(roi.estimated_savings_usd)} sub="includes estimates" />
        <Stat label="Addressable waste" value={usd(roi.addressable_waste_usd)} sub="logged as overproduction" tone="orange" />
        <Stat label="Net benefit / ROI" value={usd(roi.net_benefit_usd)} sub={roi.roi_pct == null ? 'after subscription cost' : `${roi.roi_pct}% ROI`}
          tone={roi.net_benefit_usd > 0 ? 'green' : roi.net_benefit_usd < 0 ? 'red' : 'slate'} />
      </div>

      <div className="grid gap-5 lg:grid-cols-2">
        <Card title="How it's calculated">
          <table className="w-full text-sm"><tbody>
            <tr className="border-b border-slate-50"><td className="py-1.5 text-slate-600">Baseline waste ({fmtDate(roi.baseline.start)} – {fmtDate(roi.baseline.end)})</td><td className="py-1.5 text-right font-semibold">{usd(roi.baseline.waste_cost_usd, 2)}</td></tr>
            <tr className="border-b border-slate-50"><td className="py-1.5 text-slate-600">This period ({fmtDate(roi.period.start)} – {fmtDate(roi.period.end)})</td><td className="py-1.5 text-right font-semibold">{usd(roi.period.waste_cost_usd, 2)}</td></tr>
            <tr className="border-b border-slate-50"><td className="py-1.5 text-slate-600">Waste savings ({roi.savings_method || '—'})</td><td className="py-1.5 text-right font-semibold">{usd(roi.estimated_savings_usd, 2)}</td></tr>
            <tr className="border-b border-slate-50"><td className="py-1.5 text-slate-600">FoodFlow AI subscription</td><td className="py-1.5 text-right font-semibold">− {usd(roi.subscription_cost_usd, 2)}</td></tr>
            <tr><td className="py-1.5 font-bold">Net benefit (verified only)</td><td className="py-1.5 text-right font-black">{usd(roi.net_benefit_usd, 2)}</td></tr>
          </tbody></table>
          <ul className="mt-3 space-y-1 text-xs text-slate-500 list-disc list-inside">{roi.notes.map((n, i) => <li key={i}>{n}</li>)}</ul>
        </Card>

        <Card title="Baseline">
          {baseline ? (
            <p className="text-sm text-slate-700 mb-3">Using <strong>{fmtDate(baseline.start_date)} – {fmtDate(baseline.end_date)}</strong>
              {baseline.manual_waste_cost_usd != null ? ` with ${usd(baseline.manual_waste_cost_usd, 2)} entered manually` : ''}.</p>
          ) : (
            <p className="text-sm text-slate-600 mb-3">Pick a period from before you started using FoodFlow AI (at least 7 days). Without one, savings stay "estimated".</p>
          )}
          {canEdit && (
            <form onSubmit={saveBaseline} className="grid grid-cols-2 gap-2 text-sm">
              <label className="flex flex-col gap-1">From<input required type="date" className={input} value={form.start_date} onChange={(e) => setForm({ ...form, start_date: e.target.value })} /></label>
              <label className="flex flex-col gap-1">To<input required type="date" className={input} value={form.end_date} onChange={(e) => setForm({ ...form, end_date: e.target.value })} /></label>
              <label className="flex flex-col gap-1 col-span-2">Waste cost in that period, if you tracked it elsewhere (optional)
                <input type="number" min="0" step="0.01" className={input} value={form.manual_waste_cost_usd} onChange={(e) => setForm({ ...form, manual_waste_cost_usd: e.target.value })} placeholder="e.g. 1840" /></label>
              <button className={`${btn} col-span-2`}>{baseline ? 'Replace baseline' : 'Set baseline'}</button>
            </form>
          )}
        </Card>
      </div>

      <Card title="Monthly report" action={
        <div className="flex flex-wrap gap-2">
          <input type="month" value={month} onChange={(e) => setMonth(e.target.value)} className={`${input} w-40 max-w-full`} aria-label="Report month" />
          <button onClick={() => download('csv')} className={btnGhost}><Download className="w-4 h-4" /> CSV</button>
          <button onClick={() => download('html')} className={btnGhost}><Printer className="w-4 h-4" /> Print / PDF</button>
        </div>}>
        {monthly && (
          <table className="w-full text-sm">
            <thead><tr className="text-xs font-bold text-slate-500 uppercase tracking-wider border-b border-slate-100">
              <th className="pb-2 text-left">Month</th><th className="pb-2 text-right">Waste ({weightUnit()})</th><th className="pb-2 text-right">Waste cost</th><th className="pb-2 text-right">Sales</th>
            </tr></thead>
            <tbody>{monthly.months.map((m) => (
              <tr key={m.month} className="border-b border-slate-50">
                <td className="py-1.5">{m.label}</td><td className="py-1.5 text-right">{m.records ? fromLbs(m.waste_lbs).toFixed(1) : '—'}</td>
                <td className="py-1.5 text-right">{m.records ? usd(m.waste_cost_usd) : '—'}</td><td className="py-1.5 text-right">{usd(m.sales_usd)}</td>
              </tr>))}
            </tbody>
          </table>
        )}
        {error.includes('plan') && <p className="text-xs text-slate-500 mt-2">Reports are part of Growth. <Link to="/plans" className="underline">See plans</Link></p>}
      </Card>
    </div>
  );
}
