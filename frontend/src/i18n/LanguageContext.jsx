import React, { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react';
import { Globe, Volume2 } from 'lucide-react';
import { api } from '../api/api';
import { useAuth } from '../context/AuthContext';
import { getMarket } from '../utils/market';
import { LANGUAGES, STRINGS } from './strings';

const STORAGE_KEY = 'foodsavo_lang';
const CODES = LANGUAGES.map((l) => l.code);
const LanguageContext = createContext(null);

function initialLang() {
  const saved = typeof window !== 'undefined' ? localStorage.getItem(STORAGE_KEY) : null;
  if (CODES.includes(saved)) return saved;
  const nav = (typeof navigator !== 'undefined' && navigator.language || 'en').slice(0, 2).toLowerCase();
  return CODES.includes(nav) ? nav : 'en';
}

export function translate(lang, key, vars) {
  let s = (STRINGS[lang] && STRINGS[lang][key]) ?? STRINGS.en[key] ?? key;
  if (vars) Object.entries(vars).forEach(([k, v]) => { s = s.split(`{${k}}`).join(String(v)); });
  return s;
}

function voiceTag(lang) {
  const l = LANGUAGES.find((x) => x.code === lang) || LANGUAGES[0];
  return l.voice[getMarket() === 'IN' ? 'IN' : 'US'];
}

/** True when the phone has a voice for this language (voices load late on some browsers). */
export function hasVoice(lang) {
  if (typeof window === 'undefined' || !window.speechSynthesis) return false;
  const prefix = voiceTag(lang).slice(0, 2);
  const voices = window.speechSynthesis.getVoices();
  return voices.length === 0 || voices.some((v) => v.lang && v.lang.toLowerCase().startsWith(prefix));
}

export function speak(text, lang) {
  if (typeof window === 'undefined' || !window.speechSynthesis || !text) return false;
  const synth = window.speechSynthesis;
  synth.cancel();
  const tag = voiceTag(lang);
  const u = new SpeechSynthesisUtterance(text);
  u.lang = tag;
  const voice = synth.getVoices().find((v) => v.lang === tag) || synth.getVoices().find((v) => v.lang && v.lang.startsWith(tag.slice(0, 2)));
  if (voice) u.voice = voice;
  u.rate = 0.9;
  synth.speak(u);
  return true;
}

export function LanguageProvider({ children }) {
  const { user, isAuthenticated } = useAuth();
  const [lang, setLangState] = useState(initialLang);
  const fromServer = useRef(false);

  // A language saved on the account wins over this device's choice (it follows the user to every phone)
  useEffect(() => {
    if (!user) { fromServer.current = false; return; }
    if (fromServer.current) return;
    fromServer.current = true;
    if (user.language && CODES.includes(user.language)) {
      setLangState(user.language);
      localStorage.setItem(STORAGE_KEY, user.language);
    } else if (localStorage.getItem(STORAGE_KEY)) {
      // First sign-in on this account after picking a language on the sign-in page: keep it on the account
      api.put('/auth/me/language', { language: localStorage.getItem(STORAGE_KEY) }).catch(() => {});
    }
  }, [user]);

  useEffect(() => { document.documentElement.lang = lang; }, [lang]);

  const setLang = useCallback((code) => {
    if (!CODES.includes(code)) return;
    setLangState(code);
    localStorage.setItem(STORAGE_KEY, code);
    if (isAuthenticated) api.put('/auth/me/language', { language: code }).catch(() => {});
  }, [isAuthenticated]);

  const t = useCallback((key, vars) => translate(lang, key, vars), [lang]);
  const say = useCallback((text) => speak(text, lang), [lang]);
  return <LanguageContext.Provider value={{ lang, setLang, t, say }}>{children}</LanguageContext.Provider>;
}

export function useT() {
  const ctx = useContext(LanguageContext);
  if (!ctx) return { lang: 'en', setLang: () => {}, t: (k, v) => translate('en', k, v), say: (s) => speak(s, 'en') };
  return ctx;
}

/** Language switch: a globe button that opens the four languages, each written in its own script. */
export function LanguagePicker({ className = '', large = false, align = 'right' }) {
  const { lang, setLang, t } = useT();
  const [open, setOpen] = useState(false);
  const ref = useRef(null);
  useEffect(() => {
    const close = (e) => { if (ref.current && !ref.current.contains(e.target)) setOpen(false); };
    document.addEventListener('mousedown', close);
    document.addEventListener('touchstart', close);
    return () => { document.removeEventListener('mousedown', close); document.removeEventListener('touchstart', close); };
  }, []);
  const current = LANGUAGES.find((l) => l.code === lang) || LANGUAGES[0];
  return (
    <div className={`relative ${className}`} ref={ref}>
      <button type="button" onClick={() => setOpen((o) => !o)} aria-haspopup="listbox" aria-expanded={open}
        aria-label={`${t('language')}: ${current.native}`}
        className={`flex items-center gap-2 rounded-xl border border-stone-200 bg-white font-semibold text-stone-700 hover:bg-stone-50 ${large ? 'px-4 min-h-[52px] text-base' : 'px-3 min-h-[44px] text-sm'}`}>
        <Globe className={large ? 'w-5 h-5' : 'w-4 h-4'} aria-hidden /> <span>{current.native}</span>
      </button>
      {open && (
        <ul role="listbox" aria-label={t('language')}
          className={`absolute ${align === 'left' ? 'left-0' : 'right-0'} mt-2 w-48 bg-white border border-stone-200 rounded-xl shadow-lg py-1 z-[60]`}>
          {LANGUAGES.map((l) => (
            <li key={l.code}>
              <button type="button" role="option" aria-selected={l.code === lang} onClick={() => { setLang(l.code); setOpen(false); }}
                className={`w-full text-left px-4 min-h-[48px] text-base font-semibold ${l.code === lang ? 'bg-orange-50 text-orange-700' : 'text-stone-700 hover:bg-stone-50'}`}>
                {l.native}
              </button>
            </li>))}
        </ul>)}
    </div>
  );
}

/** Speaker button: reads `text` aloud in the current language. */
export function ListenButton({ text, className = '', label }) {
  const { t, say, lang } = useT();
  const [note, setNote] = useState('');
  const onClick = () => {
    if (!hasVoice(lang)) setNote(t('no_voice'));
    else setNote('');
    say(typeof text === 'function' ? text() : text);
  };
  return (
    <span className="inline-flex flex-col items-end">
      <button type="button" onClick={onClick} aria-label={label || t('listen')}
        className={`inline-flex items-center gap-2 rounded-2xl bg-blue-600 hover:bg-blue-700 text-white font-bold px-4 min-h-[52px] text-base shadow-sm ${className}`}>
        <Volume2 className="w-6 h-6" aria-hidden /> <span>{t('listen')}</span>
      </button>
      {note && <span className="text-xs text-stone-500 mt-1 max-w-[12rem] text-right">{note}</span>}
    </span>
  );
}
