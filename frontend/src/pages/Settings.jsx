import React, { useCallback, useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { api, parseApiError } from '../api/api';
import { useAuth } from '../context/AuthContext';
import { Card, ErrorBox, PageHeader, btn, btnGhost, input } from '../components/ui';
import { getMarket } from '../utils/market';
import TwoStepSetup from '../components/TwoStepSetup';

const US_TZ = ['America/New_York', 'America/Chicago', 'America/Denver', 'America/Phoenix', 'America/Los_Angeles', 'America/Anchorage', 'Pacific/Honolulu'];
const ROLE_LABEL = { owner: 'Owner', admin: 'Admin', manager: 'Manager', kitchen_staff: 'Staff', analyst: 'Analyst', view_only: 'View only' };

// Weather needs coordinates; a new store with no sales history can borrow another store's forecast until it has 28 days.
function LocationTuning({ l, locs, orgId, onSaved, canEdit }) {
  const [f, setF] = useState({
    latitude: l.latitude ?? '', longitude: l.longitude ?? '',
    analog_location_id: l.analog_location_id || '', analog_scale_factor: l.analog_scale_factor ?? 1,
  });
  const [msg, setMsg] = useState({ text: '', ok: true });
  const [busy, setBusy] = useState(false);
  const [suggest, setSuggest] = useState([]);
  useEffect(() => {
    api.get(`/forecast/analog-suggestions?location_id=${l.id}`).then((r) => setSuggest(r.data.suggestions || [])).catch(() => setSuggest([]));
  }, [l.id]);
  const num = (v) => (v === '' || v === null ? null : Number(v));
  const lookup = async () => {
    setMsg({ text: '', ok: true });
    try {
      const r = await api.get('/weather/geocode', { params: { zip_code: l.zip_code } });
      setF((p) => ({ ...p, latitude: r.data.latitude, longitude: r.data.longitude }));
      setMsg({ text: `Found ${r.data.place || 'location'}. Save to keep it.`, ok: true });
    } catch (x) { setMsg({ text: parseApiError(x, 'Lookup failed'), ok: false }); }
  };
  const save = async () => {
    setBusy(true); setMsg({ text: '', ok: true });
    try {
      await api.put(`/organizations/${orgId}/locations/${l.id}`, {
        name: l.name, latitude: num(f.latitude), longitude: num(f.longitude),
        analog_location_id: f.analog_location_id ? Number(f.analog_location_id) : null,
        analog_scale_factor: Number(f.analog_scale_factor) || 1,
      });
      setMsg({ text: 'Saved', ok: true }); onSaved();
    } catch (x) { setMsg({ text: parseApiError(x, 'Could not save'), ok: false }); } finally { setBusy(false); }
  };
  const dis = !canEdit;
  return (
    <div className="grid gap-3 sm:grid-cols-2 text-sm bg-slate-50 rounded-xl p-3">
      <div>
        <p className="text-xs font-bold text-slate-500 uppercase tracking-wider mb-1">Weather</p>
        <p className="text-xs text-slate-500 mb-2">Latitude and longitude let the forecast use this store's weather history and forecast. Without them it runs in seasonal mode.</p>
        <div className="flex flex-wrap gap-2 items-center">
          <input disabled={dis} className={`${input} w-28`} type="number" step="any" min="-90" max="90" placeholder="Latitude" aria-label={`Latitude for ${l.name}`}
            value={f.latitude} onChange={(e) => setF({ ...f, latitude: e.target.value })} />
          <input disabled={dis} className={`${input} w-28`} type="number" step="any" min="-180" max="180" placeholder="Longitude" aria-label={`Longitude for ${l.name}`}
            value={f.longitude} onChange={(e) => setF({ ...f, longitude: e.target.value })} />
          {canEdit && l.zip_code && <button type="button" className={btnGhost} onClick={lookup}>Look up from {getMarket() === 'IN' ? 'PIN' : 'ZIP'}</button>}
        </div>
      </div>
      <div>
        <p className="text-xs font-bold text-slate-500 uppercase tracking-wider mb-1">New-store analog</p>
        <p className="text-xs text-slate-500 mb-2">Until this store has 21 days of sales, its forecast is the analog store's forecast times the scale (0.8 = 20% smaller store).</p>
        {canEdit && suggest.length > 0 && !f.analog_location_id && (
          <div className="mb-2 rounded-lg border border-blue-200 bg-blue-50 p-2 text-xs text-blue-900">
            <p className="font-bold">Most similar store: {suggest[0].name}</p>
            <p>{suggest[0].reasons.join(', ')}. Suggested scale {suggest[0].suggested_scale}.</p>
            <button type="button" className="mt-1 font-bold underline min-h-[32px]"
              onClick={() => setF({ ...f, analog_location_id: suggest[0].location_id, analog_scale_factor: suggest[0].suggested_scale })}>Use it</button>
          </div>)}
        <div className="flex flex-wrap gap-2 items-center">
          <select disabled={dis} className={`${input} min-w-0`} aria-label={`Analog store for ${l.name}`} value={f.analog_location_id}
            onChange={(e) => setF({ ...f, analog_location_id: e.target.value })}>
            <option value="">No analog</option>
            {locs.filter((x) => x.id !== l.id).map((x) => <option key={x.id} value={x.id}>{x.name}</option>)}
          </select>
          <label className="flex items-center gap-1 text-xs text-slate-500">Scale
            <input disabled={dis || !f.analog_location_id} className={`${input} w-20`} type="number" step="0.05" min="0.05" max="20" aria-label={`Analog scale for ${l.name}`}
              value={f.analog_scale_factor} onChange={(e) => setF({ ...f, analog_scale_factor: e.target.value })} />
          </label>
        </div>
      </div>
      {canEdit && (
        <div className="sm:col-span-2 flex items-center gap-3">
          <button type="button" className={btn} disabled={busy} onClick={save}>{busy ? 'Saving…' : 'Save'}</button>
          {msg.text && <span className={`text-sm ${msg.ok ? 'text-green-600' : 'text-red-600'}`}>{msg.text}</span>}
        </div>
      )}
    </div>
  );
}

function Locations({ orgId, canEdit }) {
  // Address fields follow the account's market: US state code + ZIP, or Indian state + 6-digit PIN code
  const india = getMarket() === 'IN';
  const TZ = india ? ['Asia/Kolkata'] : US_TZ;
  const [locs, setLocs] = useState([]);
  const [regions, setRegions] = useState([]);
  const [f, setF] = useState({ name: '', address: '', city: '', state: '', zip_code: '', timezone: getMarket() === 'IN' ? 'Asia/Kolkata' : 'America/New_York', region_id: '' });
  const [region, setRegion] = useState('');
  const [editing, setEditing] = useState(null);
  const [err, setErr] = useState('');
  const load = useCallback(() => {
    api.get(`/organizations/${orgId}/locations`).then((r) => setLocs(r.data));
    api.get(`/organizations/${orgId}/regions`).then((r) => setRegions(r.data)).catch(() => {});
  }, [orgId]);
  useEffect(() => { load(); }, [load]);
  const add = async (e) => {
    e.preventDefault(); setErr('');
    try {
      await api.post(`/organizations/${orgId}/locations`, { ...f, region_id: f.region_id ? Number(f.region_id) : null, state: india ? f.state.trim() : f.state.toUpperCase() });
      setF({ ...f, name: '', address: '', city: '', zip_code: '' }); load();
    } catch (x) { setErr(parseApiError(x, 'Could not add location')); }
  };
  const addRegion = async () => { if (!region) return; try { await api.post(`/organizations/${orgId}/regions`, { name: region }); setRegion(''); load(); } catch (x) { setErr(parseApiError(x, 'Could not add region')); } };
  const setLocRegion = async (l, regionId) => {
    try { await api.put(`/organizations/${orgId}/locations/${l.id}`, { ...l, region_id: regionId ? Number(regionId) : null }); load(); }
    catch (x) { setErr(parseApiError(x, 'Could not update')); }
  };
  return (
    <Card title="Locations & regions">
      <ErrorBox message={err} />
      <table className="w-full text-sm mb-4"><tbody>{locs.map((l) => (
        <React.Fragment key={l.id}>
        <tr className="border-b border-slate-50">
          <td className="py-2 font-semibold">{l.name}<span className="block text-xs text-slate-400">{[l.address, l.city, l.state, l.zip_code].filter(Boolean).join(', ')} · {l.timezone}</span></td>
          <td className="py-2 text-right">{canEdit ? (
            <select className={input} value={l.region_id || ''} onChange={(e) => setLocRegion(l, e.target.value)} aria-label={`Region for ${l.name}`}>
              <option value="">No region</option>{regions.map((r) => <option key={r.id} value={r.id}>{r.name}</option>)}
            </select>) : regions.find((r) => r.id === l.region_id)?.name}</td>
          <td className="py-2 pl-2 text-right whitespace-nowrap">
            <button type="button" className="text-xs font-bold text-orange-600 hover:underline" aria-expanded={editing === l.id}
              onClick={() => setEditing(editing === l.id ? null : l.id)}>
              {editing === l.id ? 'Hide' : 'Weather & analog'}
              {l.latitude == null && editing !== l.id ? ' (no weather yet)' : ''}
            </button>
          </td>
        </tr>
        {editing === l.id && <tr><td colSpan={3} className="pb-3"><LocationTuning l={l} locs={locs} orgId={orgId} canEdit={canEdit} onSaved={load} /></td></tr>}
        </React.Fragment>))}</tbody></table>
      {canEdit && (<>
        <form onSubmit={add} className="grid gap-2 sm:grid-cols-6 text-sm">
          <input required className={`${input} sm:col-span-2`} placeholder="Store name" value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} />
          <input className={`${input} sm:col-span-2`} placeholder="Street address" value={f.address} onChange={(e) => setF({ ...f, address: e.target.value })} />
          <input className={input} placeholder="City" value={f.city} onChange={(e) => setF({ ...f, city: e.target.value })} />
          <input className={input} placeholder={india ? 'State, e.g. Karnataka' : 'State (TX)'} maxLength={india ? 40 : 2} value={f.state} onChange={(e) => setF({ ...f, state: e.target.value })} />
          <input className={input} placeholder={india ? 'PIN code' : 'ZIP'} pattern={india ? '\\d{6}' : '\\d{5}(-\\d{4})?'} inputMode="numeric" value={f.zip_code} onChange={(e) => setF({ ...f, zip_code: e.target.value })} />
          <select className={`${input} sm:col-span-2`} value={f.timezone} onChange={(e) => setF({ ...f, timezone: e.target.value })} aria-label="Time zone">{TZ.map((t) => <option key={t}>{t}</option>)}</select>
          <select className={`${input} sm:col-span-2`} value={f.region_id} onChange={(e) => setF({ ...f, region_id: e.target.value })} aria-label="Region">
            <option value="">No region</option>{regions.map((r) => <option key={r.id} value={r.id}>{r.name}</option>)}</select>
          <button className={btn}>Add location</button>
        </form>
        <div className="flex flex-wrap gap-2 mt-3 text-sm"><input className={`${input} flex-1 min-w-0`} placeholder={india ? 'New region, e.g. South India' : 'New region, e.g. Texas'} value={region} onChange={(e) => setRegion(e.target.value)} /><button type="button" className={btnGhost} onClick={addRegion}>Add region</button></div>
      </>)}
    </Card>
  );
}

