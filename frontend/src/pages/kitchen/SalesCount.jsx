import React, { useCallback, useEffect, useState } from 'react';
import { cachedGet, sendOrQueue, updateCache } from '../../utils/offline';
import { useT } from '../../i18n/LanguageContext';
import RupeeIcon from '../../components/RupeeIcon';
import { EmptyNote, KitchenScreen, dishVisual, Question, Result, SaveButton, Stepper, StorePicker, Tile, TileGrid, useKitchenLocation } from './KitchenUI';
const ORDER_TYPES = [['DINE_IN', '🍽', 'ch_dine_in'], ['PICKUP', '🛍', 'ch_pickup'], ['DELIVERY_3PD', '🛵', 'ch_delivery']];

const CHANNELS = [['ALL', '🧾', 'ch_all'], ...ORDER_TYPES];

export default function SalesCount() {
  const { t } = useT();
  const { locations, locationId, setLocationId, today } = useKitchenLocation();
  const [dishes, setDishes] = useState([]);
  const [todayRows, setTodayRows] = useState([]);
  const [dish, setDish] = useState(null);
  const [channel, setChannel] = useState('ALL');
  const [qty, setQty] = useState(0);
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState(null);
  const [ask, setAsk] = useState(null);          // {id, item, made, sold}: "did it sell out?"

  const loadToday = useCallback(() => {
    if (!locationId) return;
    cachedGet(`/sales/items?location_id=${locationId}&days=1`)
      .then((r) => setTodayRows((r.data || []).filter((x) => x.sale_date === today && x.daypart === 'all_day'))).catch(() => {});
  }, [locationId, today]);
  useEffect(() => {
    if (!locationId) return;
    cachedGet(`/menu/location/${locationId}/items`).then((r) => setDishes(r.data || [])).catch(() => setDishes([]));
    loadToday();
  }, [locationId, loadToday]);

  const savedFor = (name, ch) => todayRows.filter((x) => x.menu_item_name.toLowerCase() === name.toLowerCase() && (!ch || x.channel === ch))
    .reduce((s, x) => s + (x.quantity || 0), 0);
  const choose = (d, ch = 'ALL') => { setDish(d); setChannel(ch); setQty(savedFor(d.dish_name, ch)); setResult(null); };

  const save = async () => {
    const n = Number(qty);
    if (!dish || !(n >= 0)) return;
    setBusy(true); setResult(null);
    try {
      // The number is the total sold today for this dish and order type, so it replaces an earlier entry
      const row = { sale_date: today, menu_item_name: dish.dish_name, quantity: n, daypart: 'all_day', channel };
      const r = await sendOrQueue({ url: '/sales/items', label: `₹ ${dish.dish_name}`,
        data: { location_id: locationId, replace_existing: true, rows: [row] } });
      const saved = t('s_saved', { qty: n, item: dish.dish_name });
      setResult({ ok: true, text: r.queued ? `${saved} · ${t('off_saved_later')}` : saved });
      if (!r.queued) checkSoldOut(dish.dish_name, savedFor(dish.dish_name) - savedFor(dish.dish_name, channel) + n);
      if (r.queued) {
        // Show the new total straight away, and keep it on the phone until the internet is back
        const same = (x) => x.sale_date === today && x.menu_item_name.toLowerCase() === dish.dish_name.toLowerCase() && x.channel === channel && x.daypart === 'all_day';
        const swap = (rows) => [...(rows || []).filter((x) => !same(x)), row];
        setTodayRows(swap);
        updateCache(`/sales/items?location_id=${locationId}&days=1`, swap);
        setDish(null);
      } else { setDish(null); loadToday(); }
    } catch { setResult({ ok: false, text: t('error_save') }); }
    finally { setBusy(false); }
  };

  // Sold as many as the kitchen made? Then demand was probably higher: ask, so the forecast isn't pulled down
  const checkSoldOut = async (name, sold) => {
    try {
      const plan = (await cachedGet(`/prep/plan?location_id=${locationId}`)).data;
      const task = (plan.tasks || []).find((x) => x.menu_item_name.toLowerCase() === name.toLowerCase());
      const made = task ? (task.actual_prepared_qty ?? task.planned_qty) : 0;
      if (task && made > 0 && sold >= made && !task.sold_out) setAsk({ id: task.id, item: name, made, sold });
    } catch { /* no prep list today: nothing to compare with */ }
  };
  const answerSoldOut = async (yes) => {
    const a = ask;
    setAsk(null);
    if (!yes || !a) return;
    try {
      const r = await sendOrQueue({ method: 'patch', url: `/prep/tasks/${a.id}`, data: { sold_out: true }, label: `🚫 ${a.item}` });
      const text = t('so_saved', { item: a.item });
      setResult({ ok: true, text: r.queued ? `${text} · ${t('off_saved_later')}` : text });
    } catch { setResult({ ok: false, text: t('error_save') }); }
  };

  const speakText = () => (dish ? [dish.dish_name, t('s_how_many')] : [t('g_dish')]).join('. ');
  return (
    <KitchenScreen icon={<RupeeIcon />} title={t('k_sales')} color="sales" speakText={speakText}
      store={<StorePicker locations={locations} locationId={locationId} setLocationId={setLocationId} />}>
      <Result ok={result?.ok} text={result?.text} />
      {ask && (
        <div role="alertdialog" aria-label={t('so_q', ask)} className="rounded-3xl border-2 border-red-300 bg-red-50 p-4 space-y-3">
          <p className="text-xl font-black text-stone-900">🚫 {t('so_q', ask)}</p>
          <div className="grid grid-cols-2 gap-3">
            <button type="button" onClick={() => answerSoldOut(true)} className="rounded-2xl bg-red-600 text-white font-black text-lg min-h-[64px]">✓ {t('so_yes')}</button>
            <button type="button" onClick={() => answerSoldOut(false)} className="rounded-2xl border-2 border-stone-300 bg-white font-black text-lg min-h-[64px]">✗ {t('so_no')}</button>
          </div>
        </div>)}
      {!dish ? (<>
        <Question>{t('g_dish')}</Question>
        {dishes.length === 0 ? <EmptyNote icon="🤷" text={t('no_dishes')} /> : (
          <TileGrid>{dishes.map((d) => {
            const n = savedFor(d.dish_name);
            return <Tile key={d.id} icon={dishVisual(d)} label={d.dish_name}
              sub={n ? `✓ ${n}` : null} selected={n > 0} tone="good" onClick={() => choose(d)} />;
          })}</TileGrid>)}
      </>) : (<>
        <div className="flex items-center gap-3 rounded-3xl bg-white border-2 border-blue-200 p-3">
          <span className="text-5xl" aria-hidden>{dishVisual(dish)}</span>
          <p className="flex-1 text-xl font-black">{dish.dish_name}</p>
          <button type="button" onClick={() => setDish(null)} className="rounded-2xl border-2 border-stone-200 px-4 min-h-[52px] font-bold">{t('cancel')}</button>
        </div>
        <Question>{t('s_order_type')}</Question>
        <TileGrid cols="grid-cols-2 sm:grid-cols-4">
          {CHANNELS.map(([k, ic, l]) => <Tile key={k} icon={ic} label={t(l)} selected={channel === k}
            onClick={() => { setChannel(k); setQty(savedFor(dish.dish_name, k)); }} />)}
        </TileGrid>
        <Question>{t('s_how_many')}</Question>
        <Stepper value={qty} onChange={setQty} step={1} unit={t('portions')} quick={[10, 20, 50, 100]} />
        {savedFor(dish.dish_name, channel) > 0 && <p className="text-base font-semibold text-stone-500">{t('s_so_far', { n: savedFor(dish.dish_name, channel) })}</p>}
        <SaveButton onClick={save} busy={busy} disabled={qty === '' || !(Number(qty) >= 0)} />
      </>)}
    </KitchenScreen>
  );
}
