import React, { createContext, useContext, useState, useEffect, useCallback } from 'react';
import { api } from '../api/api';
import { clearMarket, setMarket } from '../utils/market';
import { clearOfflineCache } from '../utils/offline';

/**
 * Central authentication state.
 *
 * Why this exists:
 *  - The session is stored in localStorage so it survives reloads and is
 *    recognized on EVERY page (public landing pages included), not just the
 *    pages that happen to read `access_token` themselves.
 *  - The current user is validated once here via /auth/me, instead of each
 *    Navbar remount doing its own fetch.
 *  - A 401 anywhere (token expired/invalid) clears the session globally and
 *    notifies every tab via the `foodflow:auth-logout` event + the `storage`
 *    event (cross-tab).
 */
const AuthContext = createContext(null);

const USER_CACHE_KEY = 'foodflow_user_cache';
// The chosen store is per account: forget it on logout so the next login doesn't ask for another account's store
const AUTH_KEYS = ['access_token', 'refresh_token', 'organization_id', 'role', 'user_id', USER_CACHE_KEY,
  'selected_location_id', 'location_id'];

export function AuthProvider({ children }) {
  const [isAuthenticated, setIsAuthenticated] = useState(() => {
    return Boolean(typeof window !== 'undefined' && localStorage.getItem('access_token'));
  });
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(() => {
    return Boolean(typeof window !== 'undefined' && localStorage.getItem('access_token'));
  });

  const clearSession = useCallback(() => {
    AUTH_KEYS.forEach((k) => localStorage.removeItem(k));
    clearOfflineCache();
    delete api.defaults.headers.common['Authorization'];
    clearMarket();
    setIsAuthenticated(false);
    setUser(null);
  }, []);

  const fetchUser = useCallback(async () => {
    const token = localStorage.getItem('access_token');
    if (!token) {
      setUser(null);
      return;
    }
    try {
      const res = await api.get('/auth/me');
      setMarket(res.data.market);   // money and units follow the account's market
      setUser(res.data);
      setIsAuthenticated(true);
      try { localStorage.setItem(USER_CACHE_KEY, JSON.stringify(res.data)); } catch { /* storage full */ }
    } catch (err) {
      // Offline (no answer at all): use the profile saved on this phone so Kitchen mode keeps working
      if (!err.response) {
        try {
          const cached = JSON.parse(localStorage.getItem(USER_CACHE_KEY) || 'null');
          if (cached && String(cached.user_id) === String(localStorage.getItem('user_id'))) setUser(cached);
        } catch { /* ignore */ }
      }
      // 401 is also handled by the api response interceptor, which clears
      // localStorage and dispatches `foodflow:auth-logout`. Clear here too so
      // local state is consistent regardless of event ordering.
      if (err.response?.status === 401) {
        clearSession();
      }
    }
  }, [clearSession]);

  // Restore session from localStorage on mount.
  useEffect(() => {
    const token = localStorage.getItem('access_token');
    if (token) {
      api.defaults.headers.common['Authorization'] = `Bearer ${token}`;
      setIsAuthenticated(true);
      fetchUser().finally(() => setLoading(false));
    } else {
      setLoading(false);
    }
  }, [fetchUser]);

  // Cross-tab sync + in-app logout signal (fired by the api 401 interceptor).
  useEffect(() => {
    const handleStorage = (e) => {
      if (e.key !== 'access_token') return;
      if (!e.newValue) {
        setIsAuthenticated(false);
        setUser(null);
        delete api.defaults.headers.common['Authorization'];
      } else {
        api.defaults.headers.common['Authorization'] = `Bearer ${e.newValue}`;
        setIsAuthenticated(true);
        fetchUser();
      }
    };
    const handleLogoutEvent = () => {
      clearMarket();
      clearOfflineCache();
      setIsAuthenticated(false);
      setUser(null);
      delete api.defaults.headers.common['Authorization'];
    };
    window.addEventListener('storage', handleStorage);
    window.addEventListener('foodflow:auth-logout', handleLogoutEvent);
    return () => {
      window.removeEventListener('storage', handleStorage);
      window.removeEventListener('foodflow:auth-logout', handleLogoutEvent);
    };
  }, [fetchUser]);

  /**
   * Called by Login/Signup AFTER they've stored the token in localStorage.
   * Pass the login response to show the profile straight away (no flash while /auth/me loads);
   * /auth/me still runs in the background to confirm it.
   */
  const login = useCallback((session) => {
    const token = localStorage.getItem('access_token');
    if (token) {
      api.defaults.headers.common['Authorization'] = `Bearer ${token}`;
    }
    if (session?.user_id) {
      const role = typeof session.role === 'string' ? session.role : session.role?.value;
      setMarket(session.market);
      setUser({
        user_id: session.user_id, email: session.email, full_name: session.full_name,
        organization_id: session.organization_id, role, email_verified: !!session.email_verified,
        market: session.market, currency: session.currency, is_platform_admin: !!session.is_platform_admin,
        language: session.language || null,
      });
    }
    setIsAuthenticated(true);
    fetchUser();
  }, [fetchUser]);

  /** Explicit logout (user clicks "Logout"). */
  const logout = useCallback(() => {
    const refresh_token = localStorage.getItem('refresh_token');
    // Revoke the refresh token server-side; ignore failures (session is cleared locally either way)
    api.post('/auth/logout', { refresh_token }).catch(() => {});
    clearSession();
  }, [clearSession]);

  const value = { isAuthenticated, user, loading, login, logout, refreshUser: fetchUser };
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used within an AuthProvider');
  return ctx;
}
