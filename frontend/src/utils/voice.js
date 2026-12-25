import { useCallback, useEffect, useRef, useState } from 'react';
import { getMarket } from './market';

/**
 * Voice input with the browser's own speech recognition (Chrome, Edge, Android and Safari; not Firefox).
 * Nothing is recorded by FoodFlow AI: the browser turns speech into text and only the text is used.
 */
const Recognition = typeof window !== 'undefined' && (window.SpeechRecognition || window.webkitSpeechRecognition);
export const voiceSupported = () => Boolean(Recognition);

export const speechLang = (lang) => ({
  hi: 'hi-IN', te: 'te-IN', es: getMarket() === 'IN' ? 'es-ES' : 'es-US',
}[lang] || (getMarket() === 'IN' ? 'en-IN' : 'en-US'));

// Number words up to twenty plus tens, in the four app languages (as speech recognition usually writes them)
const WORDS = {
  zero: 0, one: 1, two: 2, three: 3, four: 4, five: 5, six: 6, seven: 7, eight: 8, nine: 9, ten: 10, eleven: 11,
  twelve: 12, thirteen: 13, fourteen: 14, fifteen: 15, sixteen: 16, seventeen: 17, eighteen: 18, nineteen: 19,
  twenty: 20, thirty: 30, forty: 40, fifty: 50, sixty: 60, seventy: 70, eighty: 80, ninety: 90, hundred: 100,
  half: 0.5,
  cero: 0, uno: 1, una: 1, dos: 2, tres: 3, cuatro: 4, cinco: 5, seis: 6, siete: 7, ocho: 8, nueve: 9, diez: 10,
  doce: 12, trece: 13, catorce: 14, quince: 15, veinte: 20, treinta: 30, cuarenta: 40, cincuenta: 50,
  cien: 100, medio: 0.5,
  एक: 1, दो: 2, तीन: 3, चार: 4, पांच: 5, पाँच: 5, छह: 6, छः: 6, सात: 7, आठ: 8, नौ: 9, दस: 10, ग्यारह: 11, बारह: 12,
  पंद्रह: 15, बीस: 20, तीस: 30, चालीस: 40, पचास: 50, सौ: 100, आधा: 0.5,
  ek: 1, teen: 3, char: 4, paanch: 5, panch: 5, chhe: 6, saat: 7, aath: 8, nau: 9, das: 10, bees: 20,
  ఒకటి: 1, రెండు: 2, మూడు: 3, నాలుగు: 4, ఐదు: 5, ఆరు: 6, ఏడు: 7, ఎనిమిది: 8, తొమ్మిది: 9, పది: 10, ఇరవై: 20,
  ముప్పై: 30, నలభై: 40, యాభై: 50, వంద: 100, అర: 0.5,
  okati: 1, rendu: 2, moodu: 3, nalugu: 4, aidu: 5, padi: 10,
};

/** First number in what was said: digits (any script) or a number word. null when there is none. */
export function parseSpokenNumber(text) {
  if (!text) return null;
  const latin = text
    .replace(/[०-९]/g, (d) => String(d.charCodeAt(0) - 0x0966))
    .replace(/[౦-౯]/g, (d) => String(d.charCodeAt(0) - 0x0C66))
    .replace(/(\d),(\d)/g, '$1.$2');
  const m = latin.match(/\d+(\.\d+)?/);
  if (m) return Number(m[0]);
  const words = latin.toLowerCase().split(/[\s,.!?]+/).filter(Boolean);
  let total = null;
  for (const w of words) {
    if (w in WORDS) {
      const v = WORDS[w];
      total = total == null ? v : (v === 100 ? total * 100 : total + v);   // "twenty five", "two hundred"
    } else if (total != null) break;
  }
  return total;
}

/** start() listens once and calls onText(text) with what was heard. */
export function useVoice(lang, onText) {
  const [listening, setListening] = useState(false);
  const [error, setError] = useState('');
  const rec = useRef(null);
  const cb = useRef(onText);
  cb.current = onText;
  useEffect(() => () => { try { rec.current?.abort(); } catch { /* already stopped */ } }, []);
  const start = useCallback(() => {
    if (!Recognition) return;
    setError('');
    try { rec.current?.abort(); } catch { /* ignore */ }
    const r = new Recognition();
    r.lang = speechLang(lang);
    r.interimResults = false;
    r.maxAlternatives = 3;
    r.onresult = (e) => {
      const alts = Array.from(e.results[0] || []).map((a) => a.transcript);
      cb.current(alts[0] || '', alts);
    };
    r.onerror = (e) => setError(e.error || 'error');
    r.onend = () => setListening(false);
    rec.current = r;
    setListening(true);
    r.start();
  }, [lang]);
  return { supported: Boolean(Recognition), listening, error, start };
}
