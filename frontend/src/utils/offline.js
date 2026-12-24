import { useEffect, useState } from 'react';
import { api } from '../api/api';

/**
 * Offline Kitchen mode.
 *  - cachedGet: the last good answer for a page's data is kept on the phone and used when there is no internet.
 *  - sendOrQueue: a save that can't reach the server is kept on the phone and sent when the internet is back.
 *    Each save carries an Idempotency-Key, so sending it again never saves it twice (see backend app.idempotency).
 * The queue is sent in order, one at a time. A save the server refuses (for example the dish was deleted) is
 * moved to a "could not save" list instead of blocking the rest.
 */
const QUEUE_KEY = 'foodsavo_offline_queue';
const FAILED_KEY = 'foodsavo_offline_failed';
const CACHE_PREFIX = 'foodsavo_cache:';
const MAX_CACHE_CHARS = 400000;
const EVENT = 'foodsavo:offline-queue';

const read = (k) => { try { return JSON.parse(localStorage.getItem(k) || '[]'); } catch { return []; } };
const write = (k, v) => { localStorage.setItem(k, JSON.stringify(v)); window.dispatchEvent(new Event(EVENT)); };
export const isNetworkError = (e) => !e?.response && (e?.code === 'ERR_NETWORK' || e?.message === 'Network Error' || !navigator.onLine || e?.code === 'ECONNABORTED');
// Saves belong to the person who made them: another login on the same phone does not send them.
const me = () => localStorage.getItem('user_id') || '';
const mine = (k) => read(k).filter((x) => !x.user_id || x.user_id === me());
const newKey = () => `fs-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`;

export async function cachedGet(url) {
  const k = CACHE_PREFIX + url;
  try {
    const r = await api.get(url);
    try {
      const s = JSON.stringify(r.data);
      if (s.length <= MAX_CACHE_CHARS) localStorage.setItem(k, JSON.stringify({ at: Date.now(), data: r.data }));
    } catch { /* storage full: keep working online */ }
    return { data: r.data, fromCache: false };
  } catch (e) {
    const hit = isNetworkError(e) ? localStorage.getItem(k) : null;
    if (hit) {
      const { at, data } = JSON.parse(hit);
      return { data, fromCache: true, savedAt: at };
    }
    throw e;
  }
}

/** Change the saved copy of a page's data (so a change made offline still shows after reopening the page). */
export function updateCache(url, fn) {
  const k = CACHE_PREFIX + url;
  try {
    const hit = localStorage.getItem(k);
    if (hit) {
      const v = JSON.parse(hit);
      localStorage.setItem(k, JSON.stringify({ ...v, data: fn(v.data) }));
    }
  } catch { /* ignore */ }
}

/** Returns {sent: true, data} or {queued: true}. Throws when the server answered with an error. */
export async function sendOrQueue({ method = 'post', url, data, label }) {
  const key = newKey();
  if (navigator.onLine) {
    try {
      const r = await api.request({ method, url, data, headers: { 'Idempotency-Key': key } });
      return { sent: true, data: r.data };
    } catch (e) {
      if (!isNetworkError(e)) throw e;
    }
  }
  write(QUEUE_KEY, [...read(QUEUE_KEY), { key, method, url, data, label: label || url, queued_at: Date.now(), user_id: me() }]);
  return { queued: true };
}

let flushing = null;
export function flushQueue() {
  if (flushing) return flushing;
  flushing = (async () => {
    let sent = 0;
    while (navigator.onLine) {
      const queue = mine(QUEUE_KEY);
      if (!queue.length) break;
      const item = queue[0];
      try {
        await api.request({ method: item.method, url: item.url, data: item.data, headers: { 'Idempotency-Key': item.key } });
        sent += 1;
      } catch (e) {
        const status = e?.response?.status;
        if (isNetworkError(e) || !status || status >= 500 || status === 408 || status === 429) break;  // try later
        write(FAILED_KEY, [...read(FAILED_KEY), { ...item, status, failed_at: Date.now() }]);
      }
      write(QUEUE_KEY, read(QUEUE_KEY).filter((x) => x.key !== item.key));
    }
    return sent;
  })().finally(() => { flushing = null; window.dispatchEvent(new Event(EVENT)); });
  return flushing;
}

/** On sign-out: forget saved page data, so the next person on this phone never sees it. Unsent saves stay. */
export function clearOfflineCache() {
  Object.keys(localStorage).filter((k) => k.startsWith(CACHE_PREFIX)).forEach((k) => localStorage.removeItem(k));
  localStorage.removeItem('foodsavo_user_cache');
}

export function clearFailed() { write(FAILED_KEY, read(FAILED_KEY).filter((x) => x.user_id && x.user_id !== me())); }

/** Online state and queue sizes; also sends the queue when the internet comes back. */
export function useOfflineQueue() {
  const [state, setState] = useState(() => ({ online: navigator.onLine, pending: mine(QUEUE_KEY), failed: mine(FAILED_KEY), syncing: false }));
  useEffect(() => {
    const refresh = () => setState({ online: navigator.onLine, pending: mine(QUEUE_KEY), failed: mine(FAILED_KEY), syncing: !!flushing });
    const goOnline = () => { refresh(); flushQueue(); };
    window.addEventListener(EVENT, refresh);
    window.addEventListener('online', goOnline);
    window.addEventListener('offline', refresh);
    window.addEventListener('storage', refresh);
    const timer = setInterval(() => { if (navigator.onLine && mine(QUEUE_KEY).length) flushQueue(); }, 30000);
    if (navigator.onLine && mine(QUEUE_KEY).length) flushQueue();
    return () => {
      window.removeEventListener(EVENT, refresh);
      window.removeEventListener('online', goOnline);
      window.removeEventListener('offline', refresh);
      window.removeEventListener('storage', refresh);
      clearInterval(timer);
    };
  }, []);
  return state;
}
