import React, { useEffect, useState } from 'react';
import { getWasteSummary, getWasteRecords, createWasteRecord, parseApiError } from '../api/api';
import useLocations, { LocationPicker, NoLocations } from '../hooks/useLocations';
import { Link } from 'react-router-dom';
import { Plus, AlertCircle, Camera } from 'lucide-react';
import { fmtDateLocal, fromLbs, getMarket, isoLocal, marketInfo, money, toLbs } from '../utils/market';

const REASONS = [
  { id: 'overproduction', label: 'Overproduction', emoji: '📦' },
  { id: 'spoilage',       label: 'Spoilage',        emoji: '🦠' },
  { id: 'expiration',     label: 'Expiration',      emoji: '📅' },
  { id: 'prep_error',     label: 'Prep error',      emoji: '🍳' },
  { id: 'customer_return',label: 'Customer return', emoji: '↩️' },
  { id: 'storage',        label: 'Storage issue',   emoji: '🏭' },
  { id: 'other',          label: 'Other',            emoji: '❓' },
];

export default function WasteTracking() {
  const { locations, locationId, setLocationId, loading: locLoading } = useLocations();

  const [summary, setSummary] = useState(null);
  const [records, setRecords] = useState([]);
  const [loading, setLoading] = useState(true);
  const [showForm, setShowForm] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');

  const [form, setForm] = useState({
    item_name: '',
    item_type: 'ingredient',
    waste_lbs: '',
    waste_cost: '',
    reason: 'overproduction',
    notes: '',
    waste_date: isoLocal(),
  });

  const loadData = async () => {
    setLoading(true);
    try {
      const [sumRes, recRes] = await Promise.all([
        getWasteSummary({ days: 30, location_id: locationId }),
        getWasteRecords({ days: 30, location_id: locationId }),
      ]);
      setSummary(sumRes.data);
      setRecords(recRes.data);
    } catch (e) {
      setError(parseApiError(e, 'Failed to load waste data'));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { if (locationId) loadData(); }, [locationId]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setSaving(true);
    setError('');
    try {
      await createWasteRecord({
        ...form,
        waste_lbs: Math.round(toLbs(parseFloat(form.waste_lbs)) * 1000) / 1000,   // the server stores pounds
        waste_cost: form.waste_cost ? parseFloat(form.waste_cost) : undefined,
        location_id: locationId,
      });
      setSuccess('Waste record saved.');
      setShowForm(false);
      setForm(f => ({ ...f, item_name: '', waste_lbs: '', waste_cost: '', notes: '', reason: 'overproduction' }));
      loadData();
      setTimeout(() => setSuccess(''), 3000);
    } catch (e) {
      setError(parseApiError(e, 'Failed to save waste record'));
    } finally {
      setSaving(false);
    }
  };

  if (!locLoading && locations.length === 0) return <div className="max-w-4xl mx-auto py-4 px-4"><NoLocations /></div>;

  const inp = 'w-full border border-slate-200 rounded-xl px-3 py-2.5 text-sm font-semibold text-slate-800 focus:outline-none focus:border-orange-400 focus:ring-2 focus:ring-orange-100';

  return (
    <div className="max-w-4xl mx-auto space-y-6 py-4 px-4">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-black text-slate-900">Waste Tracking</h1>
          <p className="text-slate-500 text-sm">Record and analyze food waste to cut costs.</p>
        </div>
        <div className="flex flex-wrap items-center gap-2 w-full sm:w-auto min-w-0">
        <LocationPicker locations={locations} locationId={locationId} setLocationId={setLocationId} />
        {/* Computer-vision waste scan lives in Kitchen mode (phone camera, big buttons); staff confirm before saving */}
        <Link to="/kitchen/waste"
          className="flex items-center gap-2 bg-slate-900 hover:bg-slate-800 text-white font-bold px-4 py-2.5 rounded-xl transition-colors text-sm">
          <Camera className="w-4 h-4" aria-hidden />
          Scan with camera
        </Link>
        <button
          onClick={() => setShowForm(s => !s)}
          className="flex items-center gap-2 bg-orange-500 hover:bg-orange-600 text-white font-bold px-4 py-2.5 rounded-xl transition-colors text-sm"
        >
          <Plus className="w-4 h-4" />
          Log waste
        </button>
        </div>
      </div>

      {error && (
        <div className="flex items-center gap-2 p-3 bg-red-50 border border-red-200 rounded-xl text-sm text-red-700">
          <AlertCircle className="w-4 h-4" /> {error}
        </div>
      )}
      {success && (
        <div className="p-3 bg-green-50 border border-green-200 rounded-xl text-sm text-green-700 font-semibold">
          ✅ {success}
        </div>
      )}

      {/* Log waste form */}
      {showForm && (
        <form onSubmit={handleSubmit} className="bg-white rounded-2xl border border-slate-200 p-5 space-y-4">
          <h2 className="font-black text-slate-900">Log waste</h2>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div className="sm:col-span-2">
              <label className="block text-xs font-bold text-slate-600 uppercase tracking-widest mb-1">Item name</label>
              <input required value={form.item_name} onChange={e => setForm(f => ({ ...f, item_name: e.target.value }))}
                placeholder={getMarket() === 'IN' ? 'e.g. Paneer, Chicken Biryani' : 'e.g. Chicken Breast, Caesar Salad'} className={inp} />
            </div>
            <div>
              <label className="block text-xs font-bold text-slate-600 uppercase tracking-widest mb-1">Item type</label>
              <select value={form.item_type} onChange={e => setForm(f => ({ ...f, item_type: e.target.value }))} className={inp}>
                <option value="ingredient">Ingredient</option>
                <option value="menu_item">Menu item (prepared)</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-bold text-slate-600 uppercase tracking-widest mb-1">Date</label>
              <input type="date" value={form.waste_date} onChange={e => setForm(f => ({ ...f, waste_date: e.target.value }))} className={inp} />
            </div>
            <div>
              <label className="block text-xs font-bold text-slate-600 uppercase tracking-widest mb-1">Quantity ({marketInfo().weightLong})</label>
              <input required type="number" step="any" min="0.01" value={form.waste_lbs}
                onChange={e => setForm(f => ({ ...f, waste_lbs: e.target.value }))}
                placeholder="e.g. 2.5" className={inp} />
            </div>
            <div>
              <label className="block text-xs font-bold text-slate-600 uppercase tracking-widest mb-1">Cost ({getMarket() === 'IN' ? '₹' : 'USD'}, optional)</label>
              <input type="number" step="0.01" min="0" value={form.waste_cost}
                onChange={e => setForm(f => ({ ...f, waste_cost: e.target.value }))}
                placeholder={getMarket() === 'IN' ? 'e.g. 450' : 'e.g. 8.75'} className={inp} />
            </div>
            <div className="sm:col-span-2">
              <label className="block text-xs font-bold text-slate-600 uppercase tracking-widest mb-2">Reason</label>
              <div className="flex flex-wrap gap-2">
                {REASONS.map(r => (
                  <button key={r.id} type="button"
                    onClick={() => setForm(f => ({ ...f, reason: r.id }))}
                    className={`px-3 py-1.5 rounded-full text-xs font-bold border transition-all ${
                      form.reason === r.id
                        ? 'bg-orange-500 text-white border-orange-500'
                        : 'bg-white text-slate-600 border-slate-200 hover:border-orange-300'
                    }`}
                  >
                    {r.emoji} {r.label}
                  </button>
                ))}
              </div>
            </div>
            <div className="sm:col-span-2">
              <label className="block text-xs font-bold text-slate-600 uppercase tracking-widest mb-1">Notes (optional)</label>
              <textarea value={form.notes} onChange={e => setForm(f => ({ ...f, notes: e.target.value }))}
                rows={2} placeholder="Any additional context…" className={inp + ' resize-none'} />
            </div>
          </div>
          <div className="flex gap-3">
            <button type="submit" disabled={saving}
              className="bg-orange-500 hover:bg-orange-600 disabled:opacity-50 text-white font-bold px-5 py-2.5 rounded-xl text-sm transition-colors">
              {saving ? 'Saving…' : 'Save record'}
            </button>
            <button type="button" onClick={() => setShowForm(false)}
              className="text-slate-500 hover:text-slate-700 font-semibold text-sm px-4 py-2.5 rounded-xl border border-slate-200">
              Cancel
            </button>
          </div>
        </form>
      )}

      {/* Summary cards */}
      {summary && summary.total_records > 0 && (
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
          <div className="bg-white rounded-2xl border border-slate-200 p-4">
            <p className="text-xs font-bold text-slate-500 uppercase tracking-widest mb-1">Total waste (30d)</p>
            <p className="text-3xl font-black text-slate-900">{fromLbs(summary.total_waste_lbs).toFixed(1)}<span className="text-base font-semibold text-slate-500 ml-1">{marketInfo().weightLong}</span></p>
          </div>
          <div className="bg-white rounded-2xl border border-slate-200 p-4">
            <p className="text-xs font-bold text-slate-500 uppercase tracking-widest mb-1">Estimated cost (30d)</p>
            <p className="text-3xl font-black text-red-600">{money(summary.total_waste_cost_usd, 2)}</p>
          </div>
          <div className="bg-white rounded-2xl border border-slate-200 p-4">
            <p className="text-xs font-bold text-slate-500 uppercase tracking-widest mb-1">Records logged</p>
            <p className="text-3xl font-black text-slate-900">{summary.total_records}</p>
          </div>
        </div>
      )}

      {/* Top waste items */}
      {summary?.top_waste_items?.length > 0 && (
        <div className="bg-white rounded-2xl border border-slate-200 p-5">
          <h2 className="font-black text-slate-900 mb-4">Top waste items</h2>
          <div className="space-y-3">
            {summary.top_waste_items.slice(0, 8).map((item, i) => (
              <div key={item.item} className="flex items-center justify-between gap-4">
                <div className="flex items-center gap-3 min-w-0">
                  <span className="text-sm font-bold text-slate-400 w-5">{i + 1}</span>
                  <span className="font-semibold text-slate-800 truncate">{item.item}</span>
                </div>
                <div className="flex items-center gap-4 text-sm flex-shrink-0">
                  <span className="text-slate-600">{fromLbs(item.waste_lbs).toFixed(1)} {marketInfo().weightLong}</span>
                  {item.waste_cost_usd > 0 && (
                    <span className="font-bold text-red-600">{money(item.waste_cost_usd, 2)}</span>
                  )}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* By reason breakdown */}
      {summary?.by_reason && Object.keys(summary.by_reason).length > 0 && (
        <div className="bg-white rounded-2xl border border-slate-200 p-5">
          <h2 className="font-black text-slate-900 mb-4">By reason</h2>
          <div className="grid grid-cols-2 sm:grid-cols-3 gap-3">
            {Object.entries(summary.by_reason).map(([reason, data]) => {
              const reasonDef = REASONS.find(r => r.id === reason) || { emoji: '❓', label: reason };
              return (
                <div key={reason} className="bg-slate-50 rounded-xl p-3">
                  <p className="text-sm font-bold text-slate-700">{reasonDef.emoji} {reasonDef.label}</p>
                  <p className="text-lg font-black text-slate-900 mt-1">{fromLbs(data.waste_lbs).toFixed(1)} <span className="text-sm font-semibold text-slate-500">{marketInfo().weightLong}</span></p>
                  <p className="text-xs text-slate-400">{data.count} record{data.count !== 1 ? 's' : ''}</p>
                </div>
              );
            })}
          </div>
        </div>
      )}

      {/* Records table */}
      <div className="bg-white rounded-2xl border border-slate-200 p-5">
        <h2 className="font-black text-slate-900 mb-4">Recent records</h2>
        {loading ? (
          <div className="text-center py-8 text-slate-400">Loading…</div>
        ) : records.length === 0 ? (
          <div className="text-center py-12">
            <p className="text-4xl mb-3">♻️</p>
            <p className="font-bold text-slate-700">No waste records yet</p>
            <p className="text-sm text-slate-400 mt-1">Click "Log waste" above to start tracking.</p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="text-left text-xs font-bold text-slate-500 uppercase tracking-widest border-b border-slate-100">
                  <th className="pb-3 pr-4">Date</th>
                  <th className="pb-3 pr-4">Item</th>
                  <th className="pb-3 pr-4">Reason</th>
                  <th className="pb-3 pr-4 text-right">{marketInfo().weightLong === 'kg' ? 'Kg' : 'Lbs'}</th>
                  <th className="pb-3 text-right">Cost</th>
                </tr>
              </thead>
              <tbody>
                {records.slice(0, 50).map(r => {
                  const reasonDef = REASONS.find(x => x.id === r.reason) || { emoji: '❓', label: r.reason || 'Other' };
                  return (
                    <tr key={r.id} className="border-b border-slate-50 hover:bg-slate-50 transition-colors">
                      <td className="py-2.5 pr-4 text-slate-500">{fmtDateLocal(r.waste_date)}</td>
                      <td className="py-2.5 pr-4 font-semibold text-slate-800">{r.item_name || '—'}</td>
                      <td className="py-2.5 pr-4 text-slate-500">{reasonDef.emoji} {reasonDef.label}</td>
                      <td className="py-2.5 pr-4 text-right font-semibold text-slate-700">{fromLbs(r.waste_lbs || 0).toFixed(1)}</td>
                      <td className="py-2.5 text-right font-bold text-red-600">
                        {r.waste_cost ? money(r.waste_cost, 2) : '—'}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
