import React, { useState, useEffect } from 'react';
import { fmtDateLocal } from '../utils/market';
import { getMeals, submitFeedback, parseApiError } from '../api/api';

const FIELDS = [
  { key: 'actual_count',     icon: '👥', label: 'Actual Diner Count',          placeholder: '370',  step: '1',   unit: 'people', required: true },
  { key: 'main_wasted_lb',  icon: '🥩', label: 'Main Dish Wasted',            placeholder: '3.5',  step: '0.1', unit: 'lbs' },
  { key: 'side_wasted_lb',   icon: '🥦', label: 'Sides / Vegetables Wasted',  placeholder: '1.2',  step: '0.1', unit: 'lbs' },
  { key: 'starch_wasted_lb', icon: '🍞', label: 'Bread / Starches Wasted',     placeholder: '2.5',  step: '0.1', unit: 'lbs' },
];

export default function FeedbackForm() {
  const [meals, setMeals]           = useState([]);
  const [selectedId, setSelectedId] = useState('');
  const [form, setForm]             = useState({ actual_count: '', main_wasted_lb: '', side_wasted_lb: '', starch_wasted_lb: '' });
  const [submitted, setSubmitted]   = useState(false);
  const [error, setError]           = useState('');

  useEffect(() => {
    getMeals(30).then(r => setMeals(r.data)).catch(() => {});
  }, []);

  const set = (key, val) => setForm(f => ({ ...f, [key]: val }));

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    if (!selectedId) { setError('Please select a meal log first.'); return; }
    try {
      // Backend stores waste in lbs – send US categories as is
      await submitFeedback({
        meal_log_id: parseInt(selectedId, 10),
        actual_count: parseInt(form.actual_count, 10),
        main_wasted_lbs: parseFloat((parseFloat(form.main_wasted_lb) || 0).toFixed(3)),
        side_wasted_lbs: parseFloat((parseFloat(form.side_wasted_lb) || 0).toFixed(3)),
        starch_wasted_lbs: parseFloat((parseFloat(form.starch_wasted_lb) || 0).toFixed(3)),
      });
      setSubmitted(true);
      setForm({ actual_count: '', main_wasted_lb: '', side_wasted_lb: '', starch_wasted_lb: '' });
      setSelectedId('');
      setTimeout(() => setSubmitted(false), 4000);
    } catch (err) {
      setError(parseApiError(err, 'Submission failed. Try again.'));
    }
  };

  return (
    <div className="bg-white rounded-2xl border border-stone-200 p-6 shadow-sm">
      <div className="flex items-center gap-2 mb-5">
        <div className="w-8 h-8 bg-brand-50 border border-brand-100 rounded-xl flex items-center justify-center text-base">🤖</div>
        <div>
          <h2 className="font-black text-stone-900 text-sm">Submit Actual Consumption</h2>
          <p className="text-xs text-stone-400 font-semibold">Log real data to improve AI accuracy</p>
        </div>
      </div>

      <form onSubmit={handleSubmit} className="space-y-4">

        {/* Meal selector */}
        <div>
          <label className="block text-[11px] font-black uppercase tracking-widest text-stone-400 mb-1.5">
            Select Meal Log
          </label>
          <select
            value={selectedId}
            onChange={e => setSelectedId(e.target.value)}
            className="w-full border border-stone-200 rounded-xl px-4 py-2.5 text-stone-800 bg-white font-semibold text-sm placeholder-stone-500 focus:outline-none focus:border-brand-500 focus:ring-2 focus:ring-brand-100"
            required
          >
            <option value="">- Select a meal record -</option>
            {meals.map(m => (
              <option key={m.id} value={m.id}>
                {fmtDateLocal(m.date)} · {m.meal_type.charAt(0).toUpperCase() + m.meal_type.slice(1)} (ID: {m.id})
              </option>
            ))}
          </select>
        </div>

        {/* Numeric fields */}
        {FIELDS.map(({ key, icon, label, placeholder, step, unit, required }) => (
          <div key={key}>
            <label className="block text-[11px] font-black uppercase tracking-widest text-stone-400 mb-1.5">
              {label}
            </label>
            <div className="relative flex items-center">
              <span className="absolute left-4 text-base pointer-events-none">{icon}</span>
              <input
                type="number"
                step={step}
                min="0"
                value={form[key]}
                onChange={e => set(key, e.target.value)}
                placeholder={placeholder}
                required={required}
                className="w-full border border-stone-200 rounded-xl pl-10 pr-16 py-2.5 text-stone-800 bg-white font-semibold text-sm placeholder-stone-500 focus:outline-none focus:border-brand-500 focus:ring-2 focus:ring-brand-100"
              />
              <span className="absolute right-4 text-xs text-stone-400 font-bold pointer-events-none">{unit}</span>
            </div>
          </div>
        ))}

        {error && (
          <p className="text-red-600 text-sm bg-red-50 rounded-xl px-4 py-3 border border-red-100 font-semibold">
            ⚠️ {error}
          </p>
        )}
        {submitted && (
          <p className="text-green-700 text-sm bg-green-50 rounded-xl px-4 py-3 border border-green-200 font-semibold">
            ✅ Feedback submitted! The model will use this data to improve.
          </p>
        )}

        <button
          type="submit"
          className="w-full bg-brand-500 hover:bg-brand-600 text-white font-black py-3 rounded-xl transition-colors text-sm shadow-sm"
        >
          Submit Feedback
        </button>
      </form>

      <p className="text-xs text-stone-400 mt-4 font-semibold">
        Every feedback entry helps the AI learn and reduce future waste.
      </p>
    </div>
  );
}