function Team({ orgId, me }) {
  const [users, setUsers] = useState([]);
  const [locs, setLocs] = useState([]);
  const [f, setF] = useState({ email: '', full_name: '', role: 'manager', location_ids: [] });
  const [err, setErr] = useState('');
  const [msg, setMsg] = useState('');
  const load = useCallback(() => {
    api.get(`/organizations/${orgId}/users`).then((r) => setUsers(r.data)).catch((e) => setErr(parseApiError(e, 'Could not load team')));
    api.get(`/organizations/${orgId}/locations`).then((r) => setLocs(r.data));
  }, [orgId]);
  useEffect(() => { load(); }, [load]);
  const invite = async (e) => {
    e.preventDefault(); setErr(''); setMsg('');
    try {
      const r = await api.post(`/organizations/${orgId}/users`, { ...f, location_ids: f.location_ids.length ? f.location_ids : null });
      setMsg(r.data.email_sent ? `Invitation emailed to ${r.data.email}.`
        : `Invitation created, but email isn't configured.${r.data.dev_invite_token ? ` Test link: /accept-invite?token=${r.data.dev_invite_token}` : ''}`);
      setF({ email: '', full_name: '', role: 'manager', location_ids: [] }); load();
    } catch (x) { setErr(parseApiError(x, 'Could not invite')); }
  };
  const call = async (fn) => { setErr(''); try { await fn(); load(); } catch (x) { setErr(parseApiError(x, 'Could not update')); } };
  const roles = me.role === 'owner' ? ['admin', 'manager', 'staff'] : ['manager', 'staff'];
  return (
    <Card title="Team">
      <ErrorBox message={err} />{msg && <p className="text-sm text-green-700 mb-2 break-all">{msg}</p>}
      <div className="overflow-x-auto"><table className="w-full text-sm mb-4"><tbody>{users.map((u) => (
        <tr key={u.id} className="border-b border-slate-50 align-top">
          <td className="py-2"><span className="font-semibold">{u.full_name}</span><span className="block text-xs text-slate-400">{u.email}{!u.is_active ? ' · deactivated' : ''}</span></td>
          <td className="py-2">{u.id === me.user_id || u.role === 'owner' ? ROLE_LABEL[u.role] : (
            <select className={input} value={u.role === 'kitchen_staff' ? 'staff' : u.role} aria-label={`Role for ${u.full_name}`}
              onChange={(e) => call(() => api.put(`/organizations/${orgId}/users/${u.id}/role?new_role=${e.target.value}`))}>
              {[...new Set([...roles, u.role === 'kitchen_staff' ? 'staff' : u.role])].map((r) => <option key={r} value={r}>{ROLE_LABEL[r === 'staff' ? 'kitchen_staff' : r]}</option>)}
            </select>)}</td>
          <td className="py-2 text-xs">{['owner', 'admin'].includes(u.role) ? 'All locations' : (
            <select multiple className={`${input} w-44 h-20`} value={u.location_ids.map(String)} aria-label={`Locations for ${u.full_name}`}
              onChange={(e) => call(() => api.put(`/organizations/${orgId}/users/${u.id}/locations`, { location_ids: [...e.target.selectedOptions].map((o) => Number(o.value)) }))}>
              {locs.map((l) => <option key={l.id} value={l.id}>{l.name}</option>)}
            </select>)}
            {!['owner', 'admin'].includes(u.role) && <span className="block text-slate-400">{u.location_ids.length ? '' : 'none selected = all'}</span>}</td>
          <td className="py-2 text-right">{u.is_active && u.id !== me.user_id && u.role !== 'owner' && (
            <button className="text-xs text-red-600 font-semibold" onClick={() => window.confirm(`Deactivate ${u.full_name}?`) && call(() => api.post(`/organizations/${orgId}/users/${u.id}/deactivate`))}>Deactivate</button>)}</td>
        </tr>))}</tbody></table></div>
      <form onSubmit={invite} className="grid gap-2 sm:grid-cols-4 text-sm">
        <input required type="email" className={input} placeholder="Email" value={f.email} onChange={(e) => setF({ ...f, email: e.target.value })} />
        <input required className={input} placeholder="Full name" value={f.full_name} onChange={(e) => setF({ ...f, full_name: e.target.value })} />
        <select className={input} value={f.role} onChange={(e) => setF({ ...f, role: e.target.value })} aria-label="Role">{roles.map((r) => <option key={r} value={r}>{ROLE_LABEL[r === 'staff' ? 'kitchen_staff' : r]}</option>)}</select>
        <button className={btn}>Send invitation</button>
        {f.role !== 'admin' && locs.length > 1 && (
          <select multiple className={`${input} sm:col-span-4 h-20`} value={f.location_ids.map(String)} aria-label="Limit to locations"
            onChange={(e) => setF({ ...f, location_ids: [...e.target.selectedOptions].map((o) => Number(o.value)) })}>
            {locs.map((l) => <option key={l.id} value={l.id}>{l.name}</option>)}
          </select>)}
      </form>
    </Card>
  );
}

