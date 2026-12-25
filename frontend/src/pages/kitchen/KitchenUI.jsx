import React, { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { ArrowLeft, CheckCircle2, LayoutGrid, LogOut, Mic, Minus, Plus, XCircle } from 'lucide-react';
import { BASE_URL } from '../../api/api';
import { dishIcon } from '../../utils/foodIcons';
import { clearFailed, flushQueue, useOfflineQueue } from '../../utils/offline';
import { parseSpokenNumber, useVoice } from '../../utils/voice';
import { useAuth } from '../../context/AuthContext';
import useLocations from '../../hooks/useLocations';
import { LanguagePicker, ListenButton, useT } from '../../i18n/LanguageContext';

// One colour per task, used on its home tile and its screen header, so staff can find a task by colour.
export const TASK_COLORS = {
  make: { tile: 'bg-orange-500 hover:bg-orange-600', soft: 'bg-orange-50 border-orange-200', text: 'text-orange-700' },
  waste: { tile: 'bg-red-500 hover:bg-red-600', soft: 'bg-red-50 border-red-200', text: 'text-red-700' },
  delivery: { tile: 'bg-green-600 hover:bg-green-700', soft: 'bg-green-50 border-green-200', text: 'text-green-700' },
  usefirst: { tile: 'bg-yellow-400 hover:bg-yellow-500 !text-stone-900', soft: 'bg-yellow-50 border-yellow-200', text: 'text-yellow-800' },
  guest: { tile: 'bg-purple-600 hover:bg-purple-700', soft: 'bg-purple-50 border-purple-200', text: 'text-purple-700' },
  sales: { tile: 'bg-blue-600 hover:bg-blue-700', soft: 'bg-blue-50 border-blue-200', text: 'text-blue-700' },
};

/** Top bar in Kitchen mode: logo (home), language, full app, log out. Big touch targets. */
export function KitchenBar() {
  const { t } = useT();
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  return (
    <header className="bg-white border-b border-stone-200 sticky top-0 z-50 shadow-sm">
      <div className="max-w-5xl mx-auto px-3 sm:px-6 py-2 flex items-center justify-between gap-2">
        <Link to="/kitchen" className="flex items-center min-h-[48px]" aria-label={t('home')}>
          <img src="/foodflow-logo.png" alt="FoodFlow AI" className="h-10 sm:h-11 w-auto" />
        </Link>
        <div className="flex items-center gap-2">
          <LanguagePicker />
          {user?.role !== 'kitchen_staff' && (
            <Link to="/store" aria-label={t('full_app')} title={t('full_app')}
              className="flex items-center justify-center gap-2 rounded-xl border border-stone-200 px-3 min-w-[44px] min-h-[44px] text-sm font-semibold text-stone-700 hover:bg-stone-50">
              <LayoutGrid className="w-5 h-5 sm:w-4 sm:h-4" aria-hidden /> <span className="hidden min-[430px]:inline">{t('full_app')}</span>
            </Link>)}
          <button type="button" onClick={() => { logout(); navigate('/login'); }} aria-label={t('logout')} title={t('logout')}
            className="flex items-center justify-center rounded-xl border border-stone-200 w-11 h-11 text-stone-600 hover:bg-stone-50">
            <LogOut className="w-5 h-5" aria-hidden />
          </button>
        </div>
      </div>
      <OfflineBanner />
    </header>
  );
}

/** Shows when the phone is offline or has saves waiting, so staff know nothing is lost. */
export function OfflineBanner() {
  const { t } = useT();
  const { online, pending, failed } = useOfflineQueue();
  if (online && !pending.length && !failed.length) return null;
  return (
    <div role="status" className="border-t border-stone-200">
      {!online && (
        <p className="bg-stone-800 text-white px-4 py-2 text-base font-bold text-center">📴 {t('off_offline')}</p>)}
      {pending.length > 0 && (
        <div className="bg-yellow-100 text-yellow-900 px-4 py-2 flex flex-wrap items-center justify-center gap-3 text-base font-semibold">
          <span>📤 {t('off_pending', { n: pending.length })}</span>
          {online && <button type="button" onClick={() => flushQueue()} className="rounded-xl border-2 border-yellow-400 bg-white px-3 min-h-[44px] font-bold">🔄 {t('off_send_now')}</button>}
        </div>)}
      {failed.length > 0 && (
        <div className="bg-red-100 text-red-900 px-4 py-2 flex flex-wrap items-center justify-center gap-3 text-base font-semibold">
          <span>⚠️ {t('off_failed', { n: failed.length })} {failed.map((f) => f.label).join(', ')}</span>
          <button type="button" onClick={clearFailed} className="rounded-xl border-2 border-red-300 bg-white px-3 min-h-[44px] font-bold">{t('off_ok')}</button>
        </div>)}
    </div>
  );
}

/** A dish's photo when it has one, else its food icon. */
// Cut-out pictures (transparent background) for the Indian starter dishes: public/dishes/<name>.png.
// Matched on the dish name without the "(2 pcs)" part, so "Idli (2 pcs)" and "Idli" both find idli.png.
const DISH_PICTURES = new Set(['butter-chicken', 'butter-naan', 'chicken-biryani', 'chole-bhature', 'dal-makhani',
  'gulab-jamun', 'idli', 'masala-chai', 'masala-dosa', 'medu-vada', 'paneer-butter-masala', 'samosa', 'sweet-lassi',
  'tandoori-roti', 'veg-biryani', 'veg-thali', 'mysore-masala-dosa']);
const pictureSlug = (name) => String(name || '').toLowerCase().split('(')[0].trim()
  .replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');

export function dishPicture(name) {
  const s = pictureSlug(name);
  return DISH_PICTURES.has(s) ? `/dishes/${s}.png` : null;
}

export function dishVisual(d, size = 'w-20 h-20 sm:w-24 sm:h-24') {
  const name = d?.dish_name || d?.name;
  if (d?.photo_url) return <img src={`${BASE_URL}${d.photo_url}`} alt="" loading="lazy" className={`${size} rounded-2xl object-cover`} />;
  const pic = dishPicture(name);
  if (pic) return <img src={pic} alt="" loading="lazy" draggable={false} className={`${size} object-contain drop-shadow-sm`} />;
  return dishIcon(name, d?.category);
}

/** Microphone button: say a number ("twelve", "बारह", "పన్నెండు", "doce" or digits). */
export function SayNumber({ onNumber }) {
  const { t, lang } = useT();
  const [msg, setMsg] = useState('');
  const { supported, listening, error, start } = useVoice(lang, (text, alts) => {
    const n = [text, ...(alts || [])].map(parseSpokenNumber).find((x) => x != null);
    if (n == null) setMsg(t('v_no_number', { text }));
    else { setMsg(''); onNumber(n); }
  });
  if (!supported) return null;
  return (
    <div className="flex flex-wrap items-center gap-3">
      <button type="button" onClick={start} aria-pressed={listening}
        className={`flex items-center gap-2 rounded-2xl border-2 px-4 min-h-[52px] text-lg font-bold ${listening ? 'border-red-500 bg-red-50 text-red-700 animate-pulse' : 'border-stone-200 bg-white text-stone-800'}`}>
        <Mic className="w-6 h-6" aria-hidden /> {listening ? t('v_listening') : t('v_say_number')}
      </button>
      {(msg || error) && <span className="text-base text-stone-600">{msg || (error === 'not-allowed' ? t('v_blocked') : t('v_try_again'))}</span>}
    </div>
  );
}

/** Today's date (YYYY-MM-DD) in the store's own time zone. */
export function storeToday(location) {
  try {
    return new Date().toLocaleDateString('en-CA', { timeZone: location?.timezone || undefined });
  } catch {
    return new Date().toLocaleDateString('en-CA');
  }
}

/** The selected store, with a big picker when the user has more than one. */
export function useKitchenLocation() {
  const loc = useLocations();
  return { ...loc, today: storeToday(loc.location) };
}

export function StorePicker({ locations, locationId, setLocationId }) {
  const { t } = useT();
  if (!locations || locations.length <= 1) return null;
  return (
    <select aria-label={t('choose_location')} value={locationId || ''} onChange={(e) => setLocationId(Number(e.target.value))}
      className="w-full sm:w-auto border-2 border-stone-200 rounded-2xl px-4 min-h-[52px] text-base font-semibold bg-white">
      {locations.map((l) => <option key={l.id} value={l.id}>{l.name}</option>)}
    </select>
  );
}

/** Frame of every Kitchen mode screen: back, big picture + title, listen, then the content. */
export function KitchenScreen({ icon, title, color = 'make', speakText, children, store }) {
  const { t } = useT();
  const c = TASK_COLORS[color];
  return (
    <div className="max-w-5xl mx-auto px-3 sm:px-6 py-4 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Link to="/kitchen" className="inline-flex items-center gap-2 rounded-2xl border-2 border-stone-200 bg-white px-4 min-h-[52px] text-base font-bold text-stone-700 hover:bg-stone-50">
          <ArrowLeft className="w-6 h-6" aria-hidden /> {t('back')}
        </Link>
        {speakText && <ListenButton text={speakText} />}
      </div>
      <div className={`flex items-center gap-4 rounded-3xl border-2 p-4 ${c.soft}`}>
        <span className="text-5xl sm:text-6xl leading-none" aria-hidden>{icon}</span>
        <h1 className={`text-2xl sm:text-3xl font-black ${c.text}`}>{title}</h1>
      </div>
      {store}
      {children}
    </div>
  );
}

/** A big square button with a picture and a short label. */
export function Tile({ icon, label, sub, onClick, selected = false, tone = 'neutral', className = '', disabled = false }) {
  const tones = {
    neutral: selected ? 'border-orange-500 bg-orange-50 ring-4 ring-orange-200' : 'border-stone-200 bg-white hover:border-orange-300',
    good: selected ? 'border-green-600 bg-green-50 ring-4 ring-green-200' : 'border-green-200 bg-white hover:border-green-400',
    bad: selected ? 'border-red-500 bg-red-50 ring-4 ring-red-200' : 'border-stone-200 bg-white hover:border-red-300',
  };
  return (
    <button type="button" onClick={onClick} aria-pressed={selected} disabled={disabled}
      className={`relative flex flex-col items-center justify-center text-center gap-1.5 rounded-3xl border-2 p-3 min-h-[120px] transition ${tones[tone]} disabled:opacity-40 ${className}`}>
      {selected && <CheckCircle2 className="absolute top-2 right-2 w-6 h-6 text-green-600" aria-hidden />}
      <span className="text-4xl sm:text-5xl leading-none" aria-hidden>{icon}</span>
      <span className="text-base sm:text-lg font-bold text-stone-900 leading-tight break-words">{label}</span>
      {sub && <span className="text-sm text-stone-500 leading-tight">{sub}</span>}
    </button>
  );
}

export function TileGrid({ children, cols = 'grid-cols-2 sm:grid-cols-3 lg:grid-cols-4' }) {
  return <div className={`grid ${cols} gap-3`}>{children}</div>;
}

export function Question({ children }) {
  return <h2 className="text-xl sm:text-2xl font-black text-stone-900 pt-2">{children}</h2>;
}

/** Big − number + control, with quick buttons for common amounts. */
export function Stepper({ value, onChange, step = 1, unit, quick = [], min = 0 }) {
  const { t } = useT();
  const n = Number(value) || 0;
  const set = (v) => onChange(Math.max(min, Math.round(v * 100) / 100));
  return (
    <div className="space-y-3">
      <div className="flex items-stretch gap-3">
        <button type="button" onClick={() => set(n - step)} aria-label="−"
          className="flex items-center justify-center rounded-3xl bg-stone-100 hover:bg-stone-200 w-20 sm:w-24 min-h-[88px]">
          <Minus className="w-10 h-10" aria-hidden />
        </button>
        <label className="flex-1 flex flex-col items-center justify-center rounded-3xl border-2 border-stone-200 bg-white px-2">
          <span className="sr-only">{t('enter_number')}</span>
          <input type="number" inputMode="decimal" min={min} step="any" value={value}
            onChange={(e) => onChange(e.target.value === '' ? '' : Number(e.target.value))}
            className="w-full text-center text-5xl font-black tabular-nums bg-transparent focus:outline-none" />
          {unit && <span className="text-lg font-bold text-stone-500 -mt-1 pb-1">{unit}</span>}
        </label>
        <button type="button" onClick={() => set(n + step)} aria-label="+"
          className="flex items-center justify-center rounded-3xl bg-orange-500 hover:bg-orange-600 text-white w-20 sm:w-24 min-h-[88px]">
          <Plus className="w-10 h-10" aria-hidden />
        </button>
      </div>
      <SayNumber onNumber={(v) => onChange(Math.max(min, v))} />
      {quick.length > 0 && (
        <div className="flex flex-wrap gap-2">
          {quick.map((q) => (
            <button key={q} type="button" onClick={() => set(q)}
              className={`rounded-2xl border-2 px-4 min-h-[52px] text-lg font-bold tabular-nums ${n === q ? 'border-orange-500 bg-orange-50' : 'border-stone-200 bg-white'}`}>{q}</button>))}
        </div>)}
    </div>
  );
}

/** Big save button. */
export function SaveButton({ onClick, disabled, busy, children }) {
  const { t } = useT();
  return (
    <button type="button" onClick={onClick} disabled={disabled || busy}
      className="w-full flex items-center justify-center gap-3 rounded-3xl bg-green-600 hover:bg-green-700 disabled:bg-stone-300 text-white text-2xl font-black min-h-[72px] shadow-md">
      <CheckCircle2 className="w-8 h-8" aria-hidden /> {busy ? t('loading') : (children || t('save'))}
    </button>
  );
}

/** Green ✓ or red ✕ result, read aloud when it appears. */
export function Result({ ok, text }) {
  const { say } = useT();
  useEffect(() => { if (text) say(text); }, [text, say]);
  if (!text) return null;
  return (
    <div role="status" className={`flex items-center gap-3 rounded-3xl p-4 text-lg font-bold ${ok ? 'bg-green-100 text-green-900' : 'bg-red-100 text-red-900'}`}>
      {ok ? <CheckCircle2 className="w-10 h-10 flex-shrink-0 text-green-600" aria-hidden /> : <XCircle className="w-10 h-10 flex-shrink-0 text-red-600" aria-hidden />}
      <span>{text}</span>
    </div>
  );
}

export function EmptyNote({ icon = '🙂', text }) {
  return (
    <div className="rounded-3xl border-2 border-dashed border-stone-300 bg-white p-8 text-center">
      <p className="text-5xl mb-2" aria-hidden>{icon}</p>
      <p className="text-lg font-bold text-stone-700">{text}</p>
    </div>
  );
}
