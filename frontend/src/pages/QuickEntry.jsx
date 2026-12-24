import React, { useState, useEffect } from 'react';
import { api, parseApiError } from '../api/api';
import QuickTipsBar from '../components/QuickTipsBar';
import { formatWeight } from '../utils/market';

const MEAL_OPTS    = [{ v:'breakfast',icon:'🥞',l:'Breakfast' }, { v:'lunch',icon:'🌞',l:'Lunch' }, { v:'dinner',icon:'🌙',l:'Dinner' }];
const WEATHER_OPTS = [{ v:'clear',icon:'☀️',l:'Clear' }, { v:'cloudy',icon:'⛅',l:'Cloudy' }, { v:'rainy',icon:'🌧️',l:'Rainy' }];

const getDishEmoji = (name = '', category = '') => {
  const n = (name || '').toLowerCase();
  const c = (category || '').toLowerCase();
  if (n.includes('burrito') || n.includes('wrap')) return '🌯';
  if (n.includes('taco') || n.includes('quesadilla') || n.includes('fajita')) return '🌮';
  if (n.includes('pizza')) return '🍕';
  if (n.includes('burger') || n.includes('slider')) return '🍔';
  if (n.includes('steak') || n.includes('beef') || n.includes('ribeye') || n.includes('brisket')) return '🥩';
  if (n.includes('chicken') || n.includes('wings') || n.includes('poultry') || n.includes('turkey')) return '🍗';
  if (n.includes('fries') || n.includes('potato') || n.includes('chips')) return '🍟';
  if (n.includes('pasta') || n.includes('spaghetti') || n.includes('noodle') || n.includes('alfredo') || n.includes('lasagna')) return '🍝';
  if (n.includes('salad') || n.includes('caesar')) return '🥗';
  if (n.includes('soup') || n.includes('chili') || n.includes('ramen') || n.includes('chowder')) return '🍲';
  if (n.includes('sandwich') || n.includes('sub') || n.includes('panini')) return '🥪';
  if (n.includes('curry') || n.includes('masala') || n.includes('dal') || n.includes('paneer') || n.includes('thali')) return '🍛';
  if (n.includes('naan') || n.includes('roti') || n.includes('paratha') || n.includes('dosa') || n.includes('bhature')) return '🫓';
  if (n.includes('chai') || n.includes('lassi')) return '☕';
  if (n.includes('samosa') || n.includes('vada') || n.includes('idli')) return '🥟';
  if (n.includes('jamun') || n.includes('halwa') || n.includes('kheer')) return '🍮';
  if (n.includes('rice') || n.includes('biryani') || n.includes('bowl')) return '🍚';
  if (n.includes('fish') || n.includes('salmon') || n.includes('shrimp') || n.includes('seafood')) return '🍤';
  if (n.includes('pancake') || n.includes('waffle')) return '🥞';
  if (n.includes('egg') || n.includes('omelette')) return '🍳';
  if (n.includes('dessert') || n.includes('cake') || n.includes('cookie') || n.includes('pie')) return '🍰';
  if (n.includes('coffee') || n.includes('latte')) return '☕';
  if (n.includes('drink') || n.includes('juice') || n.includes('smoothie')) return '🥤';
  if (c === 'beverage' || c === 'drink') return '🥤';
  if (c === 'dessert') return '🍰';
  if (c === 'side' || c === 'appetizer') return '🍟';
  if (c === 'salad') return '🥗';
  return '🍽️';
};