function Privacy({ me }) {
  const navigate = useNavigate();
  const { logout } = useAuth();
  const [days, setDays] = useState('');
  const [del, setDel] = useState({ password: '', confirm_business_name: '' });
  const [err, setErr] = useState('');
  const [msg, setMsg] = useState('');
  const exportData = async () => {
    try {
      const r = await api.get('/privacy/export', { responseType: 'blob' });
      const url = URL.createObjectURL(r.data);
      Object.assign(document.createElement('a'), { href: url, download: 'foodflow_export.json' }).click();
      URL.revokeObjectURL(url);
    } catch (x) { setErr(parseApiError(x, 'Export failed')); }
  };
  const saveRetention = async () => {
    try { await api.put('/privacy/retention', { days: days === '' ? null : Number(days) }); setMsg('Retention saved.'); }
    catch (x) { setErr(parseApiError(x, 'Could not save')); }
  };
  const deleteAccount = async (e) => {
    e.preventDefault();
    if (!window.confirm('This permanently deletes every location, user and record. Continue?')) return;
    try { await api.post('/privacy/delete-account', del); logout(); navigate('/'); }
    catch (x) { setErr(parseApiError(x, 'Could not delete')); }
  };
  if (me.role !== 'owner') return null;
  return (
    <Card title="Data & privacy">
      <ErrorBox message={err} />{msg && <p className="text-sm text-green-700 mb-2">{msg}</p>}
      <div className="space-y-4 text-sm">
        <div><p className="font-semibold">Export all data</p><p className="text-slate-500 mb-2">Every record in your account as a JSON file (passwords and access tokens excluded).</p>
          <button className={btnGhost} onClick={exportData}>Download export</button></div>
        <div><p className="font-semibold">Retention</p><p className="text-slate-500 mb-2">Automatically eligible for deletion after this many days (sales, waste, stock, forecasts, audit log). Leave blank to keep everything.</p>
          <div className="flex gap-2"><input type="number" min="90" max="3650" className={`${input} w-32`} value={days} onChange={(e) => setDays(e.target.value)} placeholder="e.g. 730" />
            <button className={btnGhost} onClick={saveRetention}>Save</button>
            <button className={btnGhost} onClick={() => api.post('/privacy/retention/apply').then(() => setMsg('Old records deleted.')).catch((x) => setErr(parseApiError(x, 'Failed')))}>Delete old records now</button></div></div>
        <form onSubmit={deleteAccount} className="border-t border-slate-100 pt-4">
          <p className="font-semibold text-red-700">Delete account</p>
          <p className="text-slate-500 mb-2">Permanently removes your organization, all locations, users and data, including uploaded files. This can't be undone.</p>
          <div className="flex flex-wrap gap-2">
            <input required className={input} placeholder="Type your business name" value={del.confirm_business_name} onChange={(e) => setDel({ ...del, confirm_business_name: e.target.value })} />
            <input required type="password" className={input} placeholder="Your password" value={del.password} onChange={(e) => setDel({ ...del, password: e.target.value })} />
            <button className="bg-red-600 hover:bg-red-700 text-white font-bold px-4 py-2 rounded-xl">Delete everything</button>
          </div>
        </form>
      </div>
    </Card>
  );
}

