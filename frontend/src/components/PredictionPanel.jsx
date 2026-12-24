import React, { useEffect, useState } from 'react';
import { makePrediction, parseApiError } from '../api/api';
import useLocations, { LocationPicker, NoLocations } from '../hooks/useLocations';
import { getMarket } from '../utils/market';
import FoodQuantityCard from './FoodQuantityCard';
import SalesUploadModal from './SalesUploadModal';

// Today in the browser's own time zone (toISOString() is UTC and can be yesterday in India)
const localToday = () => {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
};

const defaultForm = {
  location_id: null,
  date: localToday(),
  meal_type: 'lunch',
  is_holiday: false,
  has_event: false,
  weather: 'clear',
  menu_item: '',
};

const MEAL_OPTIONS = [
  { value: 'breakfast', icon: '🥞', label: 'Breakfast', time: '7:00-9:30 AM' },
  { value: 'lunch',     icon: '🌞', label: 'Lunch',     time: '12:00-2:30 PM' },
  { value: 'dinner',    icon: '🌙', label: 'Dinner',    time: '7:00-9:30 PM' },
];
const WEATHER_OPTIONS = [
  { value: 'clear',  icon: '☀️',  label: 'Clear' },
  { value: 'cloudy', icon: '⛅', label: 'Cloudy' },
  { value: 'rainy',  icon: '🌧️', label: 'Rainy' },
];

