import React, { useCallback, useEffect, useState } from 'react';
import { CheckCircle2, RotateCcw } from 'lucide-react';
import { api } from '../../api/api';
import { cachedGet, sendOrQueue, updateCache } from '../../utils/offline';
import { useAuth } from '../../context/AuthContext';
import { useT } from '../../i18n/LanguageContext';
import { EmptyNote, KitchenScreen, dishVisual, Result, StorePicker, useKitchenLocation } from './KitchenUI';

const fmt = (n) => (n == null ? '' : Number.isInteger(n) ? String(n) : String(Math.ceil(n)));

export default function MakeToday() {
  const { t } = useT();
  const { user } = useAuth();
  const { locations, locationId, setLocationId } = useKitchenLocation();
  const [plan, setPlan] = useState(null);
  const [busy, setBusy] = useState(null);
  const [result, setResult] = useState(null);
  const canBuild = ['owner', 'admin', 'manager'].includes(user?.role);

  const load = useCallback(() => {
    if (!locationId) return;
    cachedGet(`/prep/plan?location_id=${locationId}`).then((r) => setPlan(r.data))
      .catch(() => setResult({ ok: false, text: t('error_save') }));
  }, [locationId, t]);
  useEffect(() => { setPlan(null); load(); }, [load]);

  const mark = async (task, status) => {
    setBusy(task.id); setResult(null);
    try {
      const r = await sendOrQueue({ method: 'patch', url: `/prep/tasks/${task.id}`, data: { status }, label: `🍛 ${task.menu_item_name}` });
      if (r.queued) {
        const change = (p) => (p ? { ...p, tasks: (p.tasks || []).map((x) => (x.id === task.id ? { ...x, status } : x)) } : p);
        setPlan(change);
        updateCache(`/prep/plan?location_id=${locationId}`, change);
        setResult({ ok: true, text: t('off_saved_later') });
      } else load();
    }
    catch { setResult({ ok: false, text: t('error_save') }); }
    finally { setBusy(null); }
  };
  const build = async () => {
    setBusy('build'); setResult(null);
    try { await api.post('/prep/plan/generate', { location_id: locationId }); load(); }
    catch (e) { setResult({ ok: false, text: e.response?.status === 409 ? t('mk_no_forecast') : t('error_save') }); }
    finally { setBusy(null); }
  };

  const tasks = (plan?.tasks || []).filter((x) => x.status !== 'skipped');
  const toMake = tasks.filter((x) => !x.covered_by_carry_over);
  const pending = toMake.filter((x) => x.status !== 'done');
  const done = toMake.filter((x) => x.status === 'done');
  const covered = tasks.filter((x) => x.covered_by_carry_over);
  const speakText = () => [t('k_make'),
    plan?.progress?.total ? t('mk_progress', { done: plan.progress.done, total: plan.progress.total }) : t('mk_none'),
    ...pending.map((x) => `${x.menu_item_name}, ${fmt(x.planned_qty)} ${t('portions')}`)].join('. ');

  return (
    <KitchenScreen icon="🍛" title={t('k_make')} color="make" speakText={speakText}
      store={<StorePicker locations={locations} locationId={locationId} setLocationId={setLocationId} />}>
      <Result ok={result?.ok} text={result?.text} />
      {!plan ? <p className="text-lg text-stone-500">{t('loading')}</p> : tasks.length === 0 ? (
        <div className="space-y-3">
          <EmptyNote icon="📋" text={`${t('mk_none')}. ${canBuild ? '' : t('mk_ask')}`} />
          {canBuild && (
            <button type="button" onClick={build} disabled={busy === 'build'}
              className="w-full rounded-3xl bg-orange-500 hover:bg-orange-600 text-white text-2xl font-black min-h-[72px]">
              {busy === 'build' ? t('loading') : t('mk_make_list')}
            </button>)}
        </div>
      ) : (<>
        {toMake.length > 0 && (
          <div className="rounded-3xl bg-white border-2 border-stone-200 p-4">
            <div className="flex items-center justify-between gap-3 text-lg font-bold">
              <span>{pending.length === 0 ? `🎉 ${t('mk_all_done')}` : t('mk_progress', { done: done.length, total: toMake.length })}</span>
              <span className="tabular-nums text-stone-500">{done.length}/{toMake.length}</span>
            </div>
            <div className="mt-2 h-4 rounded-full bg-stone-100 overflow-hidden">
              <div className="h-full bg-green-500 rounded-full transition-all" style={{ width: `${(done.length / toMake.length) * 100}%` }} />
            </div>
          </div>)}
        <ul className="grid gap-3 md:grid-cols-2">
          {pending.map((x) => (
            <li key={x.id} className="rounded-3xl bg-white border-2 border-orange-200 p-4 flex items-center gap-4">
              <span className="text-5xl leading-none flex-shrink-0" aria-hidden>{dishVisual({ name: x.menu_item_name })}</span>
              <div className="flex-1 min-w-0">
                <p className="text-lg font-bold text-stone-900 leading-tight">{x.menu_item_name}</p>
                <p className="text-5xl font-black text-orange-600 tabular-nums leading-tight">{fmt(x.planned_qty)}
                  <span className="text-base font-bold text-stone-500 ml-1">{t('portions')}</span></p>
                {x.batch_size > 1 && x.batches ? <p className="text-sm font-semibold text-stone-500">{t('mk_batches', { n: fmt(x.batches) })}</p> : null}
              </div>
              <button type="button" onClick={() => mark(x, 'done')} disabled={busy === x.id} aria-label={`${t('done')}: ${x.menu_item_name}`}
                className="flex flex-col items-center justify-center rounded-3xl bg-green-600 hover:bg-green-700 text-white w-24 min-h-[96px] font-black">
                <CheckCircle2 className="w-10 h-10" aria-hidden />{t('done')}
              </button>
            </li>))}
        </ul>
        {done.length > 0 && (
          <ul className="grid gap-2 md:grid-cols-2">
            {done.map((x) => (
              <li key={x.id} className="rounded-3xl bg-green-50 border-2 border-green-200 p-3 flex items-center gap-3">
                <CheckCircle2 className="w-8 h-8 text-green-600 flex-shrink-0" aria-hidden />
                <span className="text-3xl flex-shrink-0" aria-hidden>{dishVisual({ name: x.menu_item_name }, 'w-12 h-12')}</span>
                <div className="flex-1 min-w-0">
                  <p className="font-bold text-green-900 truncate">{x.menu_item_name} · {fmt(x.actual_prepared_qty ?? x.planned_qty)}</p>
                  {x.top_up_qty ? <p className="text-base font-black text-orange-700">{t('mk_more', { n: fmt(x.top_up_qty) })}</p> : null}
                </div>
                <button type="button" onClick={() => mark(x, 'pending')} disabled={busy === x.id} aria-label={`${t('undo')}: ${x.menu_item_name}`}
                  className="flex items-center gap-1 rounded-2xl border-2 border-green-300 bg-white px-3 min-h-[48px] text-sm font-bold text-green-800">
                  <RotateCcw className="w-4 h-4" aria-hidden />{t('undo')}
                </button>
              </li>))}
          </ul>)}
        {covered.length > 0 && (
          <div className="rounded-3xl bg-blue-50 border-2 border-blue-200 p-4">
            <p className="font-bold text-blue-900 mb-1">♻️ {t('mk_covered')}</p>
            <p className="text-blue-900 flex flex-wrap items-center gap-x-5 gap-y-2">{covered.map((x) => (
              <span key={x.id} className="inline-flex items-center gap-2">
                <span className="text-2xl" aria-hidden>{dishVisual({ name: x.menu_item_name }, 'w-9 h-9')}</span>{x.menu_item_name}
              </span>))}</p>
          </div>)}
      </>)}
    </KitchenScreen>
  );
}