function Security() {
  const { logout } = useAuth();
  const navigate = useNavigate();
  const [f, setF] = useState({ current_password: '', new_password: '' });
  const [err, setErr] = useState('');
  const [msg, setMsg] = useState('');
  const change = async (e) => {
    e.preventDefault(); setErr('');
    try {
      const r = await api.post('/auth/change-password', f);
      localStorage.setItem('access_token', r.data.access_token);
      localStorage.setItem('refresh_token', r.data.refresh_token);
      setMsg('Password changed. Other devices have been signed out.'); setF({ current_password: '', new_password: '' });
    } catch (x) { setErr(parseApiError(x, 'Could not change password')); }
  };
  return (
    <Card title="Security">
      <ErrorBox message={err} />{msg && <p className="text-sm text-green-700 mb-2">{msg}</p>}
      <form onSubmit={change} className="flex flex-wrap gap-2 text-sm">
        <input required type="password" className={input} placeholder="Current password" value={f.current_password} onChange={(e) => setF({ ...f, current_password: e.target.value })} autoComplete="current-password" />
        <input required type="password" minLength={8} className={input} placeholder="New password" value={f.new_password} onChange={(e) => setF({ ...f, new_password: e.target.value })} autoComplete="new-password" />
        <button className={btnGhost}>Change password</button>
        <button type="button" className={btnGhost} onClick={async () => { await api.post('/auth/logout-all').catch(() => {}); logout(); navigate('/login'); }}>Sign out on all devices</button>
      </form>
      <TwoStepSetup />
    </Card>
  );
}

