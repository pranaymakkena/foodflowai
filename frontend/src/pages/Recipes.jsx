import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { api, BASE_URL, parseApiError } from '../api/api';
import { AlertCircle, Plus, X } from 'lucide-react';
import useLocations, { LocationPicker, NoLocations } from '../hooks/useLocations';
import StarterMenuPicker from '../components/StarterMenuPicker';
import { getMarket, marketInfo, money } from '../utils/market';
import { TierBadge } from '../components/ui';

// Indian kitchens measure in grams, kilograms, millilitres and litres; US kitchens in ounces and pounds.
const unitsFor = () => (getMarket() === 'IN'
  ? ['g', 'kg', 'ml', 'l', 'each', 'tsp', 'tbsp', 'cup', 'oz', 'lb', 'fl oz', 'qt', 'gal']
  : ['oz', 'lb', 'fl oz', 'cup', 'tbsp', 'tsp', 'qt', 'gal', 'each', 'g', 'kg', 'ml', 'l']);
const inp = 'border border-slate-200 rounded-lg px-2 py-2 text-sm focus:outline-none focus:border-orange-400';
const DAY_LETTERS = ['M', 'T', 'W', 'T', 'F', 'S', 'S'];
const DAY_NAMES = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'];

// Items that substitute for each other share a group; a promo on one lowers the forecast for the others.
function GroupEditor({ item, groups, onSaved }) {
  const [value, setValue] = useState(item.substitution_group || '');
  const [state, setState] = useState('');
  const dirty = (value.trim() || null) !== (item.substitution_group || null);
  const save = async () => {
    setState('saving');
    try {
      const res = await api.put(`/menu/items/${item.id}`, { substitution_group: value.trim() });
      setValue(res.data.substitution_group || '');
      setState('saved');
      onSaved(res.data);
    } catch (e) {
      setState(parseApiError(e, 'Save failed'));
    }
  };
  const listId = `groups-${item.id}`;
  return (
    <div className="flex items-center gap-1.5">
      <label htmlFor={`grp-${item.id}`} className="text-xs font-semibold text-slate-500"
        title="Items in the same group compete for the same guests, e.g. all burgers. A promo on one lowers the forecast for the others.">
        Substitution group
      </label>
      <input id={`grp-${item.id}`} list={listId} value={value} placeholder="e.g. burgers" maxLength={60}
        onChange={(e) => { setValue(e.target.value); setState(''); }}
        onKeyDown={(e) => { if (e.key === 'Enter' && dirty) save(); }}
        className={`${inp} w-36 py-1`} />
      <datalist id={listId}>{groups.map((g) => <option key={g} value={g} />)}</datalist>
      {dirty && <button onClick={save} className="text-xs font-bold text-orange-600 hover:underline">{state === 'saving' ? '…' : 'Save'}</button>}
      {!dirty && state === 'saved' && <span className="text-xs text-green-600">Saved</span>}
      {state && !['saving', 'saved'].includes(state) && <span className="text-xs text-red-600">{state}</span>}
    </div>
  );
}

// A new dish with no sales yet borrows a similar dish's forecast (times a scale) until it has 28 days of its own sales.
function AnalogEditor({ item, options, onSaved }) {
  const [id, setId] = useState(item.analog_menu_item_id || '');
  const [scale, setScale] = useState(item.analog_item_scale_factor ?? 1);
  const [state, setState] = useState('');
  const dirty = String(id || '') !== String(item.analog_menu_item_id || '')
    || (id && Number(scale) !== Number(item.analog_item_scale_factor ?? 1));
  const save = async () => {
    setState('saving');
    try {
      const res = await api.put(`/menu/items/${item.id}`, {
        analog_menu_item_id: id ? Number(id) : null, analog_item_scale_factor: Number(scale) || 1,
      });
      setState('saved');
      onSaved(res.data);
    } catch (e) {
      setState(parseApiError(e, 'Save failed'));
    }
  };
  const byLocation = options.filter((o) => o.id !== item.id).reduce((acc, o) => {
    (acc[o.location_name] = acc[o.location_name] || []).push(o);
    return acc;
  }, {});
  return (
    <div className="flex flex-wrap items-center gap-1.5 mb-3 text-xs text-slate-500">
      <label htmlFor={`analog-${item.id}`} className="font-semibold"
        title="Until this dish has 28 days of sales, its forecast is the chosen dish's forecast times the scale. Use it for new menu items.">
        New-dish analog
      </label>
      <select id={`analog-${item.id}`} value={id} onChange={(e) => { setId(e.target.value); setState(''); }} className={`${inp} py-1 max-w-[16rem]`}>
        <option value="">None</option>
        {Object.entries(byLocation).map(([loc, list]) => (
          <optgroup key={loc} label={loc}>{list.map((o) => <option key={o.id} value={o.id}>{o.dish_name}</option>)}</optgroup>
        ))}
      </select>
      {id && (
        <label className="flex items-center gap-1">x
          <input aria-label="Analog scale" type="number" min="0.05" max="20" step="0.05" value={scale}
            onChange={(e) => { setScale(e.target.value); setState(''); }} className={`${inp} w-20 py-1`} />
        </label>
      )}
      {dirty && <button onClick={save} className="font-bold text-orange-600 hover:underline">{state === 'saving' ? '…' : 'Save'}</button>}
      {!dirty && state === 'saved' && <span className="text-green-600">Saved</span>}
      {state && !['saving', 'saved'].includes(state) && <span className="text-red-600">{state}</span>}
    </div>
  );
}

