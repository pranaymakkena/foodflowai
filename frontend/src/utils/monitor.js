/**
 * Logs uncaught browser errors to the console. (The full FoodFlow AI app sends them to its monitoring endpoint.)
 */
export function reportError(message, stack, kind = 'error') {
  try {
    // eslint-disable-next-line no-console
    console.error(`[${kind}]`, message, stack || '');
  } catch { /* reporting must never cause another error */ }
}

export function installErrorReporting() {
  window.addEventListener('error', (e) => {
    if (e?.message && /ResizeObserver loop/i.test(e.message)) return;          // harmless browser notice
    reportError(e?.message, e?.error?.stack, 'error');
  });
}
