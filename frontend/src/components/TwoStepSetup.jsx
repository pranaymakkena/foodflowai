import React, { useEffect, useState } from 'react';
import { api, parseApiError } from '../api/api';
import { btn, btnGhost, ErrorBox, input } from './ui';

/**
 * Two-step login with an authenticator app (Settings > Security).
 * Turn on: password, scan the QR code (or type the key), enter the first 6-digit code, save the recovery codes.
 * Turn off: password and a code. Recovery codes are shown once; the server keeps only hashes.
 */
export default function TwoStepSetup() {
  const [status, setStatus] = useState(null);
  const [step, setStep] = useState('idle');           // idle | password | scan | codes | off | renew
  const [password, setPassword] = useState('');
  const [setup, setSetup] = useState(null);
  const [code, setCode] = useState('');
  const [codes, setCodes] = useState(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState('');

  const load = () => api.get('/auth/mfa/status').then((r) => setStatus(r.data)).catch(() => setStatus({ enabled: false, recovery_codes_left: 0 }));
  useEffect(() => { load(); }, []);
  const reset = () => { setStep('idle'); setPassword(''); setCode(''); setSetup(null); setErr(''); };
  const run = async (fn) => { setBusy(true); setErr(''); try { await fn(); } catch (e) { setErr(parseApiError(e, 'Something went wrong')); } finally { setBusy(false); } };

  const begin = () => run(async () => {
    const r = await api.post('/auth/mfa/setup', { password });
    setSetup(r.data); setPassword(''); setStep('scan');
  });
  const finish = () => run(async () => {
    const r = await api.post('/auth/mfa/enable', { code });
    setCodes(r.data.recovery_codes); setStep('codes'); setCode(''); load();
  });
  const turnOff = () => run(async () => {
    await api.post('/auth/mfa/disable', { password, code });
    reset(); load();
  });
  const renew = () => run(async () => {
    const r = await api.post('/auth/mfa/recovery-codes', { password, code });
    setCodes(r.data.recovery_codes); setStep('codes'); setPassword(''); setCode(''); load();
  });
  const copy = () => navigator.clipboard?.writeText((codes || []).join('\n'));

  if (!status) return null;
  return (
    <div className="mt-5 pt-4 border-t border-slate-100">
      <p className="font-bold text-slate-900 flex items-center gap-2">
        <span aria-hidden>🔐</span> Two-step login
        <span className={`text-xs font-bold px-2 py-0.5 rounded-full ${status.enabled ? 'bg-green-100 text-green-800' : 'bg-slate-100 text-slate-600'}`}>
          {status.enabled ? '✔ On' : 'Off'}</span>
      </p>
      <p className="text-sm text-slate-500 mt-1">
        {status.enabled
          ? `Signing in needs a code from your authenticator app. ${status.recovery_codes_left} recovery code${status.recovery_codes_left === 1 ? '' : 's'} left.`
          : 'Adds a 6-digit code from an app on your phone (Google Authenticator, Microsoft Authenticator, Authy, 1Password) to your password. Recommended for owners.'}
      </p>
      <ErrorBox message={err} />

      {step === 'idle' && (
        <div className="mt-3 flex flex-wrap gap-2">
          {!status.enabled && <button className={btn} onClick={() => setStep('password')}>Turn on</button>}
          {status.enabled && <button className={btnGhost} onClick={() => setStep('renew')}>New recovery codes</button>}
          {status.enabled && <button className={btnGhost} onClick={() => setStep('off')}>Turn off</button>}
        </div>)}

      {step === 'password' && (
        <form className="mt-3 flex flex-wrap gap-2 items-center" onSubmit={(e) => { e.preventDefault(); begin(); }}>
          <input required type="password" className={input} placeholder="Your password" value={password} autoComplete="current-password"
            onChange={(e) => setPassword(e.target.value)} />
          <button className={btn} disabled={busy}>Continue</button>
          <button type="button" className={btnGhost} onClick={reset}>Cancel</button>
        </form>)}

      {step === 'scan' && setup && (
        <div className="mt-3 space-y-3">
          <ol className="list-decimal pl-5 text-sm text-slate-700 space-y-1">
            <li>Open your authenticator app and add an account by scanning this picture.</li>
            <li>No camera? Choose "enter a key" and type: <code className="font-mono font-bold bg-slate-100 px-1.5 py-0.5 rounded">{setup.secret}</code></li>
            <li>Type the 6-digit code the app shows now.</li>
          </ol>
          <img alt="QR code to add FoodFlow AI to your authenticator app" className="w-44 h-44 border border-slate-200 rounded-xl bg-white p-1"
            src={`data:image/svg+xml;charset=utf-8,${encodeURIComponent(setup.qr_svg)}`} />
          <form className="flex flex-wrap gap-2 items-center" onSubmit={(e) => { e.preventDefault(); finish(); }}>
            <input required inputMode="numeric" autoComplete="one-time-code" maxLength={7} className={`${input} w-40 text-center text-lg tracking-widest font-bold`}
              placeholder="123456" value={code} onChange={(e) => setCode(e.target.value)} aria-label="6-digit code" />
            <button className={btn} disabled={busy || code.trim().length < 6}>Turn on</button>
            <button type="button" className={btnGhost} onClick={reset}>Cancel</button>
          </form>
        </div>)}

      {step === 'codes' && codes && (
        <div className="mt-3 space-y-3">
          <p className="text-sm font-semibold text-amber-800 bg-amber-50 border border-amber-200 rounded-xl px-3 py-2">
            ⚠️ Save these recovery codes now. Each works once if you lose your phone. They are not shown again.</p>
          <ul className="grid grid-cols-2 sm:grid-cols-5 gap-2 font-mono text-sm">
            {codes.map((c) => <li key={c} className="bg-slate-50 border border-slate-200 rounded-lg px-2 py-1.5 text-center font-bold">{c}</li>)}
          </ul>
          <div className="flex gap-2">
            <button className={btnGhost} onClick={copy}>📋 Copy</button>
            <button className={btn} onClick={() => { setCodes(null); reset(); }}>I saved them</button>
          </div>
        </div>)}

      {(step === 'off' || step === 'renew') && (
        <form className="mt-3 flex flex-wrap gap-2 items-center" onSubmit={(e) => { e.preventDefault(); (step === 'off' ? turnOff : renew)(); }}>
          <input required type="password" className={input} placeholder="Your password" value={password} autoComplete="current-password"
            onChange={(e) => setPassword(e.target.value)} />
          <input required className={`${input} w-44`} placeholder="Code or recovery code" value={code} autoComplete="one-time-code"
            onChange={(e) => setCode(e.target.value)} aria-label="Code from your authenticator app or a recovery code" />
          <button className={btn} disabled={busy}>{step === 'off' ? 'Turn off' : 'Make new codes'}</button>
          <button type="button" className={btnGhost} onClick={reset}>Cancel</button>
        </form>)}
    </div>
  );
}
