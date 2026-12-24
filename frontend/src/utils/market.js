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

export const fmtDateLocal = (iso, market = getMarket()) => {
  if (!iso) return '—';
  const d = new Date(`${String(iso).slice(0, 10)}T12:00:00`);
  return d.toLocaleDateString(marketInfo(market).locale, { month: 'short', day: 'numeric', year: 'numeric' });
};

/** Pounds stored on the server → the number shown to the user. */
export const fromLbs = (lbs, market = getMarket()) => (lbs == null ? null : market === 'IN' ? lbs * KG_PER_LB : lbs);
/** The number the user typed → pounds for the server. */
export const toLbs = (value, market = getMarket()) => (market === 'IN' ? value / KG_PER_LB : value);
export const weightUnit = (market = getMarket()) => marketInfo(market).weight;
/** "12.3 kg" or "27.1 lb" from a server weight in pounds. */
export const formatWeight = (lbs, digits = 1, market = getMarket()) =>
  lbs == null ? '—' : `${fromLbs(lbs, market).toFixed(digits)} ${weightUnit(market)}`;
