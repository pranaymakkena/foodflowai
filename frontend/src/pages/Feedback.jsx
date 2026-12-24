import React, { useEffect, useState } from 'react';
import FeedbackForm from '../components/FeedbackForm';
import { getAccuracy } from '../api/api';
import QuickTipsBar from '../components/QuickTipsBar';

const LOOP_STEPS = [
  { icon: '🔮', title: 'Predict',  desc: "AI predicts tomorrow's headcount before the meal." },
  { icon: '🍽️', title: 'Serve',   desc: 'Kitchen prepares food based on the recommendation.' },
  { icon: '📝', title: 'Record',  desc: 'After the meal, enter actual count and waste data here.' },
  { icon: '📈', title: 'Improve', desc: 'The model learns from each entry and gets more accurate.' },
];

const WHY_ITEMS = [
  { icon: '🔥', text: 'Reduces food waste → saves direct ingredient costs' },
  { icon: '✅', text: 'Fewer shortages → better diner satisfaction' },
  { icon: '📊', text: 'More data → more accurate future predictions' },
  { icon: '🌱', text: 'Less waste → lower environmental impact' },
];

export default function Feedback() {
  const [accuracy, setAccuracy] = useState(null);

  useEffect(() => {
    getAccuracy().then(r => setAccuracy(r.data)).catch(() => {});
  }, []);

  const tips = [
    { icon: '🔄', title: 'Feed the Loop', desc: 'Each entry helps the AI learn your patterns' },
    { icon: '🎯', title: 'Accurate Counts', desc: 'Real actual count matters more than estimates' },
    { icon: '🗑️', title: 'Log Waste', desc: 'Include prep waste to refine future predictions' },
    { icon: '⏰', title: 'Timely Entry', desc: 'Submit feedback within hours of the meal' },
  ];

  return (
    <div className="space-y-7">

      <QuickTipsBar title="💡 Feedback Tips" tips={tips} />

      {/* Header */}
      <div>
        <span className="inline-flex items-center gap-1.5 bg-sky-100 text-sky-700 text-xs sm:text-[11px] font-bold px-3 py-1 rounded-full border border-sky-200 mb-3">
          🔄 Continuous Learning
        </span>
        <h1 className="text-3xl font-black text-stone-900">
          Feedback &amp; <span className="text-brand-500">Model Improvement</span>
        </h1>
        <p className="text-stone-500 text-base sm:text-sm mt-1 max-w-lg">
          Submit actual consumption figures after each meal. Every entry trains the AI to better understand your kitchen's demand patterns and reduce waste over time.
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 items-start">

        <FeedbackForm />

        <div className="space-y-4">
          {/* Model performance */}
          {accuracy && accuracy.total > 0 && (
            <div className="bg-white rounded-2xl border border-green-200 p-5 shadow-sm">
              <h3 className="font-black text-stone-900 mb-3 text-base sm:text-sm">📈 Current Model Performance</h3>
              <div className="grid grid-cols-2 gap-3">
                <div className="bg-green-50 rounded-xl p-4 text-center border border-green-100">
                  <p className="text-3xl font-black text-green-600">{accuracy.accuracy}%</p>
                  <p className="text-sm sm:text-xs text-stone-500 mt-1 font-semibold">Accuracy</p>
                </div>
                <div className="bg-stone-50 rounded-xl p-4 text-center border border-stone-100">
                  <p className="text-3xl font-black text-stone-900">{accuracy.total}</p>
                  <p className="text-sm sm:text-xs text-stone-500 mt-1 font-semibold">Feedback entries</p>
                </div>
              </div>
            </div>
          )}

          {/* Feedback loop */}
          <div className="bg-white rounded-2xl border border-stone-200 p-5 shadow-sm">
            <h3 className="font-black text-stone-900 mb-4 text-base sm:text-sm flex items-center gap-2">
              🔄 The Feedback Loop
            </h3>
            <div className="space-y-3">
              {LOOP_STEPS.map(({ icon, title, desc }) => (
                <div key={title} className="flex gap-3 items-start">
                  <div className="w-8 h-8 bg-brand-50 border border-brand-100 rounded-xl flex items-center justify-center flex-shrink-0 text-base">
                    {icon}
                  </div>
                  <div>
                    <p className="font-black text-stone-900 text-base sm:text-sm">{title}</p>
                    <p className="text-stone-500 text-sm sm:text-xs mt-0.5">{desc}</p>
                  </div>
                </div>
              ))}
            </div>
          </div>

          {/* Why it matters */}
          <div className="bg-brand-50 rounded-2xl border border-brand-100 p-5">
            <h3 className="font-black text-stone-900 mb-3 text-base sm:text-sm">💡 Why this matters</h3>
            <div className="space-y-2">
              {WHY_ITEMS.map(({ icon, text }) => (
                <div key={text} className="flex items-start gap-2 text-base sm:text-sm text-stone-700">
                  <span className="flex-shrink-0">{icon}</span>
                  <span className="font-semibold">{text}</span>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
