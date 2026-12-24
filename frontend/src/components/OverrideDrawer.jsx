import React, { useEffect, useRef, useState } from 'react';
import { api, parseApiError } from '../api/api';
import { X } from 'lucide-react';
import { btn, btnGhost, input } from './ui';

const TYPES = [
  ['PROMO', 'Promo', 'A price promotion or special'],
  ['VIRAL_SPIKE', 'Viral spike', 'A social post or review is driving traffic'],
  ['LOCAL_EVENT', 'Local event', 'A game, concert, festival or similar nearby'],
];
const DAYPARTS = [['', 'Whole day'], ['breakfast', 'Breakfast'], ['lunch', 'Lunch'], ['dinner', 'Dinner'], ['late_night', 'Late night']];

/**
 * Add a promo / spike / event on top of the model forecast for one menu item, switch active ones off, and check
 * today's sales pace. The forecast, prep list and purchasing all pick the change up straight away.
 */
export default function OverrideDrawer({ open, onClose, locationId, today, items, overrides, canAllLocations, onChanged }) {
  const blank = () => ({
    item: '', type: 'PROMO', start: today, end: today, daypart: '', lift: '', units: '', discount: '', label: '', notes: '', allLocations: false,
  });
  const [f, setF] = useState(blank);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState({ text: '', ok: true });
  const [pace, setPace] = useState(null);
  const closeRef = useRef(null);

  useEffect(() => { if (open) { setF(blank()); setMsg({ text: '', ok: true }); setPace(null); setTimeout(() => closeRef.current?.focus(), 0); } }, [open, locationId]); // eslint-disable-line
  useEffect(() => {
    if (!open) return undefined;
    const onKey = (e) => { if (e.key === 'Escape') onClose(); };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [open, onClose]);
  if (!open) return null;

  const set = (k, v) => setF((p) => ({ ...p, [k]: v }));
  const lift = f.lift === '' ? null : Number(f.lift);
  const discount = f.discount === '' ? null : Number(f.discount);
  const discountOnly = f.type === 'PROMO' && (lift === null || lift === 0) && !Number(f.units) && discount > 0;

  const submit = async (e) => {
    e.preventDefault();
    setBusy(true); setMsg({ text: '', ok: true });
    const chosen = items.find((i) => i.menu_item_name === f.item);
    try {
      const res = await api.post('/forecast/overrides', {
        location_id: f.allLocations ? null : locationId,
        menu_item_id: chosen?.menu_item_id || null, menu_item_name: f.item,
        daypart: f.daypart || null, start_date: f.start, end_date: f.end, override_type: f.type,
        multiplier: lift === null ? 1 : 1 + lift / 100, additive_units: Number(f.units) || 0,
        discount_pct: f.type === 'PROMO' && discount > 0 ? discount / 100 : null,
        label: f.label || null, notes: f.notes || null,
      });
      const prep = (res.data.prep || []).find((p) => p.recalculated);
      setMsg({ ok: true, text: `Added: ${res.data.override.tag}.${prep ? ` Today's prep list was updated${prep.top_ups?.length ? `; ${prep.top_ups.length} item(s) need a top-up` : ''}.` : ''}` });
      setF(blank());
      onChanged();
    } catch (x) { setMsg({ ok: false, text: parseApiError(x, 'Could not add the override') }); } finally { setBusy(false); }
  };

  const off = async (id) => {
    setBusy(true); setMsg({ text: '', ok: true });
    try { await api.post(`/forecast/overrides/${id}/deactivate`); onChanged(); }
    catch (x) { setMsg({ ok: false, text: parseApiError(x, 'Could not switch it off') }); } finally { setBusy(false); }
  };

  const checkPace = async () => {
    setBusy(true); setMsg({ text: '', ok: true });
    try { const r = await api.post(`/forecast/nowcast/${locationId}`, {}); setPace(r.data); if (r.data.spikes.length) onChanged(); }
    catch (x) { setMsg({ ok: false, text: parseApiError(x, 'Could not check the pace') }); } finally { setBusy(false); }
  };

  return (
    <div className="fixed inset-0 z-50 flex justify-end" role="dialog" aria-modal="true" aria-label="Spike or promo override">
      <button type="button" aria-label="Close" className="absolute inset-0 bg-slate-900/40" onClick={onClose} tabIndex={-1} />
      <div className="relative w-full sm:w-[28rem] max-w-full bg-white h-full overflow-y-auto shadow-xl p-5 space-y-5">
        <div className="flex items-start justify-between gap-3">
          <div>
            <h2 className="text-lg font-black text-slate-900">📣 Busy day / promo</h2>
            <p className="text-xs text-slate-500 mt-0.5">Change tomorrow's or today's numbers for one item. Prep and purchasing update right away.</p>
          </div>
          <button ref={closeRef} type="button" onClick={onClose} aria-label="Close" className="p-1 rounded-lg hover:bg-slate-100"><X className="w-5 h-5" /></button>
        </div>

        {msg.text && <p role="status" className={`text-sm rounded-xl px-3 py-2 ${msg.ok ? 'bg-green-50 text-green-800' : 'bg-red-50 text-red-700'}`}>{msg.text}</p>}

        <form onSubmit={submit} className="space-y-3 text-sm">
          <label className="block"><span className="text-xs font-bold text-slate-500 uppercase tracking-wider">Menu item</span>
            <select required className={`${input} w-full mt-1`} value={f.item} onChange={(e) => set('item', e.target.value)}>
              <option value="">Choose…</option>
              {items.map((i) => <option key={i.menu_item_name} value={i.menu_item_name}>{i.menu_item_name}</option>)}
            </select></label>

          <div role="radiogroup" aria-label="Type" className="grid grid-cols-3 gap-2">
            {TYPES.map(([k, label, hint]) => (
              <button key={k} type="button" role="radio" aria-checked={f.type === k} title={hint} onClick={() => set('type', k)}
                className={`px-2 py-2 rounded-xl text-xs font-bold border ${f.type === k ? 'bg-slate-900 text-white border-slate-900' : 'border-slate-200 text-slate-600'}`}>{label}</button>
            ))}
          </div>

          <div className="grid grid-cols-2 gap-2">
            <label className="block"><span className="text-xs font-bold text-slate-500">From</span>
              <input required type="date" className={`${input} w-full mt-1`} value={f.start} onChange={(e) => set('start', e.target.value)} /></label>
            <label className="block"><span className="text-xs font-bold text-slate-500">To</span>
              <input required type="date" className={`${input} w-full mt-1`} min={f.start} value={f.end} onChange={(e) => set('end', e.target.value)} /></label>
          </div>

          <label className="block"><span className="text-xs font-bold text-slate-500">Part of the day</span>
            <select className={`${input} w-full mt-1`} value={f.daypart} onChange={(e) => set('daypart', e.target.value)}>
              {DAYPARTS.map(([k, l]) => <option key={k} value={k}>{l}</option>)}
            </select></label>

          <div className="grid grid-cols-2 gap-2">
            <label className="block"><span className="text-xs font-bold text-slate-500">Expected lift %</span>
              <input type="number" step="any" min="-90" max="900" placeholder="e.g. 50" className={`${input} w-full mt-1`} value={f.lift} onChange={(e) => set('lift', e.target.value)} /></label>
            <label className="block"><span className="text-xs font-bold text-slate-500">Extra units</span>
              <input type="number" step="1" placeholder="e.g. 20" className={`${input} w-full mt-1`} value={f.units} onChange={(e) => set('units', e.target.value)} /></label>
          </div>

          {f.type === 'PROMO' && (
            <label className="block"><span className="text-xs font-bold text-slate-500">Discount % (optional)</span>
              <input type="number" step="any" min="1" max="90" placeholder="e.g. 20" className={`${input} w-full mt-1`} value={f.discount} onChange={(e) => set('discount', e.target.value)} />
              <span className="text-xs text-slate-400">
                {discountOnly ? 'With no lift or extra units, the model estimates the lift from past promos and lowers other items in the same group.'
                  : 'Also lowers other items in the same substitution group.'}
              </span></label>
          )}

          <label className="block"><span className="text-xs font-bold text-slate-500">Label (shown on tags)</span>
            <input maxLength={60} placeholder="e.g. BOGO Tuesday" className={`${input} w-full mt-1`} value={f.label} onChange={(e) => set('label', e.target.value)} /></label>
          <label className="block"><span className="text-xs font-bold text-slate-500">Notes</span>
            <textarea maxLength={500} rows={2} className={`${input} w-full mt-1`} value={f.notes} onChange={(e) => set('notes', e.target.value)} /></label>

          {canAllLocations && (
            <label className="flex items-center gap-2 text-xs text-slate-600">
              <input type="checkbox" checked={f.allLocations} onChange={(e) => set('allLocations', e.target.checked)} /> Apply to every location
            </label>
          )}

          <button className={`${btn} w-full`} disabled={busy || !f.item}>{busy ? 'Saving…' : 'Add override'}</button>
        </form>

        <div>
          <h3 className="text-xs font-bold text-slate-500 uppercase tracking-wider mb-2">Active today</h3>
          {overrides.length === 0 ? <p className="text-sm text-slate-400">None.</p> : (
            <ul className="space-y-2">
              {overrides.map((o) => (
                <li key={o.id} className="flex items-start justify-between gap-2 rounded-xl border border-slate-200 px-3 py-2 text-sm">
                  <span><strong>{o.menu_item_name}</strong><span className="block text-xs text-slate-500">{o.tag}{o.all_locations ? ' · all locations' : ''}</span></span>
                  <button type="button" disabled={busy} onClick={() => off(o.id)} className="text-xs font-bold text-red-600 hover:underline disabled:opacity-50">Turn off</button>
                </li>
              ))}
            </ul>
          )}
        </div>

        <div className="border-t border-slate-100 pt-4">
          <h3 className="text-xs font-bold text-slate-500 uppercase tracking-wider mb-1">Is something selling faster than planned?</h3>
          <p className="text-xs text-slate-500 mb-2">Compares today's sales so far with the expected pace for this time of day. Items at 1.5x or more get the rest of today scaled up.</p>
          <button type="button" className={btnGhost} disabled={busy} onClick={checkPace}>Check today's pace</button>
          {pace && (pace.spikes.length === 0 ? <p className="text-sm text-slate-600 mt-2">Nothing is running ahead of its forecast.</p> : (
            <ul className="mt-2 space-y-1 text-sm">
              {pace.spikes.map((s) => (
                <li key={s.menu_item_name} className="rounded-xl bg-rose-50 border border-rose-200 px-3 py-2">
                  <strong>{s.menu_item_name}</strong> at {s.velocity_ratio.toFixed(1)}x pace: today's total now about {Math.ceil(s.nowcast_qty)} (was {Math.ceil(s.forecast_qty)}).
                </li>
              ))}
            </ul>
          ))}
        </div>
      </div>
    </div>
  );
}
