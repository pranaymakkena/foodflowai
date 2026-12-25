import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { cachedGet } from '../../utils/offline';
import { useAuth } from '../../context/AuthContext';
import { NoLocations } from '../../hooks/useLocations';
import { ListenButton, useT } from '../../i18n/LanguageContext';
import { StorePicker, TASK_COLORS, useKitchenLocation } from './KitchenUI';
import RupeeIcon from '../../components/RupeeIcon';

export const KITCHEN_TASKS = [
  { key: 'make', path: '/kitchen/prep', icon: '🍛', label: 'k_make' },
  { key: 'waste', path: '/kitchen/waste', icon: '🗑️', label: 'k_waste' },
  { key: 'sales', path: '/kitchen/sales', icon: <RupeeIcon />, label: 'k_sales' },
];

export default function KitchenHome() {
  const { t } = useT();
  const { user } = useAuth();
  const { locations, locationId, setLocationId, loading, location } = useKitchenLocation();
  const [prep, setPrep] = useState(null);

  useEffect(() => {
    if (!locationId) return;
    setPrep(null);
    cachedGet(`/prep/plan?location_id=${locationId}`).then((r) => setPrep(r.data.progress)).catch(() => {});
  }, [locationId]);

  if (!loading && locations.length === 0) return <div className="max-w-5xl mx-auto py-4 px-4"><NoLocations /></div>;

  const badge = (key) => {
    if (key === 'make' && prep && prep.total) {
      const left = prep.total - prep.done;
      return left > 0 ? { text: t('k_left', { n: left }), cls: 'bg-white text-orange-700' } : { text: `✓ ${t('k_all_done')}`, cls: 'bg-white text-green-700' };
    }
    return null;
  };
  const firstName = (user?.full_name || '').split(' ')[0];
  const speakText = () => [t('k_question'), ...KITCHEN_TASKS.map((k) => t(k.label))].join('. ');

  return (
    <div className="max-w-5xl mx-auto px-3 sm:px-6 py-4 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          {firstName && <p className="text-lg text-stone-500 font-semibold">{t('k_hello', { name: firstName })}</p>}
          <h1 className="text-2xl sm:text-3xl font-black text-stone-900">{t('k_question')}</h1>
          {location && locations.length <= 1 && <p className="text-stone-500 font-semibold">{location.name}</p>}
        </div>
        <ListenButton text={speakText} />
      </div>
      <StorePicker locations={locations} locationId={locationId} setLocationId={setLocationId} />
      <div className="grid grid-cols-2 lg:grid-cols-3 gap-3 sm:gap-4">
        {KITCHEN_TASKS.map((k) => {
          const b = badge(k.key);
          return (
            <Link key={k.key} to={k.path}
              className={`relative flex flex-col items-center justify-center gap-2 rounded-3xl p-4 min-h-[150px] sm:min-h-[190px] text-white shadow-md transition active:scale-[0.98] ${TASK_COLORS[k.key].tile}`}>
              {b && <span className={`rounded-full px-3 py-1 text-sm font-black shadow ${b.cls}`}>{b.text}</span>}
              <span className="text-6xl sm:text-7xl leading-none drop-shadow" aria-hidden>{k.icon}</span>
              <span className="text-xl sm:text-2xl font-black text-center leading-tight">{t(k.label)}</span>
            </Link>);
        })}
      </div>
    </div>
  );
}
