import React, { useEffect, useRef, useState } from 'react';
import { X } from 'lucide-react';
import { api, parseApiError } from '../api/api';
import { btn, input } from './ui';
import { fmtDateLocal } from '../utils/market';

const DAYPARTS = [['', 'Whole day'], ['breakfast', 'Breakfast'], ['lunch', 'Lunch'], ['dinner', 'Dinner']];

/**
 * A known bulk order (party, office lunch, tour group): extra plates of one dish on one day, added on top of the
 * forecast. Saved as a demand override labelled "Bulk order", so today's prep list updates straight away and it can be
 * switched off from Busy day / promo.
 */
export default function BulkOrderDialog({ open, onClose, locationId, today, items, onChanged }) {
  const blank = () => ({ item: '', date: today, daypart: '', plates: '', who: '' });
  const [f, setF] = useState(blank);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState({ text: '', ok: true });
  const closeRef = useRef(null);
  useEffect(() => { if (open) { setF(blank()); setMsg({ text: '', ok: true }); setTimeout(() => closeRef.current?.focus(), 0); } }, [open, locationId]); // eslint-disable-line
  useEffect(() => {
    if (!open) return undefined;
    const onKey = (e) => { if (e.key === 'Escape') onClose(); };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [open, onClose]);
  if (!open) return null;
  const set = (k, v) => setF((p) => ({ ...p, [k]: v }));

  const submit = async (e) => {
    e.preventDefault();
    const plates = Math.round(Number(f.plates));
    if (!f.item || !(plates > 0)) return;
    setBusy(true); setMsg({ text: '', ok: true });
    const chosen = items.find((i) => i.menu_item_name === f.item);
    try {
      const res = await api.post('/forecast/overrides', {
        location_id: locationId, menu_item_id: chosen?.menu_item_id || null, menu_item_name: f.item,
        daypart: f.daypart || null, start_date: f.date, end_date: f.date, override_type: 'LOCAL_EVENT',
        multiplier: 1, additive_units: plates, label: 'Bulk order', notes: f.who.trim() || null,
      });
      const prep = (res.data.prep || []).find((p) => p.recalculated);
      setMsg({ ok: true, text: `Added ${plates} plates of ${f.item} on ${fmtDateLocal(f.date)}.${prep ? " Today's prep list was updated." : ''}` });
      setF(blank());
      onChanged();
    } catch (x) { setMsg({ ok: false, text: parseApiError(x, 'Could not add the bulk order') }); } finally { setBusy(false); }
  };

  return (
    <div className="fixed inset-0 z-50 flex justify-end" role="dialog" aria-modal="true" aria-label="Bulk order">
      <button type="button" aria-label="Close" className="absolute inset-0 bg-slate-900/40" onClick={onClose} tabIndex={-1} />
      <div className="relative w-full sm:w-[26rem] max-w-full bg-white h-full overflow-y-auto shadow-xl p-5 space-y-4">
        <div className="flex items-start justify-between gap-3">
          <div>
            <h2 className="text-lg font-black text-slate-900">🍱 Bulk order</h2>
            <p className="text-xs text-slate-500 mt-0.5">A party, office lunch or tour group you already know about. The plates are added on top of the forecast.</p>
          </div>
          <button ref={closeRef} type="button" onClick={onClose} aria-label="Close" className="p-1 rounded-lg hover:bg-slate-100"><X className="w-5 h-5" /></button>
        </div>
        {msg.text && <p role="status" className={`text-sm rounded-xl px-3 py-2 ${msg.ok ? 'bg-green-50 text-green-800' : 'bg-red-50 text-red-700'}`}>{msg.text}</p>}
        <form onSubmit={submit} className="space-y-3 text-sm">
          <label className="block"><span className="text-xs font-bold text-slate-500 uppercase tracking-wider">Dish</span>
            <select required className={`${input} w-full mt-1`} value={f.item} onChange={(e) => set('item', e.target.value)}>
              <option value="">Choose…</option>
              {items.map((i) => <option key={i.menu_item_name} value={i.menu_item_name}>{i.menu_item_name}</option>)}
            </select></label>
          <label className="block"><span className="text-xs font-bold text-slate-500 uppercase tracking-wider">Extra plates</span>
            <input required type="number" inputMode="numeric" min="1" max="10000" step="1" placeholder="e.g. 80"
              className={`${input} w-full mt-1 text-lg font-bold`} value={f.plates} onChange={(e) => set('plates', e.target.value)} /></label>
          <div className="flex flex-wrap gap-1.5" aria-label="Quick amounts">
            {[25, 50, 100, 200].map((n) => (
              <button key={n} type="button" onClick={() => set('plates', String(n))}
                className="px-3 min-h-[36px] rounded-full border border-slate-200 text-xs font-bold text-slate-600 hover:bg-slate-50">+{n}</button>))}
          </div>
          <div className="grid grid-cols-2 gap-2">
            <label className="block"><span className="text-xs font-bold text-slate-500">Date</span>
              <input required type="date" min={today} className={`${input} w-full mt-1`} value={f.date} onChange={(e) => set('date', e.target.value)} /></label>
            <label className="block"><span className="text-xs font-bold text-slate-500">Meal</span>
              <select className={`${input} w-full mt-1`} value={f.daypart} onChange={(e) => set('daypart', e.target.value)}>
                {DAYPARTS.map(([k, l]) => <option key={k} value={k}>{l}</option>)}
              </select></label>
          </div>
          <label className="block"><span className="text-xs font-bold text-slate-500">For whom (optional)</span>
            <input maxLength={200} placeholder="e.g. Wedding party, 80 guests" className={`${input} w-full mt-1`} value={f.who}
              onChange={(e) => set('who', e.target.value)} /></label>
          <button type="submit" disabled={busy || !f.item || !(Number(f.plates) > 0)} className={`${btn} w-full`}>
            {busy ? 'Saving…' : 'Add bulk order'}
          </button>
          <p className="text-xs text-slate-400">To remove it later, open Busy day / promo and switch it off.</p>
        </form>
      </div>
    </div>
  );
}
