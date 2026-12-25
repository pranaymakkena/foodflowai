/**
 * Market (US or India) helpers: money, weight and date formatting.
 *
 * The market comes from the signed-in organization (the API returns it at login and on /auth/me) and is cached in
 * localStorage so it is known before the first page renders. Amounts and quantities are never converted between
 * currencies: an Indian organization's money fields are rupees. Waste weight is stored in pounds on the server, so
 * Indian screens convert to and from kilograms here.
 */
const KEY = 'foodsavo_market';
export const KG_PER_LB = 0.45359237;

export const getMarket = () => {
  // FoodFlow AI edition is India-only: India unless the signed-in account is a US one
  try { return localStorage.getItem(KEY) === 'US' ? 'US' : 'IN'; } catch (e) { return 'IN'; }
};
export const setMarket = (m) => {
  try { localStorage.setItem(KEY, m === 'IN' ? 'IN' : 'US'); } catch (e) { /* storage unavailable */ }
};
export const clearMarket = () => {
  try { localStorage.removeItem(KEY); } catch (e) { /* storage unavailable */ }
};

export const MARKETS = {
  US: { code: 'US', currency: 'USD', symbol: '$', locale: 'en-US', weight: 'lb', weightLong: 'lbs', timezone: 'America/New_York' },
  IN: { code: 'IN', currency: 'INR', symbol: '₹', locale: 'en-IN', weight: 'kg', weightLong: 'kg', timezone: 'Asia/Kolkata' },
};
export const marketInfo = (market = getMarket()) => MARKETS[market] || MARKETS.US;

/** 1234.5 → "$1,235" (US) or "₹1,235" with lakh grouping (India). null/undefined → em dash. */
export const money = (v, digits = 0, market = getMarket()) => {
  if (v === null || v === undefined || Number.isNaN(v)) return '—';
  const m = marketInfo(market);
  return Number(v).toLocaleString(m.locale, {
    style: 'currency', currency: m.currency, maximumFractionDigits: digits, minimumFractionDigits: digits,
  });
};

/** Format an amount in a specific currency (used by staff screens that see both US and Indian accounts). */
export const moneyIn = (v, currency, digits = 2) =>
  money(v, digits, currency === 'INR' ? 'IN' : 'US');

// Dates are shown as DD-MM-YYYY everywhere and times in India time (UTC+5:30). The API keeps ISO dates
// (YYYY-MM-DD) and UTC timestamps, which sort and parse safely; these helpers only change what people see.
const pad = (n) => String(n).padStart(2, '0');
const WEEKDAY = { short: ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'],
  long: ['Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'] };

/** '2026-12-25' (or a timestamp) → '25-12-2026'. The market argument is kept for older callers. */
export const fmtDateLocal = (iso) => {
  if (!iso) return '—';
  const s = String(iso);
  return /^\d{4}-\d{2}-\d{2}/.test(s) ? `${s.slice(8, 10)}-${s.slice(5, 7)}-${s.slice(0, 4)}` : s;
};

/** '2026-12-25' → 'Fri 25-12-2026' (weekday 'short' or 'long'). */
export const fmtDayDate = (iso, weekday = 'short') => {
  if (!iso) return '—';
  const s = String(iso).slice(0, 10);
  const d = new Date(`${s}T12:00:00Z`);
  return `${WEEKDAY[weekday][d.getUTCDay()]} ${fmtDateLocal(s)}`;
};

/** Server timestamp → '25-12-2026 14:05 IST'. Timestamps without a zone are UTC (that is how the server stores them). */
export const fmtDateTime = (ts) => {
  if (!ts) return '—';
  const s = String(ts);
  const d = new Date(/[zZ]|[+-]\d{2}:?\d{2}$/.test(s) ? s : `${s.replace(' ', 'T')}Z`);
  if (Number.isNaN(d.getTime())) return s;
  const ist = new Date(d.getTime() + 330 * 60000);           // UTC+5:30, read back with the UTC getters
  return `${pad(ist.getUTCDate())}-${pad(ist.getUTCMonth() + 1)}-${ist.getUTCFullYear()} ${pad(ist.getUTCHours())}:${pad(ist.getUTCMinutes())} IST`;
};

/** A local Date → 'YYYY-MM-DD' for the API (toISOString() would shift to UTC and give yesterday before 5:30 am in India). */
export const isoLocal = (d = new Date()) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;

/** Pounds stored on the server → the number shown to the user. */
export const fromLbs = (lbs, market = getMarket()) => (lbs == null ? null : market === 'IN' ? lbs * KG_PER_LB : lbs);
/** The number the user typed → pounds for the server. */
export const toLbs = (value, market = getMarket()) => (market === 'IN' ? value / KG_PER_LB : value);
export const weightUnit = (market = getMarket()) => marketInfo(market).weight;
/** "12.3 kg" or "27.1 lb" from a server weight in pounds. */
export const formatWeight = (lbs, digits = 1, market = getMarket()) =>
  lbs == null ? '—' : `${fromLbs(lbs, market).toFixed(digits)} ${weightUnit(market)}`;
