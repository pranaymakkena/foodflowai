import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { api, parseApiError } from '../api/api';
import { AlertCircle, Check } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import useLocations, { LocationPicker, NoLocations } from '../hooks/useLocations';

const num = (v) => (v === null || v === undefined ? '—' : Number(Number(v).toFixed(2)));
const todayISO = () => {
  const d = new Date();
  return new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
};

// Why the chef changed the number (kept with the task, so managers can see how often the plan was overruled)
const CHANGE_REASONS = ['Bulk order', 'More guests expected', 'Fewer guests expected', 'Festival / event', 'Ingredient short', 'Other'];

function TaskCard({ task, onSave }) {
  const [actual, setActual] = useState(task.actual_prepared_qty ?? '');
  const [mode, setMode] = useState(null); // 'short' | 'excess'
  const [amount, setAmount] = useState('');
  const [editing, setEditing] = useState(false);
  const [newQty, setNewQty] = useState('');
  const [reason, setReason] = useState('');
  const [saving, setSaving] = useState(false);
  const done = task.status === 'done';

  const save = async (patch) => {
    setSaving(true);
    try { await onSave(task.id, patch); setMode(null); setAmount(''); } finally { setSaving(false); }
  };

  if (task.covered_by_carry_over) {
    return (
      <div className="rounded-2xl border border-slate-200 bg-slate-50 p-4">
        <p className="text-lg font-black text-slate-500">{task.menu_item_name}</p>
        <p className="text-sm text-slate-500">Nothing to make: forecast {Math.round(task.forecast_qty)} is covered by {num(task.carry_over_qty)} left from the last prep.</p>
        {task.carry_over_note && <p className="text-xs text-slate-400 mt-1">{task.carry_over_note}</p>}
      </div>
    );
  }
  const batched = task.batch_size > 1;
  const hasMath = task.need_qty !== null && task.need_qty !== undefined;

  return (
    <div className={`rounded-2xl border-2 p-4 ${done ? 'border-green-300 bg-green-50' : 'border-slate-200 bg-white'}`}>
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="text-lg font-black text-slate-900">{task.menu_item_name}</p>
          <p className="text-sm text-slate-500">Forecast {task.forecast_qty !== null ? Math.round(task.forecast_qty) : '—'}</p>
        </div>
        <div className="text-right">
          <p className="text-3xl font-black text-slate-900">{task.planned_qty}</p>
          <p className="text-xs text-slate-500">to prep</p>
          {!editing && (
            <button type="button" onClick={() => { setEditing(true); setNewQty(String(task.planned_qty)); setReason(task.adjust_reason || ''); }}
              className="mt-1 text-xs font-bold text-orange-600 min-h-[32px]">✏️ Change number</button>)}
        </div>
      </div>
      {task.low_confidence && (
        <p className="mt-2 text-xs font-bold text-amber-800 bg-amber-50 border border-amber-200 rounded-xl px-3 py-1.5">
          ⚠️ Low confidence: {task.data_sufficiency === 'insufficient' ? 'new dish or very little history' : 'limited history'}.
          {task.buffer_pct > 0 && ` ${Math.round(task.buffer_pct * 100)}% extra is included.`} Check the number.
        </p>)}
      {task.adjusted_from_qty !== null && task.adjusted_from_qty !== undefined && (
        <p className="mt-2 text-xs font-bold text-sky-800 bg-sky-50 border border-sky-200 rounded-xl px-3 py-1.5">
          👨‍🍳 Chef changed {num(task.adjusted_from_qty)} → {num(task.planned_qty)}{task.adjust_reason ? `: ${task.adjust_reason}` : ''}
        </p>)}
      {task.sold_out && <p className="mt-2 text-xs font-bold text-red-800 bg-red-50 border border-red-200 rounded-xl px-3 py-1.5">🚫 Sold out: every plate made was sold</p>}
      {editing && (
        <div className="mt-3 rounded-xl border border-orange-200 bg-orange-50 p-3 space-y-2">
          <label className="flex items-center gap-2 text-sm font-semibold text-slate-700">Plates to make
            <input type="number" inputMode="numeric" min="0" value={newQty} onChange={(e) => setNewQty(e.target.value)}
              className="w-24 border border-slate-300 rounded-xl px-3 py-2 text-lg font-bold text-center bg-white" autoFocus />
          </label>
          <div className="flex flex-wrap gap-1.5" role="radiogroup" aria-label="Reason">
            {CHANGE_REASONS.map((r) => (
              <button key={r} type="button" role="radio" aria-checked={reason === r} onClick={() => setReason(r)}
                className={`px-3 min-h-[36px] rounded-full text-xs font-bold border ${reason === r ? 'bg-slate-900 text-white border-slate-900' : 'bg-white border-slate-200 text-slate-600'}`}>{r}</button>))}
          </div>
          <div className="flex gap-2">
            <button type="button" disabled={saving || newQty === '' || Number(newQty) < 0}
              onClick={async () => { await save({ planned_qty: Number(newQty), adjust_reason: reason || null }); setEditing(false); }}
              className="flex-1 py-2.5 rounded-xl bg-slate-900 text-white font-bold disabled:opacity-50">Save</button>
            {task.adjusted_from_qty !== null && task.adjusted_from_qty !== undefined && (
              <button type="button" disabled={saving} onClick={async () => { await save({ planned_qty: task.adjusted_from_qty }); setEditing(false); }}
                className="px-3 rounded-xl border border-slate-300 bg-white text-sm font-bold">Back to {num(task.adjusted_from_qty)}</button>)}
            <button type="button" onClick={() => setEditing(false)} className="px-3 rounded-xl border border-slate-300 bg-white text-sm font-bold">Cancel</button>
          </div>
        </div>)}
      {hasMath && (task.carry_over_qty > 0 || batched) && (
        <p className="mt-2 text-xs text-slate-500">
          Forecast {Math.round(task.forecast_qty)}
          {task.carry_over_qty > 0 && <> − {num(task.carry_over_qty)} left from last prep = need {num(task.need_qty)}</>}
          {batched && <> → {num(task.batches)} batch{task.batches === 1 ? '' : 'es'} × {num(task.batch_size)}</>}
        </p>
      )}
      {task.carry_over_note && <p className="mt-0.5 text-xs text-sky-700">{task.carry_over_note}</p>}
      {task.top_up_qty > 0 && (
        <p className="mt-2 text-sm font-bold text-amber-800 bg-amber-50 border border-amber-200 rounded-xl px-3 py-2">
          Make {task.top_up_qty} more: today&apos;s forecast went up after this was prepped.
        </p>
      )}
      {task.prep_minutes > 0 && <p className="mt-0.5 text-xs text-slate-400">About {Math.round(task.prep_minutes)} min of prep</p>}

      <div className="mt-3 flex flex-wrap items-center gap-2">
        <label className="text-sm font-semibold text-slate-600" htmlFor={`a-${task.id}`}>Made</label>
        <input id={`a-${task.id}`} type="number" inputMode="decimal" min="0" value={actual}
          onChange={(e) => setActual(e.target.value)} placeholder={String(task.planned_qty)}
          className="w-24 border border-slate-300 rounded-xl px-3 py-3 text-lg font-bold text-center" />
        <button disabled={saving} onClick={() => save({ status: 'done', actual_prepared_qty: actual === '' ? task.planned_qty : Number(actual) })}
          className={`flex-1 min-w-[120px] flex items-center justify-center gap-2 py-3 rounded-xl font-bold text-white ${done ? 'bg-green-600' : 'bg-orange-500 hover:bg-orange-600'} disabled:opacity-50`}>
          <Check className="w-5 h-5" /> {done ? 'Done ✓ (update)' : 'Mark done'}
        </button>
      </div>

      <div className="mt-2 flex gap-2">
        <button onClick={() => setMode(mode === 'short' ? null : 'short')}
          className={`flex-1 py-2.5 rounded-xl text-sm font-bold border ${mode === 'short' ? 'bg-red-100 border-red-300 text-red-700' : 'border-slate-200 text-slate-600'}`}>
          Ran out{task.shortage_qty ? ` (${task.shortage_qty})` : ''}
        </button>
        <button onClick={() => setMode(mode === 'excess' ? null : 'excess')}
          className={`flex-1 py-2.5 rounded-xl text-sm font-bold border ${mode === 'excess' ? 'bg-amber-100 border-amber-300 text-amber-700' : 'border-slate-200 text-slate-600'}`}>
          Left over{task.excess_qty ? ` (${task.excess_qty})` : ''}
        </button>
      </div>
      {mode && (
        <div className="mt-2 flex gap-2">
          <input type="number" inputMode="decimal" min="0" value={amount} onChange={(e) => setAmount(e.target.value)}
            placeholder={mode === 'short' ? 'How many short?' : 'How many left?'} aria-label={mode === 'short' ? 'Servings short' : 'Servings left over'}
            className="flex-1 border border-slate-300 rounded-xl px-3 py-3 text-base font-semibold" />
          <button disabled={saving || amount === ''}
            onClick={() => save(mode === 'short' ? { shortage_qty: Number(amount) } : { excess_qty: Number(amount) })}
            className="px-5 rounded-xl bg-slate-900 text-white font-bold disabled:opacity-50">Save</button>
        </div>
      )}
    </div>
  );
}