export default function QuickEntry() {
  const [locations, setLocations] = useState([]);
  const [location,  setLocation]  = useState(null);
  const [menuItems, setMenuItems] = useState([]);
  const [loading,   setLoading]   = useState(false);
  const [result,    setResult]    = useState(null);
  const [error,     setError]     = useState('');
  const orgId = localStorage.getItem('organization_id');

  const tips = [
    { icon: '⚡', title: 'Quick Input', desc: 'Log meal data in under 60 seconds' },
    { icon: '🔮', title: 'AI Prediction', desc: 'Get tomorrow\'s prep plan instantly' },
    { icon: '🎯', title: 'Accurate Counts', desc: 'Expected vs Actual helps refine future forecasts' },
    { icon: '📱', title: 'Daily Habit', desc: 'Use this right after each service ends' },
  ];

  const [formData, setFormData] = useState({
    meal: 'lunch', expected_customers: '', actual_customers: '',
    special_event: 'none', weather: 'clear', menu_item: '',
  });

  useEffect(() => {
    api.get(`/organizations/${orgId}/locations`)
      .then(r => { if (r.data.length) { setLocations(r.data); setLocation(r.data[0].id); } })
      .catch(() => {});
  }, [orgId]);

  useEffect(() => {
    if (!location) return;
    api.get(`/menu/${location}`)
      .then(r => {
        const items = [];
        (r.data || []).forEach(m => {
          (m.items || []).forEach(it => {
            if (it && it.dish_name) items.push(it);
          });
        });
        setMenuItems(items);
      })
      .catch(() => {});
  }, [location]);

  const set = (k, v) => setFormData(p => ({ ...p, [k]: v }));

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    
    const exp = parseInt(formData.expected_customers, 10);
    const act = parseInt(formData.actual_customers, 10);
    if (isNaN(exp) || exp < 0) {
      setError('Please enter a valid expected customer count.');
      return;
    }
    if (isNaN(act) || act < 0) {
      setError('Please enter a valid actual customer count.');
      return;
    }

    setLoading(true);
    try {
      const payload = {
        meal: formData.meal,
        expected_customers: exp,
        actual_customers: act,
        special_event: formData.special_event,
        weather: formData.weather,
      };
      if (location) {
        payload.location_id = parseInt(location, 10);
      }
      if (formData.menu_item) {
        payload.menu_item = formData.menu_item;
      }
      const res = await api.post('/quick-entry/', payload);
      setResult(res.data);
      setFormData(prev => ({
        ...prev,
        expected_customers: '',
        actual_customers: '',
        special_event: 'none',
        weather: 'clear',
      }));
    } catch (err) {
      console.error('[QuickEntry] Submit error:', err);
      setError(parseApiError(err, 'Failed to submit entry. Please verify inputs.'));
    } finally {
      setLoading(false);
    }
  };

  const inputCls = "w-full border border-stone-200 rounded-xl px-4 py-2.5 text-stone-900 font-semibold text-sm bg-white focus:outline-none focus:border-brand-500 focus:ring-2 focus:ring-brand-100";

  // Tomorrow's prep comes from the store's own forecast on the server. Nothing is estimated here.
  const prepList = result?.preparation_items || [];
  return (
    <div className="max-w-2xl mx-auto w-full space-y-7 px-1 sm:px-0">


      <QuickTipsBar title="💡 Quick Entry Tips" tips={tips} narrow />

      {/* Header */}
      <div>
        <h1 className="text-3xl font-black text-stone-900">
          Quick <span className="text-brand-500">Daily Entry</span>
        </h1>
        <p className="text-stone-500 text-sm mt-1">Log today's meal data and get tomorrow's prep plan in seconds</p>
      </div>

      {/* Result card */}
      {result && (
        <div className="bg-white rounded-2xl border border-green-200 p-6 shadow-sm">
          <div className="text-center mb-5">
            <span className="text-4xl block mb-2">✅</span>
            <h2 className="text-xl font-black text-stone-900">Entry Recorded!</h2>
          </div>
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 mb-5">
            {[
              { l: 'Expected',   v: result.expected_customers },
              { l: 'Actual',     v: result.actual_customers },
              { l: 'AI Prediction', v: result.predicted_count ?? '—' },
              { l: 'Confidence', v: result.confidence == null ? '—' : `${(result.confidence * 100).toFixed(0)}%` },
            ].map(({ l, v }) => (
              <div key={l} className="bg-stone-50 rounded-xl p-4 text-center border border-stone-100">
                <p className="text-[11px] font-black uppercase tracking-widest text-stone-400 mb-1">{l}</p>
                <p className="text-2xl font-black text-stone-900">{v}</p>
              </div>
            ))}
          </div>
          {result.prediction_note && <p className="-mt-2 mb-5 text-xs text-stone-500 text-center">{result.prediction_note}</p>}

          {prepList.length > 0 && (
            <div className="bg-brand-50 rounded-xl border border-brand-100 p-4 mb-4">
              <div className="flex items-center justify-between mb-3">
                <p className="text-sm font-black text-stone-700">🍳 Tomorrow's Preparation</p>
                <span className="text-[11px] font-bold text-brand-700 bg-brand-100/70 px-2.5 py-0.5 rounded-full">From your forecast</span>
              </div>
              <div className="space-y-2">
                {prepList.map((item) => (
                  <div key={item.name} className="flex justify-between items-center text-sm py-1.5 border-b border-brand-100/60 last:border-0">
                    <span className="font-semibold text-stone-800 flex items-center gap-2">
                      <span className="text-base">{item.icon || getDishEmoji(item.name, item.category)}</span>
                      <span>{item.name}</span>
                    </span>
                    <span className="font-black text-stone-900 text-right">
                      {item.servings} servings
                      {item.quantity_lbs != null && <span className="block text-xs font-semibold text-stone-400">{formatWeight(item.quantity_lbs)}</span>}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          )}
          {prepList.length === 0 && result.prep_note && (
            <div className="bg-stone-50 rounded-xl border border-stone-200 p-4 mb-4 text-sm text-stone-600">
              <p className="font-black text-stone-700 mb-1">🍳 Tomorrow's Preparation</p>
              <p>{result.prep_note}</p>
            </div>
          )}

          <div className={`p-3 rounded-xl text-center text-sm font-bold ${
            result.message?.includes('accurate') ? 'bg-green-50 text-green-700 border border-green-200' :
            result.message?.includes('More') ? 'bg-sky-50 text-sky-700 border border-sky-200' :
            'bg-yellow-50 text-yellow-700 border border-yellow-200'
          }`}>
            {result.message}
          </div>

          <button onClick={() => setResult(null)}
            className="w-full mt-4 bg-brand-500 hover:bg-brand-600 text-white font-black py-3 rounded-xl text-sm transition-colors">
            Enter Another Meal
          </button>
        </div>
      )}

      {/* Entry form */}
      {!result && (
        <div className="bg-white rounded-2xl border border-stone-200 shadow-sm p-6">
          <form onSubmit={handleSubmit} className="space-y-5">

            {/* Location */}
            {locations.length > 0 && (
              <div>
                <label className="block text-[11px] font-black uppercase tracking-widest text-stone-400 mb-1.5">Location</label>
                <select value={location || ''} onChange={e => setLocation(parseInt(e.target.value))} className={inputCls}>
                  {locations.map(l => <option key={l.id} value={l.id}>{l.name}</option>)}
                </select>
              </div>
            )}

            {/* Meal type */}
            <div>
              <label className="block text-[11px] font-black uppercase tracking-widest text-stone-400 mb-1.5">Meal</label>
              <div className="grid grid-cols-3 gap-2">
                {MEAL_OPTS.map(m => (
                  <button key={m.v} type="button" onClick={() => set('meal', m.v)}
                    className={`flex items-center justify-center gap-2 py-2.5 px-3 rounded-xl border text-sm font-bold transition-all ${
                      formData.meal === m.v ? 'bg-brand-50 border-brand-400 text-brand-600' : 'border-stone-200 text-stone-600 hover:bg-stone-50'
                    }`}>
                    {m.icon} {m.l}
                  </button>
                ))}
              </div>
            </div>

            {/* Menu Item (User's Dishes) */}
            {menuItems.length > 0 && (
              <div>
                <label className="block text-[11px] font-black uppercase tracking-widest text-stone-400 mb-1.5">
                  Menu Item <span className="text-stone-300 normal-case font-medium">(optional)</span>
                </label>
                <select
                  value={formData.menu_item}
                  onChange={e => set('menu_item', e.target.value)}
                  className={inputCls}
                >
                  <option value="">All Menu Items ({menuItems.length} active dishes)</option>
                  {menuItems.map(it => (
                    <option key={it.id || it.dish_name} value={it.dish_name}>
                      {getDishEmoji(it.dish_name, it.category)} {it.dish_name} {it.category ? `(${it.category})` : ''}
                    </option>
                  ))}
                </select>
              </div>
            )}

            {/* Weather */}
            <div>
              <label className="block text-[11px] font-black uppercase tracking-widest text-stone-400 mb-1.5">Weather</label>
              <div className="flex gap-2">
                {WEATHER_OPTS.map(w => (
                  <button key={w.v} type="button" onClick={() => set('weather', w.v)}
                    className={`flex items-center gap-1.5 px-4 py-2 rounded-full border text-sm font-semibold transition-all ${
                      formData.weather === w.v ? 'bg-brand-50 border-brand-400 text-brand-600' : 'border-stone-200 text-stone-600 hover:bg-stone-50'
                    }`}>
                    {w.icon} {w.l}
                  </button>
                ))}
              </div>
            </div>

            {/* Customer counts */}
            <div className="grid grid-cols-2 gap-3 sm:gap-4 bg-brand-50 border border-brand-100 rounded-2xl p-4 sm:p-5 [&>div]:min-w-0">
              <div>
                <label className="block text-[11px] font-black uppercase tracking-widest text-stone-400 mb-1.5">Expected Customers</label>
                <input type="number" value={formData.expected_customers} onChange={e => set('expected_customers', e.target.value)}
                  required placeholder="450" className="w-full border border-brand-200 rounded-xl px-4 py-3 text-2xl font-black text-center text-stone-900 bg-white focus:outline-none focus:border-brand-500" />
              </div>
              <div>
                <label className="block text-[11px] font-black uppercase tracking-widest text-stone-400 mb-1.5">Actual Customers</label>
                <input type="number" value={formData.actual_customers} onChange={e => set('actual_customers', e.target.value)}
                  required placeholder="460" className="w-full border border-brand-200 rounded-xl px-4 py-3 text-2xl font-black text-center text-stone-900 bg-white focus:outline-none focus:border-brand-500" />
              </div>
            </div>

            {error && (
              <p className="text-red-600 text-sm bg-red-50 rounded-xl px-4 py-3 border border-red-100 font-semibold">⚠️ {error}</p>
            )}

            <button type="submit" disabled={loading}
              className="w-full bg-brand-500 hover:bg-brand-600 disabled:opacity-50 text-white font-black py-3.5 rounded-xl text-sm transition-colors shadow-sm">
              {loading ? 'Processing…' : '✓ Submit & Get Tomorrow\'s Prep Plan'}
            </button>
            <p className="text-center text-xs text-stone-400 font-semibold">⏱️ Takes less than 60 seconds</p>
          </form>
        </div>
      )}
    </div>
  );
}