export default function PredictionPanel() {
  const india = getMarket() === 'IN';
  // Predict for one of the signed-in organization's own locations (it used to send location 1 for everyone)
  const { locations, locationId, setLocationId, loading: locLoading } = useLocations();
  const [form, setForm]     = useState(defaultForm);
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError]   = useState('');
  const [showUpload, setShowUpload] = useState(false);

  const set = (key, value) => setForm(f => ({ ...f, [key]: value }));
  useEffect(() => { setForm(f => ({ ...f, location_id: locationId })); }, [locationId]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);
    setError('');
    setResult(null);
    try {
      const payload = { ...form };
      if (!payload.menu_item) delete payload.menu_item;
      const res = await makePrediction(payload);
      // Normalise field names: backend returns prediction_date, frontend uses meal_type directly
      const data = res.data;
      if (data.predicted_count == null) {
        // No model trained on this restaurant's own data yet: show what is missing, not a number
        setResult({ none: true, note: data.note, holiday_name: data.holiday_name ?? null });
        return;
      }
      setResult({
        meal_type: data.meal_type ?? form.meal_type,
        predicted_count: data.predicted_count,
        main_lbs: data.main_lbs ?? 0,
        side_lbs: data.side_lbs ?? 0,
        starch_lbs: data.starch_lbs ?? 0,
        confidence_score: data.confidence_score ?? 0,
        model_source: data.model_source ?? 'real',
        holiday_name: data.holiday_name ?? null,
      });
    } catch (err) {
      setError(parseApiError(err, 'Prediction failed. Please try again.'));
    } finally {
      setLoading(false);
    }
  };

  if (!locLoading && locations.length === 0) return <NoLocations />;

  return (
    <div className="grid grid-cols-1 md:grid-cols-2 gap-4 sm:gap-6 items-start">

      {showUpload && (
        <SalesUploadModal
          onClose={() => setShowUpload(false)}
          onSuccess={() => setShowUpload(false)}
        />
      )}

      {/* Form */}
      <div className="bg-white rounded-2xl border border-stone-200 p-4 sm:p-6 shadow-sm w-full overflow-hidden">
        <div className="flex items-center justify-between mb-5">
          <div className="flex items-center gap-2">
            <span className="text-2xl">🤖</span>
            <h2 className="text-lg font-black text-stone-900">Get Demand Prediction</h2>
          </div>
          <button
            type="button"
            onClick={() => setShowUpload(true)}
            className="flex items-center gap-1.5 text-xs font-bold text-brand-600 bg-brand-50 hover:bg-brand-100 border border-brand-200 px-3 py-1.5 rounded-lg transition-colors flex-shrink-0"
          >
            📂 Upload Sales Data
          </button>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4 sm:space-y-5 overflow-x-hidden">
          {locations.length > 1 && (
            <div>
              <label className="block text-[11px] font-black uppercase tracking-widest text-stone-400 mb-1.5">Location</label>
              <LocationPicker locations={locations} locationId={locationId} setLocationId={setLocationId} />
            </div>
          )}
          {/* Date */}
          <div className="w-full min-w-0">
            <label className="block text-[11px] font-black uppercase tracking-widest text-stone-400 mb-1.5">
              Date
            </label>
            <div className="relative w-full">
              <input
                type="date"
                value={form.date}
                onChange={e => set('date', e.target.value)}
                className="w-full border border-stone-200 rounded-xl px-3 sm:px-4 py-2.5 text-stone-900 font-semibold bg-white focus:outline-none focus:border-brand-500 focus:ring-2 focus:ring-brand-100 text-sm"
                style={{ maxWidth: '100%', WebkitAppearance: 'none', MozAppearance: 'none' }}
                required
              />
            </div>
          </div>

          {/* Meal Type */}
          <div>
            <label className="block text-[11px] font-black uppercase tracking-widest text-stone-400 mb-1.5">
              Meal Type
            </label>
            <div className="grid grid-cols-3 gap-2">
              {MEAL_OPTIONS.map(m => (
                <button
                  key={m.value}
                  type="button"
                  onClick={() => set('meal_type', m.value)}
                  className={`flex flex-col items-center gap-0.5 py-2 sm:py-3 px-2 sm:px-2 rounded-xl border text-[10px] sm:text-sm font-bold transition-all ${
                    form.meal_type === m.value
                      ? 'bg-brand-50 border-brand-400 text-brand-600 shadow-sm'
                      : 'border-stone-200 text-stone-600 hover:border-stone-300 hover:bg-stone-50'
                  }`}
                >
                  <span className="text-lg sm:text-xl">{m.icon}</span>
                  <span className="leading-tight">{m.label}</span>
                  <span className="text-[8px] sm:text-[10px] font-medium text-stone-400 leading-tight">{m.time}</span>
                </button>
              ))}
            </div>
          </div>

          {/* Weather */}
          <div>
            <label className="block text-[11px] font-black uppercase tracking-widest text-stone-400 mb-1.5">
              Weather
            </label>
            <div className="flex gap-1.5 sm:gap-2">
              {WEATHER_OPTIONS.map(w => (
                <button
                  key={w.value}
                  type="button"
                  onClick={() => set('weather', w.value)}
                  className={`flex items-center gap-1 px-2 sm:px-4 py-2 rounded-full border text-[11px] sm:text-sm font-semibold transition-all flex-1 sm:flex-initial justify-center sm:justify-start ${
                    form.weather === w.value
                      ? 'bg-brand-50 border-brand-400 text-brand-600'
                      : 'border-stone-200 text-stone-600 hover:bg-stone-50'
                  }`}
                >
                  <span className="text-base">{w.icon}</span>
                  <span className="hidden sm:inline">{w.label}</span>
                </button>
              ))}
            </div>
          </div>

          {/* Special Conditions */}
          <div>
            <label className="block text-[11px] font-black uppercase tracking-widest text-stone-400 mb-1.5">
              Special Conditions
            </label>
            <div className="flex flex-wrap gap-x-4 gap-y-2">
              {[
                { key: 'is_holiday', icon: '🏛️', label: india ? 'Festival / holiday' : 'Public Holiday' },
                { key: 'has_event',  icon: '🎭', label: india ? 'Local event' : 'Campus Event' },
              ].map(({ key, icon, label }) => (
                <label key={key} className="flex items-center gap-2 cursor-pointer select-none">
                  <input
                    type="checkbox"
                    checked={form[key]}
                    onChange={e => set(key, e.target.checked)}
                    className="w-4 h-4 rounded border-stone-300 accent-brand-500"
                  />
                  <span className="text-sm font-semibold text-stone-700">{icon} {label}</span>
                </label>
              ))}
            </div>
          </div>

          {/* Menu item */}
          <div>
            <label className="block text-[11px] font-black uppercase tracking-widest text-stone-400 mb-1.5">
              Menu Item <span className="text-stone-300 normal-case font-medium">(optional)</span>
            </label>
            <input
              type="text"
              value={form.menu_item}
              onChange={e => set('menu_item', e.target.value)}
              placeholder={india ? 'e.g. Chicken Biryani, Masala Dosa, Thali' : 'e.g. Burritos, Pasta, Grilled Chicken'}
              className="w-full border border-stone-200 rounded-xl px-4 py-2.5 text-stone-900 bg-white placeholder-stone-300 focus:outline-none focus:border-brand-500 focus:ring-2 focus:ring-brand-100 text-sm font-semibold"
            />
          </div>

          {error && (
            <p className="text-red-600 text-sm bg-red-50 rounded-xl px-4 py-3 border border-red-100">
              ⚠️ {error}
            </p>
          )}

          <button
            type="submit"
            disabled={loading || !form.location_id}
            className="w-full bg-brand-500 hover:bg-brand-600 disabled:opacity-50 disabled:cursor-not-allowed text-white font-black py-3 rounded-xl transition-colors text-base shadow-sm"
          >
            {loading ? '⏳ Predicting…' : '🚀 Predict Demand'}
          </button>
        </form>
      </div>

      {/* Result */}
      <div>
        {result ? (
          <>
            {result.holiday_name && (
              <p className="mb-3 text-sm font-semibold text-amber-800 bg-amber-50 border border-amber-200 rounded-xl px-4 py-2.5">
                {india ? '🪔' : '📅'} {result.holiday_name}: counted as a holiday in this prediction.
              </p>
            )}
            {result.none ? (
              <div className="bg-white rounded-2xl border border-stone-200 p-6 sm:p-8 text-center space-y-3">
                <span className="text-5xl block">📒</span>
                <p className="font-black text-stone-900 text-lg">No prediction yet</p>
                <p className="text-sm text-stone-600">{result.note}</p>
                <p className="text-xs text-stone-400">Item-level forecasts from imported sales are on the Forecast page.</p>
              </div>
            ) : (
              <FoodQuantityCard prediction={result} menuItem={form.menu_item} />
            )}
          </>
        ) : (
          <div className="bg-white rounded-2xl border border-dashed border-stone-300 p-8 flex flex-col items-center justify-center text-center gap-3 min-h-64">
            <span className="text-5xl text-stone-200">🤖</span>
            <p className="text-stone-500 text-base font-semibold">
              Fill in the form and click <span className="text-stone-800 font-bold">Predict Demand</span> to see AI-powered preparation recommendations.
            </p>
            <p className="text-xs text-stone-300">XGBoost model · lag features · rolling averages</p>
          </div>
        )}
      </div>
    </div>
  );
}
