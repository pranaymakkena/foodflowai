import React, { useEffect, useMemo, useState } from 'react';
import { Check, Search } from 'lucide-react';
import { api, parseApiError } from '../api/api';
import { btn, btnGhost, ErrorBox, input, money } from './ui';

/**
 * "Pick your dishes" for restaurants that don't want to type a menu and recipes from scratch.
 * The server decides which starter menu exists for the organization's market (today: India).
 * Suggested prices and ingredient amounts are starting points that can be edited afterwards.
 */
export default function StarterMenuPicker({ locationId, onAdded, onClose }) {
  const [pack, setPack] = useState(null);
  const [picked, setPicked] = useState(() => new Set());
  const [query, setQuery] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  const [reload, setReload] = useState(0);
  useEffect(() => {
    if (!locationId) return;
    api.get('/starter-packs', { params: { location_id: locationId } })
      .then((r) => setPack(r.data))
      .catch((e) => setError(parseApiError(e, 'Could not load the dish list')));
  }, [locationId, reload]);

  const q = query.trim().toLowerCase();
  const categories = useMemo(() => (pack?.categories || [])
    .map((c) => ({ ...c, dishes: c.dishes.filter((d) => !q || d.name.toLowerCase().includes(q) || c.category.toLowerCase().includes(q)) }))
    .filter((c) => c.dishes.length > 0), [pack, q]);

  if (pack && !pack.available) return null;

  const toggle = (key) => setPicked((s) => { const n = new Set(s); n.has(key) ? n.delete(key) : n.add(key); return n; });
  const toggleCategory = (dishes) => setPicked((s) => {
    const n = new Set(s);
    const open = dishes.filter((d) => !d.already_added);
    const all = open.every((d) => n.has(d.key));
    open.forEach((d) => (all ? n.delete(d.key) : n.add(d.key)));
    return n;
  });

  const add = async () => {
    setBusy(true); setError('');
    try {
      const r = await api.post('/starter-packs/import', { location_id: locationId, dish_keys: [...picked] });
      setPicked(new Set());
      setReload((n) => n + 1);          // refresh so added dishes show as already on the menu
      onAdded?.(r.data);
    } catch (e) {
      setError(parseApiError(e, 'Could not add the dishes'));
    } finally { setBusy(false); }
  };

  return (
    <section className="bg-white rounded-2xl border border-slate-200 p-4 sm:p-5" aria-label="Choose dishes">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <h2 className="font-black text-slate-900 text-lg">Choose your dishes</h2>
          <p className="text-sm text-slate-500 mt-0.5">
            Tick what you serve. We add each dish with a typical recipe. Prices and amounts are suggestions: change them to match your kitchen.
          </p>
        </div>
        {onClose && <button className={btnGhost} onClick={onClose}>Close</button>}
      </div>

      <div className="relative mt-3">
        <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
        <input className={`${input} w-full pl-9`} placeholder="Search dishes, e.g. biryani, dosa" value={query}
          onChange={(e) => setQuery(e.target.value)} aria-label="Search dishes" />
      </div>
      <div className="mt-3"><ErrorBox message={error} /></div>

      {!pack && !error && <p className="text-sm text-slate-500 mt-4">Loading…</p>}
      <div className="mt-3 space-y-4">
        {categories.map((c) => {
          const open = c.dishes.filter((d) => !d.already_added);
          const allOn = open.length > 0 && open.every((d) => picked.has(d.key));
          return (
            <div key={c.category}>
              <div className="flex items-center justify-between">
                <h3 className="text-xs font-black uppercase tracking-wider text-slate-500">{c.category}</h3>
                {open.length > 0 && (
                  <button type="button" className="text-xs font-semibold text-orange-600" onClick={() => toggleCategory(c.dishes)}>
                    {allOn ? 'Clear' : 'Select all'}
                  </button>
                )}
              </div>
              <div className="mt-1.5 grid gap-1.5 sm:grid-cols-2">
                {c.dishes.map((d) => {
                  const on = picked.has(d.key);
                  return (
                    <label key={d.key}
                      className={`flex items-center gap-3 rounded-xl border px-3 py-2.5 text-sm cursor-pointer select-none ${
                        d.already_added ? 'bg-slate-50 border-slate-100 text-slate-400 cursor-default' : on ? 'border-orange-400 bg-orange-50' : 'border-slate-200 hover:border-slate-300'}`}>
                      <input type="checkbox" className="sr-only" checked={on || d.already_added} disabled={d.already_added} onChange={() => toggle(d.key)} />
                      <span aria-hidden="true" className={`w-5 h-5 rounded-md border flex items-center justify-center flex-shrink-0 ${on || d.already_added ? 'bg-orange-500 border-orange-500 text-white' : 'border-slate-300 bg-white'}`}>
                        {(on || d.already_added) && <Check className="w-3.5 h-3.5" />}
                      </span>
                      <span className="flex-1 min-w-0">
                        <span className="block font-semibold truncate">{d.name}</span>
                        <span className="block text-xs text-slate-500">{d.already_added ? 'Already on your menu' : `${money(d.suggested_price)} suggested · ${d.ingredients.length} ingredient${d.ingredients.length === 1 ? '' : 's'}`}</span>
                      </span>
                    </label>
                  );
                })}
              </div>
            </div>
          );
        })}
        {pack && categories.length === 0 && <p className="text-sm text-slate-500">No dishes match "{query}".</p>}
      </div>

      <div className="sticky bottom-0 mt-4 -mx-4 sm:-mx-5 -mb-4 sm:-mb-5 px-4 sm:px-5 py-3 bg-white border-t border-slate-100 rounded-b-2xl flex items-center justify-between gap-3">
        <span className="text-sm text-slate-600">{picked.size} selected</span>
        <button className={btn} disabled={busy || picked.size === 0} onClick={add}>
          {busy ? 'Adding…' : `Add ${picked.size || ''} dish${picked.size === 1 ? '' : 'es'}`}
        </button>
      </div>
    </section>
  );
}
