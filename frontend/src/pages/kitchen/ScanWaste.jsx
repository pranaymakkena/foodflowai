import React, { useEffect, useRef, useState } from 'react';
import { Camera, X } from 'lucide-react';
import { api, parseApiError } from '../../api/api';
import { useAuth } from '../../context/AuthContext';
import { useT } from '../../i18n/LanguageContext';
import { ingredientIcon } from '../../utils/foodIcons';
import { fromLbs, toLbs, weightUnit } from '../../utils/market';
import { sendOrQueue } from '../../utils/offline';
import { dishVisual, Question, Result, SaveButton, Stepper, Tile, TileGrid } from './KitchenUI';

// Photo of the bin or tray (ideally on the scale) -> suggested waste entries. Staff check, then save.
// The photo is shrunk on the phone (longest side 1280 px) and is not kept by FoodFlow AI.
function shrink(file, max = 1280) {
  return new Promise((resolve, reject) => {
    const img = new Image();
    const url = URL.createObjectURL(file);
    img.onload = () => {
      const s = Math.min(1, max / Math.max(img.width, img.height));
      const c = document.createElement('canvas');
      c.width = Math.round(img.width * s);
      c.height = Math.round(img.height * s);
      c.getContext('2d').drawImage(img, 0, 0, c.width, c.height);
      URL.revokeObjectURL(url);
      c.toBlob((b) => (b ? resolve(b) : reject(new Error('photo'))), 'image/jpeg', 0.85);
    };
    img.onerror = () => { URL.revokeObjectURL(url); reject(new Error('photo')); };
    img.src = url;
  });
}

const METHOD = { scale: ['⚖️', 'sc_from_scale', 'bg-green-100 text-green-800'], portions: ['🍽️', 'sc_portions', 'bg-blue-100 text-blue-800'],
  estimate: ['👁️', 'sc_guess', 'bg-yellow-100 text-yellow-900'], unknown: ['❓', 'sc_guess', 'bg-yellow-100 text-yellow-900'] };

