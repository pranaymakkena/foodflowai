import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';

const STORAGE_KEY = 'foodsavo_cookie_consent';

function getInitialConsent() {
  try {
    const stored = localStorage.getItem(STORAGE_KEY);
    return stored ? JSON.parse(stored) : null;
  } catch {
    return null;
  }
}

export default function CookieBanner() {
  const navigate = useNavigate();
  const [visible, setVisible] = useState(false);
  const [showPrefs, setShowPrefs] = useState(false);
  const [prefs, setPrefs] = useState({
    essential: true,   // always on
    performance: true,
    functional: true,
    targeting: false,
  });

  useEffect(() => {
    const existing = getInitialConsent();
    if (!existing) {
      // Small delay so the page renders first
      const t = setTimeout(() => setVisible(true), 600);
      return () => clearTimeout(t);
    }
  }, []);

  const save = (finalPrefs) => {
    localStorage.setItem(
      STORAGE_KEY,
      JSON.stringify({ ...finalPrefs, savedAt: Date.now() })
    );
    setVisible(false);
    setShowPrefs(false);
  };

  const acceptAll = () =>
    save({ essential: true, performance: true, functional: true, targeting: true });

  const rejectNonEssential = () =>
    save({ essential: true, performance: false, functional: false, targeting: false });

  const savePrefs = () => save(prefs);

  if (!visible) return null;

  return (
    <>
      {/* Backdrop when preferences modal is open */}
      {showPrefs && (
        <div
          className="fixed inset-0 bg-black/40 z-[9998] backdrop-blur-sm"
          onClick={() => setShowPrefs(false)}
        />
      )}

      {/* Preferences Modal */}
      {showPrefs && (
        <div className="fixed inset-0 z-[9999] flex items-center justify-center px-4">
          <div className="bg-white rounded-2xl shadow-2xl border border-stone-200 w-full max-w-md p-6">
            <h3 className="text-lg font-black text-stone-900 mb-1">Cookie Preferences</h3>
            <p className="text-sm text-stone-500 mb-5">
              Choose which cookies you allow. Essential cookies cannot be disabled as they keep the site working.
            </p>

            <div className="space-y-4 mb-6">
              {[
                {
                  key: 'essential',
                  label: 'Essential',
                  desc: 'Required for login, security, and core features.',
                  locked: true,
                },
                {
                  key: 'performance',
                  label: 'Performance',
                  desc: 'Helps us understand how visitors use the site (anonymous analytics).',
                  locked: false,
                },
                {
                  key: 'functional',
                  label: 'Functional',
                  desc: 'Remembers your preferences and settings between visits.',
                  locked: false,
                },
                {
                  key: 'targeting',
                  label: 'Targeting',
                  desc: 'Used for relevant advertising on other sites.',
                  locked: false,
                },
              ].map(({ key, label, desc, locked }) => (
                <div key={key} className="flex items-start justify-between gap-4">
                  <div className="flex-1">
                    <p className="text-sm font-bold text-stone-800">
                      {label}{' '}
                      {locked && (
                        <span className="text-[10px] font-semibold text-stone-400 bg-stone-100 px-1.5 py-0.5 rounded-full ml-1">
                          Always on
                        </span>
                      )}
                    </p>
                    <p className="text-xs text-stone-500 mt-0.5">{desc}</p>
                  </div>
                  <button
                    disabled={locked}
                    onClick={() =>
                      !locked && setPrefs((p) => ({ ...p, [key]: !p[key] }))
                    }
                    className={`relative shrink-0 w-11 h-6 rounded-full transition-colors focus:outline-none ${
                      prefs[key] ? 'bg-green-500' : 'bg-stone-200'
                    } ${locked ? 'cursor-not-allowed opacity-70' : 'cursor-pointer'}`}
                    aria-pressed={prefs[key]}
                    aria-label={`Toggle ${label} cookies`}
                  >
                    <span
                      className={`absolute top-0.5 left-0.5 w-5 h-5 bg-white rounded-full shadow transition-transform ${
                        prefs[key] ? 'translate-x-5' : 'translate-x-0'
                      }`}
                    />
                  </button>
                </div>
              ))}
            </div>

            <div className="flex gap-2">
              <button
                onClick={savePrefs}
                className="flex-1 bg-brand-500 hover:bg-brand-600 text-white font-bold py-2.5 rounded-xl text-sm transition-colors"
              >
                Save Preferences
              </button>
              <button
                onClick={acceptAll}
                className="flex-1 bg-green-500 hover:bg-green-600 text-white font-bold py-2.5 rounded-xl text-sm transition-colors"
              >
                Accept All
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Banner */}
      {!showPrefs && (
        <div className="fs-banner-in fixed bottom-0 left-0 right-0 z-[9997] p-3 sm:p-4 pointer-events-none">
          <div className="max-w-4xl mx-auto pointer-events-auto">
            <div className="bg-stone-900 text-white rounded-2xl shadow-2xl border border-stone-700 px-4 sm:px-6 py-4 flex flex-col sm:flex-row items-start sm:items-center gap-4">
              {/* Text */}
              <div className="flex items-start gap-3 flex-1 min-w-0">
                <span className="text-2xl shrink-0">🍪</span>
                <div>
                  <p className="text-sm font-bold text-white leading-snug">
                    We use cookies to improve your experience.
                  </p>
                  <p className="text-xs text-stone-400 mt-0.5 leading-relaxed">
                    Essential cookies are always active. You can manage the rest or{' '}
                    <button
                      onClick={() => navigate('/cookies')}
                      className="underline underline-offset-2 hover:text-white transition-colors"
                    >
                      read our Cookie Policy
                    </button>
                    .
                  </p>
                </div>
              </div>

              {/* Actions */}
              <div className="flex items-center gap-2 shrink-0 w-full sm:w-auto">
                <button
                  onClick={rejectNonEssential}
                  className="text-xs text-stone-400 hover:text-white font-semibold px-3 py-2 rounded-lg hover:bg-stone-800 transition-colors whitespace-nowrap"
                >
                  Reject All
                </button>
                <button
                  onClick={() => setShowPrefs(true)}
                  className="text-xs text-stone-200 hover:text-white font-semibold px-3 py-2 rounded-lg border border-stone-600 hover:border-stone-400 transition-colors whitespace-nowrap"
                >
                  Manage
                </button>
                <button
                  onClick={acceptAll}
                  className="text-sm bg-green-500 hover:bg-green-600 text-white font-bold px-5 py-2 rounded-xl transition-colors whitespace-nowrap"
                >
                  Accept All
                </button>
              </div>
            </div>
          </div>
        </div>
      )}
    </>
  );
}
