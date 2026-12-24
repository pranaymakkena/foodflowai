import React, { useEffect, useState } from 'react';
import { cachedGet, sendOrQueue } from '../../utils/offline';
import { useT } from '../../i18n/LanguageContext';
import { dishIcon, ingredientIcon } from '../../utils/foodIcons';
import { getMarket, toLbs, weightUnit } from '../../utils/market';
import ScanWaste from './ScanWaste';
import { EmptyNote, KitchenScreen, dishVisual, Question, Result, SaveButton, Stepper, StorePicker, Tile, TileGrid, useKitchenLocation } from './KitchenUI';

const REASONS = [
  ['overproduction', '🍲'], ['spoilage', '🤢'], ['expiration', '📅'], ['prep_error', '🔥'],
  ['customer_return', '↩️'], ['storage', '🧊'], ['other', '❓'],
];

export default function ThrownAway() {
  const { t } = useT();
  const { locations, locationId, setLocationId, today } = useKitchenLocation();
  const [tab, setTab] = useState('dish');
  const [dishes, setDishes] = useState([]);
  const [ingredients, setIngredients] = useState([]);
  const [item, setItem] = useState(null);
  const [byPortion, setByPortion] = useState(false);
  const [qty, setQty] = useState(1);
  const [reason, setReason] = useState('');
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState(null);
  const [reviewing, setReviewing] = useState(false);   // checking a camera scan
  const unit = weightUnit();

  useEffect(() => {
    if (!locationId) return;
    cachedGet(`/menu/location/${locationId}/items`).then((r) => setDishes(r.data || [])).catch(() => setDishes([]));
    cachedGet('/menu/ingredients').then((r) => setIngredients(r.data || [])).catch(() => setIngredients([]));
  }, [locationId]);

  const pick = (kind, it) => {
    setItem({ kind, ...it });
    const portions = kind === 'dish' && it.serving_size > 0;
    setByPortion(portions);
    setQty(1); setReason(''); setResult(null);
  };

  const save = async () => {
    const n = Number(qty);
    if (!item || !n || n <= 0 || !reason) return;
    // Waste is stored in pounds. Portions use the dish's serving size, which restaurants enter in grams (above 30)
    // or ounces (same rule as the server's Quick Entry); weights follow the market unit.
    const sz = item.serving_size || 0;
    const lbs = byPortion ? n * (sz > 30 ? sz / 453.592 : sz / 16) : toLbs(n);
    setBusy(true); setResult(null);
    try {
      const r = await sendOrQueue({ url: '/waste/', label: `🗑️ ${item.name}`, data: {
        location_id: locationId, item_name: item.name, item_type: item.kind === 'dish' ? 'menu_item' : 'ingredient',
        waste_lbs: Math.round(lbs * 1000) / 1000, reason, waste_date: today,
        notes: byPortion ? `${n} ${t('portions')}` : null,
      } });
      const saved = t('w_saved', { qty: `${n} ${byPortion ? t('portions') : unit}`, item: item.name });
      setResult({ ok: true, text: r.queued ? `${saved} · ${t('off_saved_later')}` : saved });
      setItem(null); setReason('');
    } catch { setResult({ ok: false, text: t('error_save') }); }
    finally { setBusy(false); }
  };

  const list = tab === 'dish'
    ? dishes.map((d) => ({ id: d.id, name: d.dish_name, icon: dishVisual(d), photo_url: d.photo_url, serving_size: d.serving_size }))
    : ingredients.map((g) => ({ id: g.id, name: g.name, icon: ingredientIcon(g.name, g.storage) }));
  const speakText = () => (item ? [item.name, t('w_how_much'), t('w_why'), ...REASONS.map(([r]) => t(`r_${r}`))] : [t('w_pick')]).join('. ');

  return (
    <KitchenScreen icon="🗑️" title={t('k_waste')} color="waste" speakText={speakText}
      store={<StorePicker locations={locations} locationId={locationId} setLocationId={setLocationId} />}>
      <Result ok={result?.ok} text={result?.text} />
      {!item ? (<>
        <ScanWaste locationId={locationId} today={today} dishes={dishes} reasons={REASONS} onSaved={() => setResult(null)} onReviewing={setReviewing} />
        {!reviewing && (<>
        <Question>{t('w_pick')}</Question>
        <div className="grid grid-cols-2 gap-2">
          {[['dish', '🍽️', 'w_dishes'], ['ingredient', '🥕', 'w_ingredients']].map(([k, ic, l]) => (
            <button key={k} type="button" onClick={() => setTab(k)} aria-pressed={tab === k}
              className={`rounded-2xl border-2 min-h-[60px] text-lg font-bold ${tab === k ? 'border-red-500 bg-red-50 text-red-800' : 'border-stone-200 bg-white text-stone-700'}`}>
              <span aria-hidden>{ic}</span> {t(l)}
            </button>))}
        </div>
        {list.length === 0 ? <EmptyNote icon="🤷" text={t(tab === 'dish' ? 'no_dishes' : 'no_ingredients')} /> : (
          <TileGrid>{list.map((it) => <Tile key={`${tab}${it.id}`} icon={it.icon} label={it.name} onClick={() => pick(tab, it)} />)}</TileGrid>)}
        </>)}
      </>) : (<>
        <div className="flex items-center gap-3 rounded-3xl bg-white border-2 border-red-200 p-3">
          <span className="text-5xl" aria-hidden>{item.kind === 'dish' ? (item.photo_url ? dishVisual(item) : dishIcon(item.name)) : ingredientIcon(item.name)}</span>
          <p className="flex-1 text-xl font-black">{item.name}</p>
          <button type="button" onClick={() => setItem(null)} className="rounded-2xl border-2 border-stone-200 px-4 min-h-[52px] font-bold">{t('cancel')}</button>
        </div>
        <Question>{t('w_how_much')}</Question>
        {item.kind === 'dish' && item.serving_size > 0 && (
          <div className="grid grid-cols-2 gap-2">
            {[[true, `🍽️ ${t('portions')}`], [false, `⚖️ ${unit}`]].map(([v, l]) => (
              <button key={String(v)} type="button" onClick={() => { setByPortion(v); setQty(1); }} aria-pressed={byPortion === v}
                className={`rounded-2xl border-2 min-h-[56px] text-lg font-bold ${byPortion === v ? 'border-red-500 bg-red-50' : 'border-stone-200 bg-white'}`}>{l}</button>))}
          </div>)}
        <Stepper value={qty} onChange={setQty} step={byPortion ? 1 : (getMarket() === 'IN' ? 0.5 : 1)}
          unit={byPortion ? t('portions') : unit} quick={byPortion ? [1, 2, 5, 10] : [0.5, 1, 2, 5]} />
        <Question>{t('w_why')}</Question>
        <TileGrid cols="grid-cols-2 sm:grid-cols-4">
          {REASONS.map(([r, ic]) => <Tile key={r} icon={ic} label={t(`r_${r}`)} selected={reason === r} tone="bad" onClick={() => setReason(r)} />)}
        </TileGrid>
        <SaveButton onClick={save} busy={busy} disabled={!reason || !(Number(qty) > 0)} />
      </>)}
    </KitchenScreen>
  );
}