// How the kitchen makes this dish: whole batches, how long it keeps, and the labor per serving.
function BatchEditor({ item, onSaved }) {
  const initial = () => ({
    batch_size: item.batch_size ?? 1, min_batch: item.min_batch ?? 1,
    shelf_life_hours: item.shelf_life_hours ?? 24, prep_minutes_per_unit: item.prep_minutes_per_unit ?? 0,
  });
  const [f, setF] = useState(initial);
  const [state, setState] = useState('');
  const dirty = Object.entries(initial()).some(([k, v]) => Number(f[k]) !== Number(v));
  const save = async () => {
    setState('saving');
    try {
      const body = Object.fromEntries(Object.entries(f).map(([k, v]) => [k, Number(v)]));
      const res = await api.put(`/menu/items/${item.id}`, body);
      setState('saved');
      onSaved(res.data);
    } catch (e) {
      setState(parseApiError(e, 'Save failed'));
    }
  };
  const field = (k, label, title, props = {}) => (
    <label className="flex items-center gap-1" title={title}>
      <span className="font-semibold">{label}</span>
      <input type="number" value={f[k]} min="0" step="any" aria-label={`${label} for ${item.dish_name}`}
        onChange={(e) => { setF({ ...f, [k]: e.target.value }); setState(''); }} className={`${inp} w-20 py-1`} {...props} />
    </label>
  );
  return (
    <div className="flex flex-wrap items-center gap-x-4 gap-y-1.5 mb-3 text-xs text-slate-500">
      {field('batch_size', 'Servings per batch', 'How many servings one batch makes. Prep amounts are rounded up to whole batches.', { min: '0.01' })}
      {field('min_batch', 'Min batches', 'The fewest whole batches worth making when any are needed.', { min: '0.01' })}
      {field('shelf_life_hours', 'Keeps (hours)', 'Leftovers older than this are not counted as carry-over for the next prep.', { min: '1' })}
      {field('prep_minutes_per_unit', 'Prep min / serving', 'Labor minutes to make one serving. Drives the labor hours on the prep list and store page.')}
      {dirty && <button onClick={save} className="font-bold text-orange-600 hover:underline">{state === 'saving' ? '…' : 'Save'}</button>}
      {!dirty && state === 'saved' && <span className="text-green-600">Saved</span>}
      {state && !['saving', 'saved'].includes(state) && <span className="text-red-600">{state}</span>}
    </div>
  );
}

// Shrink a photo on the phone before upload: longest side 480 px, JPEG. Keeps uploads small (about 30-60 KB).
function shrinkPhoto(file) {
  return new Promise((resolve, reject) => {
    const img = new Image();
    const url = URL.createObjectURL(file);
    img.onload = () => {
      const scale = Math.min(1, 480 / Math.max(img.width, img.height));
      const c = document.createElement('canvas');
      c.width = Math.round(img.width * scale);
      c.height = Math.round(img.height * scale);
      c.getContext('2d').drawImage(img, 0, 0, c.width, c.height);
      URL.revokeObjectURL(url);
      c.toBlob((b) => (b ? resolve(b) : reject(new Error('Could not read the photo'))), 'image/jpeg', 0.8);
    };
    img.onerror = () => { URL.revokeObjectURL(url); reject(new Error('Could not read the photo')); };
    img.src = url;
  });
}

