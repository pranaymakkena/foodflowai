import React, { useCallback, useEffect, useState } from 'react';
import { api, parseApiError } from '../api/api';
import { useAuth } from '../context/AuthContext';
import useLocations, { LocationPicker, NoLocations } from '../hooks/useLocations';
import { Card, Empty, ErrorBox, PageHeader, Spinner, btn, btnGhost, fmtDate, input } from '../components/ui';

const CATEGORIES = [['concert', '🎤', 'Concert'], ['sports', '🏟️', 'Sports'], ['festival', '🎉', 'Festival / fair'],
  ['conference', '🎪', 'Conference / expo'], ['community', '🏘️', 'Community'], ['other', '📌', 'Other']];
const CAT = Object.fromEntries(CATEGORIES.map(([k, i, l]) => [k, { icon: i, label: l }]));
const SIZES = [['', 'Not sure'], ['500', 'Small (under 1,000)'], ['3000', 'Medium (1,000–5,000)'],
  ['10000', 'Large (5,000–20,000)'], ['30000', 'Huge (20,000+)']];
const DISTANCES = [['0.5', 'Next door (under 1 km)'], ['2', 'Nearby (1–3 km)'], ['4', 'In the area (3–5 km)'], ['8', 'Far (over 5 km)']];
const DAYPARTS = [['all_day', 'All day'], ['breakfast', 'Breakfast'], ['lunch', 'Lunch'], ['dinner', 'Dinner'], ['late_night', 'Late night']];
const DP = Object.fromEntries(DAYPARTS);
const BLANK = { name: '', category: 'concert', start_date: '', end_date: '', daypart: 'all_day', expected_attendance: '',
  distance_km: '0.5', impact_pct: '', venue: '', is_active: true };

const pct = (v) => (v == null ? '—' : `${v > 0 ? '+' : ''}${v}%`);
const days = (e) => (e.start_date === e.end_date ? fmtDate(e.start_date) : `${fmtDate(e.start_date)} – ${fmtDate(e.end_date)}`);