export default function Settings() {
  const { user, refreshUser } = useAuth();
  const [verifyMsg, setVerifyMsg] = useState('');
  if (!user) return null;
  const isAdmin = ['owner', 'admin'].includes(user.role);
  const resend = async () => {
    try { const r = await api.post('/auth/send-verification'); setVerifyMsg(r.data.dev_token ? `Test link: /verify-email?token=${r.data.dev_token}` : 'Verification email sent.'); refreshUser(); }
    catch (x) { setVerifyMsg(parseApiError(x, 'Could not send')); }
  };
  return (
    <div className="max-w-5xl mx-auto space-y-5 py-4 px-4">
      <PageHeader title="Settings" subtitle={user.email} />
      {!user.email_verified && (
        <div className="p-3 rounded-xl bg-amber-50 border border-amber-200 text-sm text-amber-800 flex flex-wrap items-center gap-3">
          Please confirm your email address. <button className="font-bold underline" onClick={resend}>Resend link</button>
          {verifyMsg && <span className="break-all">{verifyMsg}</span>}
        </div>
      )}
      <Locations orgId={user.organization_id} canEdit={isAdmin} />
      {isAdmin && <Team orgId={user.organization_id} me={user} />}
      <Security />
      <Privacy me={user} />
    </div>
  );
}