export default function KitchenPrep() {
  const { user } = useAuth();
  const canPlan = ['owner', 'admin', 'manager'].includes(user?.role);
  const { locations, locationId, setLocationId, loading: locLoading } = useLocations();
  const [date, setDate] = useState(todayISO());
  const [plan, setPlan] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    if (!locationId) return;
    setError('');
    try {
      const res = await api.get(`/prep/plan?location_id=${locationId}&prep_date=${date}`);
      setPlan(res.data);
    } catch (e) {
      setError(parseApiError(e, 'Could not load the prep plan'));
    }
  }, [locationId, date]);

  useEffect(() => { load(); }, [load]);

  const generate = async () => {
    setBusy(true);
    setError('');
    try {
      await api.post('/prep/plan/generate', { location_id: locationId, prep_date: date });
      await load();
    } catch (e) {
      setError(parseApiError(e, 'Could not build the plan'));
    } finally {
      setBusy(false);
    }
  };

  const saveTask = async (id, patch) => {
    try {
      await api.patch(`/prep/tasks/${id}`, patch);
      await load();
    } catch (e) {
      setError(parseApiError(e, 'Could not save'));
    }
  };

  if (!locLoading && locations.length === 0) return <div className="max-w-3xl mx-auto py-4 px-4"><NoLocations /></div>;

  const reqs = plan?.requirements;
  const progress = plan?.progress;

  return (
    <div className="max-w-3xl mx-auto space-y-5 py-4 px-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="text-2xl font-black text-slate-900">Prep list</h1>
          <p className="text-slate-500 text-sm">What to make today, from the forecast.</p>
        </div>
        <div className="flex flex-wrap gap-2">
          <LocationPicker locations={locations} locationId={locationId} setLocationId={setLocationId} />
          <input type="date" value={date} onChange={(e) => setDate(e.target.value)} aria-label="Prep date"
            className="border border-slate-200 rounded-xl px-3 py-2 text-sm font-semibold" />
        </div>
      </div>

      {error && (
        <div className="flex items-center gap-2 p-3 bg-red-50 border border-red-200 rounded-xl text-sm text-red-700">
          <AlertCircle className="w-4 h-4 flex-shrink-0" /> {error}
        </div>
      )}

      {progress && progress.total > 0 && (
        <div className="bg-white rounded-2xl border border-slate-200 p-4">
          <div className="flex justify-between text-sm font-bold text-slate-700 mb-2">
            <span>{progress.done} of {progress.total} done</span>
            {canPlan && <button onClick={generate} disabled={busy} className="text-orange-600 hover:underline disabled:opacity-50">Rebuild from forecast</button>}
          </div>
          <div className="w-full h-3 bg-slate-100 rounded-full">
            <div className="h-3 bg-green-500 rounded-full transition-all" style={{ width: `${(progress.done / progress.total) * 100}%` }} />
          </div>
        </div>
      )}


      {plan && plan.tasks.length === 0 && (
        <div className="bg-white rounded-2xl border border-slate-200 p-8 text-center">
          <p className="font-bold text-slate-800">No prep list for this day yet</p>
          {canPlan ? (
            <>
              <p className="text-sm text-slate-500 mt-1">Build it from the demand forecast. If there's no forecast for this day, update it first.</p>
              <div className="flex flex-col sm:flex-row gap-2 justify-center mt-4">
                <button onClick={generate} disabled={busy} className="px-5 py-3 bg-orange-500 text-white font-bold rounded-xl disabled:opacity-50">
                  {busy ? 'Building…' : 'Build prep list'}
                </button>
                <Link to="/forecast" className="px-5 py-3 border border-slate-200 text-slate-700 font-semibold rounded-xl">Go to forecast</Link>
              </div>
            </>
          ) : (
            <p className="text-sm text-slate-500 mt-1">Ask your manager to build today's prep list.</p>
          )}
        </div>
      )}

      <div className="space-y-3">
        {plan?.tasks.map((t) => <TaskCard key={`${t.id}-${t.status}-${t.actual_prepared_qty}`} task={t} onSave={saveTask} />)}
      </div>

      {reqs && plan.tasks.length > 0 && (
        <div className="bg-white rounded-2xl border border-slate-200 p-5">
          <h2 className="font-black text-slate-900 mb-3">Ingredients needed</h2>
          {reqs.ingredients.length === 0 ? (
            <p className="text-sm text-slate-500">No recipes linked yet, so ingredient amounts can't be calculated. <Link to="/recipes" className="text-orange-600 font-semibold underline">Add recipes</Link></p>
          ) : (
            <table className="w-full text-sm">
              <thead><tr className="text-xs font-bold text-slate-500 uppercase tracking-wider border-b border-slate-100">
                <th className="pb-2 text-left">Ingredient</th><th className="pb-2 text-right">Need</th><th className="pb-2 text-right">On hand</th>
              </tr></thead>
              <tbody>
                {reqs.ingredients.map((r) => (
                  <tr key={r.ingredient_id} className="border-b border-slate-50">
                    <td className="py-2 font-semibold text-slate-800">{r.ingredient_name}</td>
                    <td className="py-2 text-right">{r.required_qty.toFixed(1)} {r.unit}</td>
                    <td className={`py-2 text-right font-semibold ${r.shortfall_qty > 0 ? 'text-red-600' : 'text-slate-600'}`}>
                      {r.on_hand_qty === null ? 'not counted' : `${r.on_hand_qty} ${r.unit}`}
                      {r.shortfall_qty > 0 && <span className="block text-xs">short {r.shortfall_qty.toFixed(1)}</span>}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
          {reqs.packaging_without_channel_data?.length > 0 && (
            <p className="mt-3 text-xs text-sky-700">Packaging ({reqs.packaging_without_channel_data.join(', ')}) is counted for every serving: no POS sales are tagged pickup or delivery yet.</p>
          )}
          {(reqs.items_without_recipe.length > 0 || reqs.issues.length > 0) && (
            <div className="mt-3 text-xs text-amber-700 space-y-1">
              {reqs.items_without_recipe.length > 0 && <p>No recipe for: {reqs.items_without_recipe.map((i) => i.menu_item_name).join(', ')}.</p>}
              {reqs.issues.map((m, i) => <p key={i}>{m}</p>)}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