export default function ScanWaste({ locationId, today, dishes, reasons, onSaved, onReviewing }) {
  const { t } = useT();
  const { user } = useAuth();
  const [enabled, setEnabled] = useState(false);
  const [busy, setBusy] = useState(false);
  const [rows, setRows] = useState(null);
  const [seen, setSeen] = useState('');
  const [reason, setReason] = useState('');
  const [result, setResult] = useState(null);
  const input = useRef(null);
  const unit = weightUnit();

  useEffect(() => { onReviewing?.(Boolean(rows)); }, [rows, onReviewing]);
  useEffect(() => { api.get('/waste-scan/status').then((r) => setEnabled(!!r.data.enabled)).catch(() => setEnabled(false)); }, []);
  if (!enabled) {
    // Staff just don't see the button; owners and managers are told how to switch it on
    if (user?.role === 'kitchen_staff') return null;
    return (
      <p className="rounded-2xl border-2 border-dashed border-stone-300 bg-white px-4 py-3 text-base text-stone-600">
        📷 {t('sc_off')}
      </p>);
  }

  const pick = async (e) => {
    const file = e.target.files?.[0];
    e.target.value = '';
    if (!file) return;
    if (!navigator.onLine) { setResult({ ok: false, text: t('sc_offline') }); return; }
    setBusy(true); setResult(null); setRows(null);
    try {
      const form = new FormData();
      form.append('file', await shrink(file), 'waste.jpg');
      const r = await api.post(`/waste-scan?location_id=${locationId}`, form, { headers: { 'Content-Type': 'multipart/form-data' } });
      const items = (r.data.items || []).map((i) => ({ ...i, qty: i.lbs == null ? '' : Math.round(fromLbs(i.lbs) * 100) / 100 }));
      const seenNames = (r.data.unmatched || []).join(', ');
      if (!items.length) {
        setResult({ ok: false, text: seenNames ? `${t('sc_none')} 👀 ${t('sc_saw')}: ${seenNames}` : t('sc_none') });
        return;
      }
      setSeen(seenNames);
      setRows(items);
      setReason(items.find((i) => i.reason)?.reason || '');
    } catch (e) {
      // Kitchen staff get the simple message; owners and managers also see why (for example a wrong key or a rate limit)
      const why = user?.role !== 'kitchen_staff' ? parseApiError(e, '') : '';
      setResult({ ok: false, text: why ? `${t('sc_failed')} (${why})` : t('sc_failed') });
    }
    finally { setBusy(false); }
  };

  const saveAll = async () => {
    const list = rows.filter((r) => Number(r.qty) > 0);
    if (!list.length || !reason) return;
    setBusy(true);
    let queued = 0;
    try {
      for (const r of list) {
        const how = r.method === 'scale' ? 'weight read from the scale' : r.method === 'portions' ? `${r.portions} portions counted` : 'rough guess from the photo';
        const res = await sendOrQueue({ url: '/waste/', label: `🗑️ ${r.name}`, data: {
          location_id: locationId, item_name: r.name, item_type: r.kind === 'dish' ? 'menu_item' : 'ingredient',
          waste_lbs: Math.round(toLbs(Number(r.qty)) * 1000) / 1000, reason, waste_date: today,
          notes: `Camera scan: ${how}`,
        } });
        if (res.queued) queued += 1;
      }
      setResult({ ok: true, text: `${t('sc_saved_n', { n: list.length })}${queued ? ` · ${t('off_saved_later')}` : ''}` });
      setRows(null); setReason('');
      onSaved?.();
    } catch { setResult({ ok: false, text: t('error_save') }); }
    finally { setBusy(false); }
  };

  const icon = (r) => (r.kind === 'dish' ? dishVisual(dishes.find((d) => d.id === r.id) || { name: r.name }) : ingredientIcon(r.name));
  return (
    <div className="space-y-3">
      <Result ok={result?.ok} text={result?.text} />
      {!rows ? (<>
        <button type="button" onClick={() => input.current?.click()} disabled={busy}
          className="w-full flex items-center justify-center gap-3 rounded-3xl bg-slate-900 hover:bg-slate-800 disabled:bg-stone-400 text-white text-2xl font-black min-h-[88px] shadow-md">
          <Camera className="w-9 h-9" aria-hidden /> {busy ? t('sc_scanning') : t('sc_scan')}
        </button>
        <input ref={input} type="file" accept="image/*" capture="environment" className="sr-only" onChange={pick} aria-label={t('sc_scan')} />
        <p className="text-base text-stone-600">💡 {t('sc_tip')}</p>
      </>) : (<>
        <Question>{t('sc_check')}</Question>
        {seen && <p className="rounded-2xl bg-yellow-50 border-2 border-yellow-200 text-yellow-900 px-4 py-3 text-base font-semibold">👀 {t('sc_saw')}: {seen}. {t('sc_not_in_list')}</p>}
        <ul className="space-y-3">
          {rows.map((r, idx) => {
            const [mi, ml, mc] = METHOD[r.method] || METHOD.unknown;
            return (
              <li key={`${r.kind}${r.id}`} className="rounded-3xl bg-white border-2 border-red-200 p-3 space-y-2">
                <div className="flex items-center gap-3">
                  <span className="text-5xl" aria-hidden>{icon(r)}</span>
                  <div className="flex-1 min-w-0">
                    <p className="text-xl font-black">{r.name}</p>
                    <span className={`inline-block mt-1 px-2 py-0.5 rounded-full text-sm font-bold ${mc}`}>{mi} {t(ml, { n: r.portions ?? '' })}</span>
                  </div>
                  <button type="button" onClick={() => setRows(rows.filter((_, j) => j !== idx))} aria-label={`${t('sc_remove')}: ${r.name}`}
                    className="flex items-center gap-1 rounded-2xl border-2 border-stone-200 px-3 min-h-[48px] font-bold text-stone-700">
                    <X className="w-5 h-5" aria-hidden /> {t('sc_remove')}</button>
                </div>
                <Stepper value={r.qty} onChange={(v) => setRows(rows.map((x, j) => (j === idx ? { ...x, qty: v } : x)))}
                  step={0.1} unit={unit} />
              </li>);
          })}
        </ul>
        <Question>{t('w_why')}</Question>
        <TileGrid cols="grid-cols-2 sm:grid-cols-4">
          {reasons.map(([k, ic]) => <Tile key={k} icon={ic} label={t(`r_${k}`)} selected={reason === k} tone="bad" onClick={() => setReason(k)} />)}
        </TileGrid>
        <SaveButton onClick={saveAll} busy={busy} disabled={!reason || !rows.some((r) => Number(r.qty) > 0)}>{t('sc_save_all')}</SaveButton>
        <button type="button" onClick={() => setRows(null)} className="w-full rounded-2xl border-2 border-stone-200 bg-white min-h-[52px] text-lg font-bold">{t('cancel')}</button>
      </>)}
    </div>
  );
}