function EventForm({ locationId, initial, onSaved, onCancel }) {
  const [f, setF] = useState(initial ? {
    ...BLANK, ...initial, expected_attendance: initial.expected_attendance ?? '', distance_km: initial.distance_km ?? '',
    impact_pct: initial.impact_pct ?? '', venue: initial.venue || '', end_date: initial.end_date || '',
  } : BLANK);
  const [err, setErr] = useState('');
  const set = (k, v) => setF((p) => ({ ...p, [k]: v }));
  const save = async () => {
    if (!f.name.trim() || !f.start_date) { setErr('Enter a name and a date.'); return; }
    const num = (v) => (v === '' || v == null ? null : Number(v));
    const body = { location_id: locationId, name: f.name, category: f.category, start_date: f.start_date,
      end_date: f.end_date || null, daypart: f.daypart, expected_attendance: num(f.expected_attendance),
      distance_km: num(f.distance_km), impact_pct: num(f.impact_pct), venue: f.venue || null, is_active: f.is_active };
    try {
      if (f.id) await api.put(`/events/${f.id}`, body); else await api.post('/events', body);
      onSaved();
    } catch (e) { setErr(parseApiError(e, 'Could not save the event')); }
  };
  const sizeKnown = SIZES.some(([v]) => v === String(f.expected_attendance ?? ''));
  return (
    <Card title={f.id ? `Edit ${f.name}` : 'Add a local event'}>
      <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-3">
        <label className="text-sm font-semibold sm:col-span-2">What is it?
          <input className={`${input} w-full mt-1`} value={f.name} placeholder="e.g. Cricket match at the stadium" onChange={(e) => set('name', e.target.value)} /></label>
        <label className="text-sm font-semibold">Day it starts
          <input type="date" className={`${input} w-full mt-1`} value={f.start_date} onChange={(e) => set('start_date', e.target.value)} /></label>
        <label className="text-sm font-semibold">Last day (if more than one)
          <input type="date" className={`${input} w-full mt-1`} value={f.end_date} min={f.start_date} onChange={(e) => set('end_date', e.target.value)} /></label>
      </div>
      <p className="text-sm font-semibold mt-4">Type</p>
      <div className="flex flex-wrap gap-2 mt-1">
        {CATEGORIES.map(([k, i, l]) => (
          <button key={k} type="button" aria-pressed={f.category === k} onClick={() => set('category', k)}
            className={`px-3 min-h-[44px] rounded-xl text-sm font-semibold border ${f.category === k ? 'bg-slate-900 text-white border-slate-900' : 'bg-white border-slate-200'}`}>{i} {l}</button>))}
      </div>
      <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-3 mt-4">
        <label className="text-sm font-semibold">How many people?
          <select className={`${input} w-full mt-1`} value={sizeKnown ? String(f.expected_attendance ?? '') : 'own'}
            onChange={(e) => set('expected_attendance', e.target.value === 'own' ? f.expected_attendance : e.target.value)}>
            {SIZES.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
            {!sizeKnown && <option value="own">{Number(f.expected_attendance).toLocaleString()} expected</option>}
          </select></label>
        <label className="text-sm font-semibold">How far from the store?
          <select className={`${input} w-full mt-1`} value={DISTANCES.some(([v]) => v === String(f.distance_km)) ? String(f.distance_km) : ''}
            onChange={(e) => set('distance_km', e.target.value)}>
            {!DISTANCES.some(([v]) => v === String(f.distance_km)) && <option value="">{f.distance_km === '' ? 'Not sure' : `${f.distance_km} km`}</option>}
            {DISTANCES.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
          </select></label>
        <label className="text-sm font-semibold">Busy at
          <select className={`${input} w-full mt-1`} value={f.daypart} onChange={(e) => set('daypart', e.target.value)}>
            {DAYPARTS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
          </select></label>
        <label className="text-sm font-semibold">Your own guess, % (optional)
          <input type="number" min="-90" max="300" step="1" className={`${input} w-full mt-1`} placeholder="e.g. 25 or -20"
            value={f.impact_pct} onChange={(e) => set('impact_pct', e.target.value)} /></label>
      </div>
      <p className="text-xs text-slate-500 mt-2">Leave your own guess empty and FoodFlow AI estimates it from the size and distance, then learns from how past events went at this store. Use a minus number for events that keep guests away (road closures, a big match on TV).</p>
      {f.id && (
        <label className="flex items-center gap-2 text-sm mt-3 min-h-[44px]">
          <input type="checkbox" className="w-5 h-5" checked={!f.is_active} onChange={(e) => set('is_active', !e.target.checked)} /> Doesn't affect us (ignore it)</label>)}
      <div className="mt-4 flex flex-wrap items-center gap-3">
        <button className={btn} onClick={save}>Save</button>
        {onCancel && <button className={btnGhost} onClick={onCancel}>Cancel</button>}
        <ErrorBox message={err} />
      </div>
    </Card>
  );
}

function EventRow({ e, canEdit, onEdit, onDelete, past }) {
  const c = CAT[e.category] || CAT.other;
  return (
    <li className={`py-3 flex flex-wrap items-center justify-between gap-3 ${e.is_active ? '' : 'opacity-60'}`}>
      <div className="min-w-0">
        <p className="font-semibold text-slate-900"><span aria-hidden>{c.icon}</span> {e.name}
          {e.source !== 'manual' && <span className="ml-2 text-xs font-normal text-slate-400">from {e.source === 'ticketmaster' ? 'Ticketmaster' : 'PredictHQ'}</span>}</p>
        <p className="text-xs text-slate-500">{days(e)} · {DP[e.daypart] || 'All day'}
          {e.expected_attendance ? ` · ${e.expected_attendance.toLocaleString()} people` : ''}
          {e.distance_km != null ? ` · ${e.distance_km} km away` : ''}{e.venue ? ` · ${e.venue}` : ''}</p>
      </div>
      <div className="flex flex-wrap items-center gap-2">
        {!e.is_active ? <span className="px-2 py-0.5 rounded-full text-xs font-semibold bg-slate-100 text-slate-600">⏸ Ignored</span>
          : e.too_far ? <span className="px-2 py-0.5 rounded-full text-xs font-semibold bg-slate-100 text-slate-600">📍 Too far to matter</span>
            : <span className={`px-2 py-0.5 rounded-full text-sm font-bold ${e.effect_pct >= 0 ? 'bg-blue-100 text-blue-800' : 'bg-amber-100 text-amber-800'}`}>
              {e.effect_pct >= 0 ? '📈' : '📉'} {pct(e.effect_pct)} {e.effect_source === 'manager' ? '(your guess)' : '(estimate)'}</span>}
        {past && <span className="text-xs text-slate-500">{e.measured_lift_pct == null ? 'no sales to compare' : `actual: ${pct(e.measured_lift_pct)}`}</span>}
        {canEdit && !past && <button className={btnGhost} onClick={() => onEdit(e)}>✏️ Edit</button>}
        {canEdit && <button className={btnGhost} onClick={() => onDelete(e)}>🗑️ Delete</button>}
      </div>
    </li>
  );
}

export default function LocalEvents() {
  const { user } = useAuth();
  const { locations, locationId, setLocationId, loading } = useLocations();
  const [data, setData] = useState(null);
  const [sources, setSources] = useState([]);
  const [editing, setEditing] = useState(null);
  const [err, setErr] = useState('');
  const [msg, setMsg] = useState('');
  const canEdit = ['owner', 'admin', 'manager'].includes(user?.role);

  const load = useCallback(() => {
    if (!locationId) return;
    api.get(`/events?location_id=${locationId}`).then((r) => setData(r.data)).catch((e) => setErr(parseApiError(e, 'Could not load events')));
  }, [locationId]);
  useEffect(() => { setData(null); setEditing(null); load(); }, [load]);
  useEffect(() => { api.get('/events/sources').then((r) => setSources(r.data)).catch(() => {}); }, []);

  const remove = async (e) => {
    if (!window.confirm(`Delete "${e.name}"?`)) return;
    try { await api.delete(`/events/${e.id}`); load(); } catch (ex) { setErr(parseApiError(ex, 'Could not delete')); }
  };
  const importFrom = async (s) => {
    setErr(''); setMsg('');
    try {
      const r = await api.post(`/events/import?location_id=${locationId}&provider=${s.provider}`);
      setMsg(`${s.name}: ${r.data.found} found, ${r.data.added} new, ${r.data.updated} updated.`);
      load();
    } catch (ex) { setErr(parseApiError(ex, 'Could not import')); }
  };

  if (!loading && locations.length === 0) return <div className="max-w-5xl mx-auto py-4 px-4"><NoLocations /></div>;
  const configured = sources.filter((s) => s.configured);
  const cal = data?.calibration;
  return (
    <div className="max-w-5xl mx-auto space-y-5 py-4 px-4">
      <PageHeader title="Local events" subtitle="Concerts, matches, festivals and fairs near the store. The forecast, prep list, buying and staffing go up or down with them.">
        <LocationPicker locations={locations} locationId={locationId} setLocationId={setLocationId} />
      </PageHeader>
      <ErrorBox message={err} />
      {msg && <p className="text-sm text-green-700 font-semibold">✔ {msg}</p>}
      {canEdit && (editing
        ? <EventForm key={editing.id || 'new'} locationId={locationId} initial={editing.id ? editing : null}
          onSaved={() => { setEditing(null); load(); }} onCancel={() => setEditing(null)} />
        : <div className="flex flex-wrap gap-2">
          <button className={btn} onClick={() => setEditing({})}>➕ Add an event</button>
          {configured.map((s) => <button key={s.provider} className={btnGhost} onClick={() => importFrom(s)}
            disabled={!cal?.has_location} title={cal?.has_location ? '' : 'Add the store position in Settings first'}>⬇️ Find events ({s.name})</button>)}
        </div>)}
      {canEdit && configured.length === 0 && (
        <p className="text-xs text-slate-500">Automatic event finding is off on this server. FoodFlow AI can look up events within 5 km with a Ticketmaster or PredictHQ key; until then, add events by hand.</p>)}
      {!data ? <Spinner /> : (<>
        <Card title="Coming up">
          {data.upcoming.length === 0 ? <Empty title="No events coming up">Add any concert, match, festival or fair near the store.</Empty> : (
            <ul className="divide-y divide-slate-100">{data.upcoming.map((e) => (
              <EventRow key={e.id} e={e} canEdit={canEdit} onEdit={setEditing} onDelete={remove} />))}</ul>)}
        </Card>
        {data.past.length > 0 && (
          <Card title="Past events: what really happened">
            <ul className="divide-y divide-slate-100">{data.past.map((e) => (
              <EventRow key={e.id} e={e} canEdit={canEdit} onDelete={remove} past />))}</ul>
          </Card>)}
        <p className="text-xs text-slate-500">
          {cal.events_used >= cal.needed
            ? `Learned from ${cal.events_used} past events here: estimates are multiplied by ${cal.factor}.`
            : `After ${cal.needed} past events with sales recorded (${cal.events_used} so far), FoodFlow AI adjusts its estimates to how this store really reacts.`}
          {' '}Estimate = size (3% small, 6% medium, 10% large, 15% huge, 5% not sure) × distance (full next door, 60% nearby, 30% in the area, none further), at most 50%.
        </p>
      </>)}
    </div>
  );
}
