import React, { useState } from 'react';
import PredictionPanel from '../components/PredictionPanel';
import QuickTipsBar from '../components/QuickTipsBar';
import { api } from '../api/api';
import { weightUnit } from '../utils/market';

export default function Predictions() {
  const [retraining, setRetraining] = useState(false);
  const [retrainResult, setRetrainResult] = useState(null);

  const handleRetrain = async () => {
    setRetraining(true);
    setRetrainResult(null);
    try {
      const res = await api.post('/predictions/retrain');
      setRetrainResult(res.data);
    } catch (err) {
      setRetrainResult({ status: 'error', reason: err.response?.data?.detail || 'Retrain failed.' });
    } finally {
      setRetraining(false);
    }
  };

  const tips = [
    { icon: '📅', title: 'Day Matters', desc: 'Demand varies by day of week - Sundays differ from Mondays' },
    { icon: '🌦️', title: 'Weather Impact', desc: 'Rain/snow affects customer foot traffic patterns' },
    { icon: '📊', title: 'More Data Better', desc: 'Upload past week sales for more accurate predictions' },
    { icon: '🔄', title: 'Retrain Often', desc: 'Use button above when you have new meal data' },
  ];

  return (
    <div className="space-y-7">
      <QuickTipsBar title="💡 Prediction Tips" tips={tips} />

      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-4">
        <div>
          <span className="inline-flex items-center gap-1.5 bg-stone-100 text-stone-600 text-xs sm:text-[11px] font-bold px-3 py-1 rounded-full border border-stone-200 mb-3">
            Trained on your own meal logs (needs 10 to start)
          </span>
          <h1 className="text-3xl font-black text-stone-900">
            Demand <span className="text-brand-500">Prediction</span>
          </h1>
          <p className="text-stone-500 text-base sm:text-sm mt-1 max-w-xl">
            Get AI-powered food quantity recommendations for any meal and date. The model
            accounts for day patterns, weather, holidays, and your historical demand data.
          </p>
        </div>
        <button
          onClick={handleRetrain}
          disabled={retraining}
          className="flex-shrink-0 bg-stone-800 hover:bg-stone-900 disabled:opacity-50 text-white font-bold px-4 py-2.5 rounded-xl text-base sm:text-sm transition-colors flex items-center gap-2"
        >
          {retraining ? '⏳ Retraining…' : '🔄 Retrain Model'}
        </button>
      </div>

      {/* Retrain result */}
      {retrainResult && (
        <div className={`rounded-2xl px-5 py-4 border text-base sm:text-sm font-semibold ${
          retrainResult.status === 'ok'
            ? 'bg-green-50 border-green-200 text-green-700'
            : retrainResult.status === 'skipped'
            ? 'bg-yellow-50 border-yellow-200 text-yellow-700'
            : 'bg-red-50 border-red-200 text-red-700'
        }`}>
          {retrainResult.status === 'ok'
            ? `✅ Model retrained on ${retrainResult.records_used} records — MAE: ±${retrainResult.mae} diners`
            : retrainResult.status === 'skipped'
            ? `⚠️ ${retrainResult.reason}`
            : `❌ ${retrainResult.reason}`}
        </div>
      )}

      <PredictionPanel />

      {/* How it works */}
      <div className="bg-white rounded-2xl border border-stone-200 p-6 shadow-sm">
        <h3 className="font-black text-stone-900 mb-4 text-base sm:text-sm">🧠 How the model works</h3>
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
          <div className="bg-stone-50 rounded-xl p-4 border border-stone-100">
            <p className="text-brand-500 font-black mb-1 text-base sm:text-sm">1. Input factors</p>
            <p className="text-stone-600 text-base sm:text-sm">Day of week, meal type, weather, holidays, events, and your last 7 days of actual demand are fed in.</p>
          </div>
          <div className="bg-stone-50 rounded-xl p-4 border border-stone-100">
            <p className="text-brand-500 font-black mb-1 text-base sm:text-sm">2. XGBoost model</p>
            <p className="text-stone-600 text-base sm:text-sm">Trained on your real meal logs with lag & rolling-average features. Retrain anytime with the button above.</p>
          </div>
          <div className="bg-stone-50 rounded-xl p-4 border border-stone-100">
            <p className="text-brand-500 font-black mb-1 text-base sm:text-sm">3. Quantity conversion</p>
            <p className="text-stone-600 text-base sm:text-sm">Predicted headcount is converted to food quantities in {weightUnit() === 'kg' ? 'kg' : 'lbs'} using per-person serving ratios.</p>
          </div>
        </div>
      </div>
    </div>
  );
}
