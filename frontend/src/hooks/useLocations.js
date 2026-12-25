import { useEffect, useState } from 'react';
import { useAuth } from '../context/AuthContext';
import { cachedGet } from '../utils/offline';

const STORAGE_KEY = 'selected_location_id';

/**
 * Locations for the signed-in user's organization, plus a selection that
 * persists across pages. Organization comes from the verified session
 * (/auth/me) and only falls back to localStorage while that loads.
 */
export default function useLocations() {
  const { user } = useAuth();
  const orgId = user?.organization_id || Number(localStorage.getItem('organization_id')) || null;
  const [locations, setLocations] = useState([]);
  const [locationId, setLocationIdState] = useState(() => Number(localStorage.getItem(STORAGE_KEY)) || null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    if (!orgId) return;
    let cancelled = false;
    setLoading(true);
    // cachedGet: Kitchen mode keeps working offline with the last known list of stores
    cachedGet(`/organizations/${orgId}/locations`)
      .then((res) => {
        if (cancelled) return;
        const list = res.data || [];
        setLocations(list);
        setLocationIdState((cur) => (list.some((l) => l.id === cur) ? cur : list[0]?.id ?? null));
      })
      .catch(() => !cancelled && setError('Could not load your locations.'))
      .finally(() => !cancelled && setLoading(false));
    return () => { cancelled = true; };
  }, [orgId]);

  const setLocationId = (id) => {
    setLocationIdState(id);
    if (id) localStorage.setItem(STORAGE_KEY, String(id));
  };

  const location = locations.find((l) => l.id === locationId) || null;
  // Only hand out a store that belongs to this account. A store remembered from another login (or a deleted one)
  // would otherwise be requested before the list loads and the API answers "Location not found".
  const validId = location ? locationId : null;
  return { orgId, locations, locationId: validId, setLocationId, location, loading, error };
}

export function LocationPicker({ locations, locationId, setLocationId, className = '' }) {
  if (!locations || locations.length <= 1) return null;
  return (
    <select
      aria-label="Location"
      value={locationId || ''}
      onChange={(e) => setLocationId(Number(e.target.value))}
      className={`w-full sm:w-auto max-w-full sm:max-w-xs border border-slate-200 rounded-xl px-3 py-2 text-sm font-semibold bg-white focus:outline-none focus:border-orange-400 ${className}`}
    >
      {locations.map((l) => (
        <option key={l.id} value={l.id}>{l.name}{l.city ? ` — ${l.city}${l.state ? `, ${l.state}` : ''}` : ''}</option>
      ))}
    </select>
  );
}

export function NoLocations() {
  return (
    <div className="bg-white rounded-2xl border border-slate-200 p-10 text-center">
      <p className="font-bold text-slate-800">No locations yet</p>
      <p className="text-sm text-slate-500 mt-1">Add your first restaurant location during onboarding to use this page.</p>
      <a href="/onboarding" className="inline-block mt-4 px-5 py-2.5 bg-orange-500 text-white font-bold rounded-xl text-sm hover:bg-orange-600">
        Add a location
      </a>
    </div>
  );
}
