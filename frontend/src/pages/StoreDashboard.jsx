import React, { useCallback, useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { api, parseApiError } from '../api/api';
import useLocations, { LocationPicker, NoLocations } from '../hooks/useLocations';
import { Card, ChannelPills, ErrorBox, PageHeader, Spinner, Stat, TagPills, btn, usd } from '../components/ui';
import OverrideDrawer from '../components/OverrideDrawer';
import BulkOrderDialog from '../components/BulkOrderDialog';
import { formatWeight } from '../utils/market';
import { useAuth } from '../context/AuthContext';

const CHANNEL_NAME = { DINE_IN: 'dine-in', PICKUP: 'pickup', DELIVERY_3PD: 'delivery apps' };

// To-do colour by how urgent it is: red = act now, yellow = today, blue = information
const ACTION_STYLE = {
  high: 'bg-red-50 hover:bg-red-100 text-red-900 border-red-200',
  medium: 'bg-yellow-50 hover:bg-yellow-100 text-yellow-900 border-yellow-200',
  low: 'bg-blue-50 hover:bg-blue-100 text-blue-900 border-blue-200',
};
const ACTION_ICON = { forecast: '📈', prep: '🍳', purchasing: '🛒', inventory: '📦', missing_sales: '🗓️' };

export default function StoreDashboard() {
  const { user } = useAuth();
  const [params] = useSearchParams();
  const { locations, locationId, setLocationId, loading } = useLocations();
  const [data, setData] = useState(null);
  const [error, setError] = useState('');
  const [drawer, setDrawer] = useState(false);
  const [bulk, setBulk] = useState(false);
  const canAdjust = ['owner', 'admin', 'manager'].includes(user?.role);

  const [channel, setChannel] = useState('ALL');

  const load = useCallback(() => {
    if (!locationId) return Promise.resolve();
    return api.get(`/hq/store/${locationId}`, { params: { channel } }).then((r) => setData(r.data))
      .catch((e) => setError(parseApiError(e, 'Could not load this store')));
  }, [locationId, channel]);

  useEffect(() => {
    const fromUrl = Number(params.get('location'));
    if (fromUrl && locations.some((l) => l.id === fromUrl)) setLocationId(fromUrl);
  }, [params, locations]);

  useEffect(() => {
    if (!locationId) return;
    load();
  }, [load]);

  useEffect(() => { setData(null); setChannel('ALL'); }, [locationId]);

  if (!loading && locations.length === 0) return <div className="max-w-5xl mx-auto py-4 px-4"><NoLocations /></div>;
  if (!data) return <div className="max-w-5xl mx-auto py-4 px-4"><ErrorBox message={error} />{!error && <Spinner />}</div>;

  return (
    <div className="max-w-5xl mx-auto space-y-5 py-4 px-4">
      <PageHeader title={data.location.name} subtitle={`Today, ${new Date(`${data.location.today}T12:00:00`).toLocaleDateString('en-US', { weekday: 'long', month: 'long', day: 'numeric' })}`}>
        <LocationPicker locations={locations} locationId={locationId} setLocationId={setLocationId} />
        {canAdjust && <button type="button" className={btn} onClick={() => setBulk(true)}>🍱 Bulk order</button>}
        {canAdjust && <button type="button" className={btn} onClick={() => setDrawer(true)}>📣 Busy day / promo</button>}
        {['owner', 'admin'].includes(user?.role) && <Link to="/hq" className="text-sm font-semibold text-orange-600 self-center min-h-[44px] flex items-center">All stores →</Link>}
      </PageHeader>
      <ErrorBox message={error} />

      <Link to="/kitchen" className="flex items-center gap-4 rounded-2xl bg-orange-500 hover:bg-orange-600 text-white p-4 shadow-sm">
        <span className="text-4xl leading-none" aria-hidden>👩‍🍳</span>
        <span className="flex-1">
          <span className="block text-lg font-black">Kitchen mode</span>
          <span className="block text-sm text-orange-50">Big picture buttons for your team: what to make, what was thrown away, what sold. English, हिन्दी, తెలుగు, Español.</span>
        </span>
        <span className="text-2xl font-black" aria-hidden>→</span>
      </Link>

      {data.actions.length > 0 && (
        <Card title="To do">
          <ul className="space-y-2">
            {data.actions.map((a, i) => (
              <li key={i}><Link to={a.link} className={`flex items-center gap-3 rounded-xl border px-3 min-h-[52px] text-base font-semibold ${ACTION_STYLE[a.severity] || ACTION_STYLE.medium}`}>
                <span className="text-2xl leading-none" aria-hidden>{ACTION_ICON[a.type] || '📌'}</span>
                <span className="flex-1">{a.message}</span><span aria-hidden className="text-xl">→</span></Link></li>
            ))}
          </ul>
        </Card>
      )}

      <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
        <Stat icon="💰" tone="blue" label="Sold today" value={data.today_sales.units == null ? '—' : Math.round(data.today_sales.units)} sub={data.today_sales.revenue_usd == null ? 'no sales entered yet' : usd(data.today_sales.revenue_usd)} />
        <Stat icon="🍳" label="Prep today" value={data.prep.total ? `${data.prep.done}/${data.prep.total}` : '—'} sub="dishes made"
          tone={!data.prep.total ? 'slate' : data.prep.done >= data.prep.total ? 'green' : 'yellow'} />
        <Stat icon="🗑️" label="Waste, last 7 days" value={data.waste_last_7d.records ? usd(data.waste_last_7d.cost_usd) : '—'} sub={data.waste_last_7d.records ? formatWeight(data.waste_last_7d.lbs) : 'nothing logged'} tone={data.waste_last_7d.cost_usd ? 'red' : 'slate'} />
      </div>

      {(data.active_overrides.length > 0 || data.velocity_alerts.length > 0) && (
        <Card title="Adjusted today">
          <ul className="space-y-1.5 text-sm">
            {data.active_overrides.map((o) => (
              <li key={`o${o.id}`} className="flex flex-wrap items-center gap-2"><span className="font-semibold">{o.menu_item_name}</span><TagPills small tags={[o.tag]} />
                {o.all_locations && <span className="text-xs text-slate-400">all locations</span>}</li>
            ))}
            {data.velocity_alerts.map((a) => (
              <li key={`v${a.id}`} className="flex flex-wrap items-center gap-2"><span className="font-semibold">{a.menu_item_name}</span>
                <TagPills small tags={[`Intraday Spike: ${a.velocity_ratio.toFixed(1)}x pace`]} />
                <span className="text-xs text-slate-400">today {Math.ceil(a.baseline_qty)} → {Math.ceil(a.nowcast_qty)}</span></li>
            ))}
          </ul>
        </Card>
      )}
      <div className="grid gap-5">
        <Card title={`Tomorrow's demand${channel === 'ALL' ? '' : `: ${CHANNEL_NAME[channel]}`}`} action={<Link to="/forecast" className="text-sm font-semibold text-orange-600">Details</Link>}>
          <ChannelPills value={channel} onChange={setChannel} available={!!data.channel_mix?.available} className="mb-3" />
          {data.tomorrow_forecast.length === 0 ? <p className="text-sm text-slate-500">{data.channel_available ? 'No forecast yet.' : 'No channel split yet.'}</p> : (
            <table className="w-full text-sm"><tbody>
              {data.tomorrow_forecast.slice(0, 12).map((f) => (
                <tr key={f.menu_item_name} className="border-b border-slate-50">
                  <td className="py-1.5 font-semibold text-slate-800">{f.menu_item_name}</td>
                  <td className="py-1.5 text-right font-black">{Math.ceil(f.predicted_qty)}</td>
                  <td className="py-1.5 text-right text-xs text-slate-400 w-24">{f.lower_qty != null ? `${Math.round(f.lower_qty)}–${Math.round(f.upper_qty)}` : f.data_sufficiency === 'insufficient' ? 'new item' : ''}</td>
                </tr>
              ))}
            </tbody></table>
          )}
        </Card>
      </div>
      <BulkOrderDialog open={bulk} onClose={() => setBulk(false)} locationId={locationId} today={data.location.today}
        items={data.override_items} onChanged={load} />
      <OverrideDrawer open={drawer} onClose={() => setDrawer(false)} locationId={locationId} today={data.location.today}
        items={data.override_items} overrides={data.active_overrides} canAllLocations={['owner', 'admin'].includes(user?.role)}
        onChanged={load} />
    </div>
  );
}