// Dish photo shown on Kitchen mode and guest QR tiles instead of the food icon.
function DishPhoto({ item, onSaved }) {
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState('');
  const pick = async (e) => {
    const file = e.target.files?.[0];
    e.target.value = '';
    if (!file) return;
    setBusy(true); setErr('');
    try {
      const blob = await shrinkPhoto(file);
      const form = new FormData();
      form.append('file', blob, 'dish.jpg');
      const r = await api.put(`/menu/items/${item.id}/photo`, form, { headers: { 'Content-Type': 'multipart/form-data' } });
      onSaved({ id: item.id, photo_url: r.data.photo_url });
    } catch (ex) { setErr(parseApiError(ex, 'Could not save the photo')); } finally { setBusy(false); }
  };
  const remove = async () => {
    setBusy(true); setErr('');
    try { await api.delete(`/menu/items/${item.id}/photo`); onSaved({ id: item.id, photo_url: null }); }
    catch (ex) { setErr(parseApiError(ex, 'Could not remove the photo')); } finally { setBusy(false); }
  };
  return (
    <div className="flex items-center gap-2">
      <label className={`relative flex items-center justify-center w-14 h-14 rounded-xl border-2 border-dashed border-slate-300 bg-slate-50 cursor-pointer overflow-hidden ${busy ? 'opacity-50' : ''}`}
        title={item.photo_url ? 'Change photo' : 'Add a photo'}>
        {item.photo_url ? <img src={`${BASE_URL}${item.photo_url}`} alt={item.dish_name} className="w-full h-full object-cover" />
          : <span className="text-xl" aria-hidden>📷</span>}
        <input type="file" accept="image/*" capture="environment" className="sr-only" onChange={pick} disabled={busy}
          aria-label={`${item.photo_url ? 'Change' : 'Add'} photo of ${item.dish_name}`} />
      </label>
      {item.photo_url && <button type="button" onClick={remove} disabled={busy} className="text-xs text-slate-400 hover:text-red-600">Remove photo</button>}
      {err && <span className="text-xs text-red-600">{err}</span>}
    </div>
  );
}

