import React from 'react';
import { fromLbs, getMarket, weightUnit } from '../utils/market';

const MEAL_ICONS = { breakfast: '🥞', lunch: '🌞', dinner: '🌙' };

const getDishEmoji = (name = '') => {
  const n = (name || '').toLowerCase();
  if (n.includes('burrito') || n.includes('wrap')) return '🌯';
  if (n.includes('taco') || n.includes('quesadilla') || n.includes('fajita')) return '🌮';
  if (n.includes('pizza')) return '🍕';
  if (n.includes('burger') || n.includes('slider')) return '🍔';
  if (n.includes('steak') || n.includes('beef') || n.includes('ribeye')) return '🥩';
  if (n.includes('chicken') || n.includes('wings') || n.includes('poultry')) return '🍗';
  if (n.includes('fries') || n.includes('potato') || n.includes('chips')) return '🍟';
  if (n.includes('pasta') || n.includes('spaghetti') || n.includes('noodle')) return '🍝';
  if (n.includes('salad') || n.includes('caesar')) return '🥗';
  if (n.includes('soup') || n.includes('chili') || n.includes('ramen')) return '🍲';
  if (n.includes('sandwich') || n.includes('sub')) return '🥪';
  if (n.includes('rice') || n.includes('biryani') || n.includes('bowl')) return '🍚';
  if (n.includes('fish') || n.includes('salmon') || n.includes('shrimp')) return '🍤';
  if (n.includes('pancake') || n.includes('waffle')) return '🥞';
  if (n.includes('egg') || n.includes('omelette')) return '🍳';
  return '🍽️';
};

export default function FoodQuantityCard({ prediction, menuItem }) {
  if (!prediction) return null;
  const { meal_type, predicted_count, main_lbs, side_lbs, starch_lbs, confidence_score, model_source } = prediction;
  const confPct = Math.round((confidence_score ?? 0) * 100);
  const isSynthetic = model_source === 'synthetic';

  const mainName = menuItem || prediction.menu_item || 'Main Entrees';
  const mainIcon = getDishEmoji(mainName);

  // Backend returns US food-prep quantities (all in lbs). Fall back to a rough
  // lunch-scale estimate if the model returned zeroes.
  const mainVal = fromLbs(main_lbs > 0 ? main_lbs : predicted_count * 0.55).toFixed(1);
  const sideVal = fromLbs(side_lbs > 0 ? side_lbs : predicted_count * 0.26).toFixed(1);
  const starchVal = fromLbs(starch_lbs > 0 ? starch_lbs : predicted_count * 0.15).toFixed(1);

  const items = [
    parseFloat(mainVal) > 0   && { icon: mainIcon, label: mainName,             value: `${mainVal} ${weightUnit()}` },
    parseFloat(sideVal) > 0   && { icon: '🥗',      label: 'Side Dishes',        value: `${sideVal} ${weightUnit()}` },
    parseFloat(starchVal) > 0 && { icon: '🥖',      label: 'Bread / Starches',   value: `${starchVal} ${weightUnit()}` },
  ].filter(Boolean);

  return (
    <div className="bg-white rounded-2xl border border-stone-200 p-6 shadow-sm">
      <div className="flex items-center justify-between mb-5">
        <h3 className="text-lg font-black text-stone-900 capitalize flex items-center gap-2">
          <span className="text-2xl">{MEAL_ICONS[meal_type] ?? '🍽️'}</span>
          {meal_type}
        </h3>
        {confPct > 0 && (
          <span className={`text-xs px-2.5 py-1 rounded-full font-bold ${
            confPct >= 80
              ? 'bg-green-100 text-green-700 border border-green-200'
              : confPct >= 65
              ? 'bg-yellow-100 text-yellow-700 border border-yellow-200'
              : 'bg-orange-100 text-orange-700 border border-orange-200'
          }`}>
            {confPct}% confidence
          </span>
        )}
      </div>

      <div className="text-center my-5">
        <p className="text-7xl font-black text-brand-500">{predicted_count}</p>
        <p className="text-stone-400 text-base mt-1 font-semibold">{getMarket() === 'IN' ? 'expected guests' : 'expected diners'}</p>
      </div>

      {items.length > 0 && (
        <div className="space-y-2 mt-4">
          {items.map(({ icon, label, value }) => (
            <div
              key={label}
              className="flex justify-between items-center bg-stone-50 rounded-xl px-4 py-2.5 border border-stone-100"
            >
              <span className="text-stone-700 font-semibold text-base flex items-center gap-2">
                <span>{icon}</span> {label}
              </span>
              <span className="font-black text-stone-900 text-base">{value}</span>
            </div>
          ))}
        </div>
      )}


    </div>
  );
}