function RecipeEditor({ item, ingredients, onSaved, tier, groups, onItemSaved, analogOptions }) {
  const UNITS = unitsFor();
  const [lines, setLines] = useState(() => item.recipes.map((r) => ({
    ingredient_id: r.ingredient_id || ingredients.find((i) => i.name.toLowerCase() === r.ingredient_name.toLowerCase())?.id || '',
    quantity: r.quantity, unit: r.unit, yield_pct: r.yield_pct ?? 100, waste_allowance_pct: r.waste_allowance_pct ?? 0,
  })));
  const [saving, setSaving] = useState(false);
  const [msg, setMsg] = useState('');

  const update = (i, k, v) => setLines((ls) => ls.map((l, j) => (j === i ? { ...l, [k]: v } : l)));

  const save = async () => {
    setSaving(true);
    setMsg('');
    try {
      const payload = lines.filter((l) => l.ingredient_id && l.quantity !== '').map((l) => {
        const ing = ingredients.find((i) => i.id === Number(l.ingredient_id));
        return {
          ingredient_id: Number(l.ingredient_id), ingredient_name: ing?.name || '',
          quantity: Number(l.quantity), unit: l.unit,
          yield_pct: Number(l.yield_pct) || 100, waste_allowance_pct: Number(l.waste_allowance_pct) || 0,
        };
      });
      await api.put(`/menu/items/${item.id}/recipes`, payload);
      setMsg('Saved');
      onSaved();
    } catch (e) {
      setMsg(parseApiError(e, 'Save failed'));
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="bg-white rounded-2xl border border-slate-200 p-4">
      <div className="flex flex-wrap items-start justify-between gap-2 mb-3">
        <div className="flex items-start gap-3">
        <DishPhoto item={item} onSaved={onItemSaved} />
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <h3 className="font-black text-slate-900">{item.dish_name}</h3>
            {tier && <TierBadge tier={tier.tier} />}
            {tier?.volume_28d > 0 && <span className="text-[11px] text-slate-400">{Math.round(tier.volume_28d)} sold in 28 days</span>}
          </div>
          <p className="text-xs text-slate-500">{item.category || 'uncategorized'} · {item.selling_price == null ? 'no price' : money(item.selling_price, 2)} · per serving</p>
        </div>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <GroupEditor item={item} groups={groups} onSaved={onItemSaved} />
          {lines.length === 0 && <span className="text-xs font-bold px-2 py-0.5 rounded-full bg-amber-100 text-amber-700">No recipe</span>}
        </div>
      </div>

      <AnalogEditor item={item} options={analogOptions} onSaved={onItemSaved} />
      <BatchEditor item={item} onSaved={onItemSaved} />

      {lines.length > 0 && (
        <div className="hidden sm:grid grid-cols-12 gap-2 text-[11px] font-bold text-slate-400 uppercase tracking-wider mb-1">
          <span className="col-span-4">Ingredient</span><span className="col-span-2">Qty</span><span className="col-span-2">Unit</span>
          <span className="col-span-2" title="Usable share after trimming or cooking">Yield %</span><span className="col-span-1" title="Extra prep loss">Loss %</span>
        </div>
      )}
      <div className="space-y-2">
        {lines.map((l, i) => (
          <div key={i} className="grid grid-cols-12 gap-2 items-center">
            <select aria-label="Ingredient" value={l.ingredient_id} onChange={(e) => update(i, 'ingredient_id', e.target.value)} className={`${inp} col-span-12 sm:col-span-4`}>
              <option value="">Choose…</option>
              {ingredients.map((g) => <option key={g.id} value={g.id}>{g.name} ({g.unit})</option>)}
            </select>
            <input aria-label="Quantity per serving" type="number" min="0" step="any" value={l.quantity} onChange={(e) => update(i, 'quantity', e.target.value)} className={`${inp} col-span-3 sm:col-span-2`} />
            <select aria-label="Unit" value={l.unit} onChange={(e) => update(i, 'unit', e.target.value)} className={`${inp} col-span-3 sm:col-span-2`}>
              {UNITS.map((u) => <option key={u} value={u}>{u}</option>)}
            </select>
            <input aria-label="Yield percent" type="number" min="1" max="100" value={l.yield_pct} onChange={(e) => update(i, 'yield_pct', e.target.value)} className={`${inp} col-span-2 sm:col-span-2`} />
            <input aria-label="Prep loss percent" type="number" min="0" max="100" value={l.waste_allowance_pct} onChange={(e) => update(i, 'waste_allowance_pct', e.target.value)} className={`${inp} col-span-2 sm:col-span-1`} />
            <button aria-label="Remove line" onClick={() => setLines((ls) => ls.filter((_, j) => j !== i))} className="col-span-2 sm:col-span-1 text-slate-400 hover:text-red-600 flex justify-center">
              <X className="w-4 h-4" />
            </button>
          </div>
        ))}
      </div>

      <div className="mt-3 flex items-center gap-3">
        <button onClick={() => setLines((ls) => [...ls, { ingredient_id: '', quantity: '', unit: UNITS[0], yield_pct: 100, waste_allowance_pct: 0 }])}
          className="flex items-center gap-1 text-sm font-semibold text-orange-600 hover:text-orange-700">
          <Plus className="w-4 h-4" /> Add ingredient
        </button>
        <button onClick={save} disabled={saving} className="ml-auto bg-orange-500 hover:bg-orange-600 disabled:opacity-50 text-white font-bold px-4 py-2 rounded-xl text-sm">
          {saving ? 'Saving…' : 'Save recipe'}
        </button>
        {msg && <span className={`text-sm ${msg === 'Saved' ? 'text-green-600' : 'text-red-600'}`}>{msg}</span>}
      </div>
    </div>
  );
}

function IngredientRow({ ing, onSaved }) {
  const [f, setF] = useState({
    pack_size: ing.pack_size ?? '', min_order_qty: ing.min_order_qty ?? '', lead_time_days: ing.lead_time_days ?? '',
    shelf_life_days: ing.shelf_life_days ?? '',
    unit_cost: ing.unit_cost ?? '', supplier: ing.supplier ?? '', order_cutoff_hours: ing.order_cutoff_hours ?? 24,
  });
  const [days, setDays] = useState(ing.delivery_days || []);
  const [packaging, setPackaging] = useState(!!ing.is_packaging);
  const [deliveryHour, setDeliveryHour] = useState(ing.delivery_hour ?? 8);
  const toggleDay = (d) => setDays((xs) => (xs.includes(d) ? xs.filter((x) => x !== d) : [...xs, d].sort()));
  const [state, setState] = useState('');
  const save = async () => {
    setState('saving');
    const n = (v) => (v === '' || v === null ? null : Number(v));
    try {
      await api.put(`/menu/ingredients/${ing.id}`, {
        name: ing.name, unit: ing.unit, sku: ing.sku, shelf_life_days: n(f.shelf_life_days), storage: ing.storage,
        unit_cost: Number(f.unit_cost) || 0, supplier: f.supplier || null,
        pack_size: n(f.pack_size), min_order_qty: n(f.min_order_qty), lead_time_days: n(f.lead_time_days),
        order_cutoff_hours: n(f.order_cutoff_hours) ?? 24, delivery_days: days, is_packaging: packaging,
        delivery_hour: Number(deliveryHour),
      });
      setState('saved');
      onSaved();
    } catch (e) {
      setState(parseApiError(e, 'Save failed'));
    }
  };
  const field = (k, label, w = 'w-20') => (
    <input aria-label={`${label} for ${ing.name}`} value={f[k]} onChange={(e) => setF((p) => ({ ...p, [k]: e.target.value }))}
      className={`${inp} ${w}`} type={k === 'supplier' ? 'text' : 'number'} min="0" step="any" />
  );
  return (
    <tr className="border-b border-slate-50">
      <td className="py-2 pr-2 font-semibold text-slate-800">{ing.name}<span className="text-xs text-slate-400 ml-1">({ing.unit})</span></td>
      <td className="py-2 pr-2">{field('unit_cost', 'Cost per unit')}</td>
      <td className="py-2 pr-2">{field('pack_size', 'Pack size')}</td>
      <td className="py-2 pr-2">{field('min_order_qty', 'Minimum order')}</td>
      <td className="py-2 pr-2">{field('lead_time_days', 'Lead time days', 'w-16')}</td>
      <td className="py-2 pr-2">{field('shelf_life_days', 'Shelf life days', 'w-16')}</td>
      <td className="py-2 pr-2">{field('supplier', 'Supplier', 'w-32')}</td>
      <td className="py-2 pr-2">
        <div className="flex gap-0.5" role="group" aria-label={`Delivery days for ${ing.name}`}>
          {DAY_LETTERS.map((l, d) => (
            <button key={d} type="button" aria-pressed={days.includes(d)} aria-label={DAY_NAMES[d]} title={DAY_NAMES[d]}
              onClick={() => { toggleDay(d); setState(''); }}
              className={`w-7 h-7 rounded-md text-xs font-bold border ${days.includes(d) ? 'bg-orange-500 border-orange-500 text-white' : 'border-slate-200 text-slate-500'}`}>{l}</button>
          ))}
        </div>
      </td>
      <td className="py-2 pr-2">
        <select aria-label={`Delivery time for ${ing.name}`} value={deliveryHour} disabled={days.length === 0}
          onChange={(e) => { setDeliveryHour(e.target.value); setState(''); }} className={`${inp} w-24`}>
          {Array.from({ length: 24 }, (_, h) => (
            <option key={h} value={h}>{`${h % 12 === 0 ? 12 : h % 12} ${h < 12 ? 'AM' : 'PM'}`}</option>
          ))}
        </select>
      </td>
      <td className="py-2 pr-2">{field('order_cutoff_hours', 'Order cutoff hours', 'w-16')}</td>
      <td className="py-2 pr-2 text-center">
        <input type="checkbox" checked={packaging} aria-label={`${ing.name} is packaging`}
          onChange={(e) => { setPackaging(e.target.checked); setState(''); }} />
      </td>
      <td className="py-2">
        <button onClick={save} className="text-sm font-bold text-orange-600 hover:underline">{state === 'saving' ? '…' : state === 'saved' ? 'Saved' : 'Save'}</button>
        {state && !['saving', 'saved'].includes(state) && <p className="text-xs text-red-600">{state}</p>}
      </td>
    </tr>
  );
}

// Add one dish or one ingredient by hand (this used to live on the old dashboard).
const DISH_CATEGORIES = ['main', 'side', 'starter', 'bread', 'rice', 'dessert', 'drink'];

function AddDish({ locationId, onAdded }) {
  const india = getMarket() === 'IN';
  const blank = { dish_name: '', category: 'main', selling_price: '', cost_per_serving: '', serving_size: '' };
  const [f, setF] = useState(blank);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState('');
  const save = async (e) => {
    e.preventDefault(); setErr('');
    const name = f.dish_name.trim();
    if (!name) return setErr('Enter the dish name.');
    // Serving size: grams in India, ounces in the US (the app reads values above 30 as grams)
    const item = {
      dish_name: name, category: f.category, selling_price: Number(f.selling_price) || 0,
      cost_per_serving: Number(f.cost_per_serving) || 0, serving_size: Number(f.serving_size) || (india ? 250 : 8), recipes: [],
    };
    setBusy(true);
    try {
      const menus = (await api.get(`/menu/${locationId}`)).data || [];
      if (menus.length) await api.post(`/menu/items/${menus[0].id}`, item);
      else await api.post('/menu/', { name: 'Main menu', location_id: locationId, items: [item] });
      setF(blank);
      onAdded(`${name} added.`);
    } catch (e2) { setErr(parseApiError(e2, 'Could not add the dish')); } finally { setBusy(false); }
  };
  const cur = marketInfo().symbol;
  return (
    <form onSubmit={save} className="grid gap-2 sm:grid-cols-6 items-end text-sm">
      <label className="sm:col-span-2 flex flex-col gap-1 font-semibold text-slate-600">Dish name
        <input className={`${inp} min-h-[44px]`} value={f.dish_name} onChange={(e) => setF({ ...f, dish_name: e.target.value })} placeholder={india ? 'e.g. Veg Biryani' : 'e.g. Chicken Wrap'} /></label>
      <label className="flex flex-col gap-1 font-semibold text-slate-600">Type
        <select className={`${inp} min-h-[44px]`} value={f.category} onChange={(e) => setF({ ...f, category: e.target.value })}>
          {DISH_CATEGORIES.map((c) => <option key={c} value={c}>{c[0].toUpperCase() + c.slice(1)}</option>)}</select></label>
      <label className="flex flex-col gap-1 font-semibold text-slate-600">Price ({cur})
        <input type="number" min="0" step="any" className={`${inp} min-h-[44px]`} value={f.selling_price} onChange={(e) => setF({ ...f, selling_price: e.target.value })} /></label>
      <label className="flex flex-col gap-1 font-semibold text-slate-600">Food cost ({cur})
        <input type="number" min="0" step="any" className={`${inp} min-h-[44px]`} value={f.cost_per_serving} onChange={(e) => setF({ ...f, cost_per_serving: e.target.value })} /></label>
      <label className="flex flex-col gap-1 font-semibold text-slate-600">Portion ({india ? 'g' : 'oz'})
        <input type="number" min="0" step="any" className={`${inp} min-h-[44px]`} value={f.serving_size} onChange={(e) => setF({ ...f, serving_size: e.target.value })} placeholder={india ? '250' : '8'} /></label>
      <button disabled={busy} className="sm:col-span-6 sm:justify-self-start flex items-center gap-1 bg-orange-500 hover:bg-orange-600 disabled:opacity-50 text-white font-bold px-4 min-h-[44px] rounded-xl">
        <Plus className="w-4 h-4" /> {busy ? 'Adding…' : 'Add dish'}</button>
      {err && <p className="sm:col-span-6 text-red-600">{err}</p>}
    </form>
  );
}

function AddIngredient({ onAdded }) {
  const UNITS = unitsFor();
  const blank = { name: '', unit: UNITS[0] === 'g' ? 'kg' : 'lb', unit_cost: '', storage: 'dry', shelf_life_days: '' };
  const [f, setF] = useState(blank);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState('');
  const save = async (e) => {
    e.preventDefault(); setErr('');
    const name = f.name.trim();
    if (!name) return setErr('Enter the ingredient name.');
    setBusy(true);
    try {
      await api.post('/menu/ingredients', { name, unit: f.unit, unit_cost: Number(f.unit_cost) || 0, storage: f.storage,
        shelf_life_days: f.shelf_life_days === '' ? null : Number(f.shelf_life_days) });
      setF(blank);
      onAdded(`${name} added.`);
    } catch (e2) { setErr(parseApiError(e2, 'Could not add the ingredient')); } finally { setBusy(false); }
  };
  return (
    <form onSubmit={save} className="grid gap-2 sm:grid-cols-6 items-end text-sm">
      <label className="sm:col-span-2 flex flex-col gap-1 font-semibold text-slate-600">Ingredient name
        <input className={`${inp} min-h-[44px]`} value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} placeholder="e.g. Onion" /></label>
      <label className="flex flex-col gap-1 font-semibold text-slate-600">Unit
        <select className={`${inp} min-h-[44px]`} value={f.unit} onChange={(e) => setF({ ...f, unit: e.target.value })}>
          {UNITS.map((u) => <option key={u} value={u}>{u}</option>)}</select></label>
      <label className="flex flex-col gap-1 font-semibold text-slate-600">{marketInfo().symbol} per unit
        <input type="number" min="0" step="any" className={`${inp} min-h-[44px]`} value={f.unit_cost} onChange={(e) => setF({ ...f, unit_cost: e.target.value })} /></label>
      <label className="flex flex-col gap-1 font-semibold text-slate-600">Stored
        <select className={`${inp} min-h-[44px]`} value={f.storage} onChange={(e) => setF({ ...f, storage: e.target.value })}>
          <option value="dry">Dry shelf</option><option value="refrigerated">Fridge</option><option value="frozen">Freezer</option></select></label>
      <label className="flex flex-col gap-1 font-semibold text-slate-600">Keeps (days)
        <input type="number" min="0" step="1" className={`${inp} min-h-[44px]`} value={f.shelf_life_days} onChange={(e) => setF({ ...f, shelf_life_days: e.target.value })} placeholder="optional" /></label>
      <button disabled={busy} className="sm:col-span-6 sm:justify-self-start flex items-center gap-1 bg-orange-500 hover:bg-orange-600 disabled:opacity-50 text-white font-bold px-4 min-h-[44px] rounded-xl">
        <Plus className="w-4 h-4" /> {busy ? 'Adding…' : 'Add ingredient'}</button>
      {err && <p className="sm:col-span-6 text-red-600">{err}</p>}
    </form>
  );
}

export default function Recipes() {
  const { locations, locationId, setLocationId, loading: locLoading } = useLocations();
  const [tab, setTab] = useState('recipes');
  const [items, setItems] = useState([]);
  const [ingredients, setIngredients] = useState([]);
  const [error, setError] = useState('');
  const [version, setVersion] = useState(0);
  const [pickerOpen, setPickerOpen] = useState(false);
  const [adding, setAdding] = useState(false);
  const [notice, setNotice] = useState('');
  const [tiers, setTiers] = useState({});
  const [analogOptions, setAnalogOptions] = useState([]);
  const hasStarterMenu = getMarket() === 'IN';

  const load = useCallback(async () => {
    if (!locationId) return;
    try {
      const [m, i] = await Promise.all([api.get(`/menu/location/${locationId}/items`), api.get('/menu/ingredients')]);
      setItems(m.data);
      setIngredients(i.data);
    } catch (e) {
      setError(parseApiError(e, 'Could not load menu'));
    }
    api.get('/menu/analog-options').then((r) => setAnalogOptions(r.data)).catch(() => setAnalogOptions([]));
    // Tiers are a nice-to-have here; the recipe editor works without them
    api.get(`/forecast/velocity-tiers?location_id=${locationId}`)
      .then((r) => setTiers(Object.fromEntries(r.data.items.map((t) => [t.menu_item_name.trim().toLowerCase(), t]))))
      .catch(() => setTiers({}));
  }, [locationId]);

  // Group edits update the item in place so recipe edits in progress are kept
  const onItemSaved = (updated) => setItems((xs) => xs.map((x) => (x.id === updated.id ? { ...x, ...updated, recipes: x.recipes } : x)));
  const groups = [...new Set(items.map((i) => i.substitution_group).filter(Boolean))].sort();

  useEffect(() => { load(); }, [load, version]);

  if (!locLoading && locations.length === 0) return <div className="max-w-4xl mx-auto py-4 px-4"><NoLocations /></div>;

  const missing = items.filter((i) => !i.recipes?.length).length;

  return (
    <div className="max-w-4xl mx-auto space-y-5 py-4 px-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="text-2xl font-black text-slate-900">Recipes & ingredients</h1>
          <p className="text-slate-500 text-sm">Recipes turn forecast servings into ingredient amounts for prep and purchasing.</p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <button onClick={() => setAdding((o) => !o)} aria-expanded={adding}
            className="flex items-center gap-1 bg-orange-500 hover:bg-orange-600 text-white font-bold px-4 min-h-[44px] rounded-xl text-sm">
            {adding ? <X className="w-4 h-4" /> : <Plus className="w-4 h-4" />} {adding ? 'Close' : 'Add dish or ingredient'}
          </button>
          {hasStarterMenu && (
            <button onClick={() => setPickerOpen((o) => !o)}
              className="border border-orange-300 text-orange-700 hover:bg-orange-50 font-bold px-4 py-2 rounded-xl text-sm">
              {pickerOpen ? 'Hide dish list' : 'Add Indian dishes'}
            </button>
          )}
          <LocationPicker locations={locations} locationId={locationId} setLocationId={setLocationId} />
        </div>
      </div>

      {notice && <div role="status" className="p-3 bg-green-50 border border-green-200 rounded-xl text-sm text-green-800">{notice}</div>}
      {hasStarterMenu && (pickerOpen || (items.length === 0 && !error)) && (
        <StarterMenuPicker locationId={locationId} onClose={pickerOpen ? () => setPickerOpen(false) : undefined}
          onAdded={(r) => { setNotice(r.message); setPickerOpen(false); setVersion((v) => v + 1); }} />
      )}

      {(adding || items.length === 0 || ingredients.length === 0) && locationId && (
        <div className="bg-white rounded-2xl border border-orange-200 p-4 space-y-4">
          <div>
            <h2 className="font-black text-slate-900 mb-2">🍽️ Add a dish</h2>
            <AddDish locationId={locationId} onAdded={(m) => { setNotice(m); setVersion((v) => v + 1); }} />
          </div>
          <div className="border-t border-slate-100 pt-4">
            <h2 className="font-black text-slate-900 mb-2">🥕 Add an ingredient</h2>
            <AddIngredient onAdded={(m) => { setNotice(m); setVersion((v) => v + 1); }} />
          </div>
          <p className="text-xs text-slate-500">Have a long list? <Link to="/import" className="text-orange-600 font-semibold underline">Import a menu or ingredient file</Link>.</p>
        </div>
      )}

      <div className="flex gap-2" role="tablist">
        {[['recipes', `Recipes${missing ? ` (${missing} missing)` : ''}`], ['ingredients', 'Ingredient purchasing']].map(([k, label]) => (
          <button key={k} role="tab" aria-selected={tab === k} onClick={() => setTab(k)}
            className={`px-4 py-2 rounded-xl text-sm font-bold border ${tab === k ? 'bg-slate-900 text-white border-slate-900' : 'border-slate-200 text-slate-600'}`}>
            {label}
          </button>
        ))}
      </div>

      {error && <div className="flex items-center gap-2 p-3 bg-red-50 border border-red-200 rounded-xl text-sm text-red-700"><AlertCircle className="w-4 h-4" /> {error}</div>}

      {tab === 'recipes' && (
        items.length === 0 ? (
          <div className="bg-white rounded-2xl border border-slate-200 p-8 text-center text-sm text-slate-600">
            No dishes for this location yet. Add one above or <Link to="/import" className="text-orange-600 font-semibold underline">import your menu</Link>.
          </div>
        ) : ingredients.length === 0 ? (
          <div className="bg-white rounded-2xl border border-slate-200 p-8 text-center text-sm text-slate-600">
            Add ingredients above (or <Link to="/import" className="text-orange-600 font-semibold underline">import them</Link>), then link them to dishes here.
          </div>
        ) : (
          <div className="space-y-3">
            <p className="text-xs text-slate-500">
              Badges show each item's sales tier over the last 28 days: <strong>Top 20% Hero</strong> items are forecast at the 75th percentile so they run out less often.
              Put items that compete for the same guests (all burgers, all biryanis) in one substitution group so a promo on one lowers the forecast for the others.
            </p>
            {items.map((it) => (
              <RecipeEditor key={`${it.id}-${version}`} item={it} ingredients={ingredients} onSaved={() => setVersion((v) => v + 1)}
                tier={tiers[it.dish_name.trim().toLowerCase()]} groups={groups} onItemSaved={onItemSaved} analogOptions={analogOptions} />
            ))}
          </div>
        )
      )}

      {tab === 'ingredients' && (
        <div className="bg-white rounded-2xl border border-slate-200 p-4 overflow-x-auto">
          <p className="text-xs text-slate-500 mb-3">
            Case pack and minimum order are in each ingredient's own unit; purchasing rounds orders up to whole cases.
            Pick the weekdays a supplier delivers and how many hours before delivery the order must be placed: purchasing then
            orders enough to last until the delivery after the next one. With no days picked, lead days is used instead.
            Tick Packaging for boxes, bags and cups: only the pickup and delivery-app share of each dish's servings needs them.
          </p>
          <table className="w-full text-sm">
            <thead><tr className="text-xs font-bold text-slate-500 uppercase tracking-wider border-b border-slate-100 text-left">
              <th className="pb-2">Ingredient</th><th className="pb-2">{marketInfo().symbol} / unit</th><th className="pb-2">Case pack</th>
              <th className="pb-2">Min order</th><th className="pb-2">Lead days</th>
              <th className="pb-2" title="Days a delivery keeps; used for the Stock page shelf-life colours">Shelf life (days)</th><th className="pb-2">Supplier</th>
              <th className="pb-2">Delivers</th><th className="pb-2" title="When the delivery usually arrives">Arrives</th>
              <th className="pb-2" title="Hours before delivery the order must be placed">Cutoff (h)</th>
              <th className="pb-2" title="Boxes, bags, cups: only pickup and delivery-app orders use them">Packaging</th><th />
            </tr></thead>
            <tbody>{ingredients.map((g) => <IngredientRow key={g.id} ing={g} onSaved={load} />)}</tbody>
          </table>
        </div>
      )}
    </div>
  );
}
