import React, { useEffect, useRef, useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { api, parseApiError } from '../api/api';
import { useAuth } from '../context/AuthContext';

const Shell = ({ title, children }) => (
  <div className="min-h-screen bg-slate-50 flex items-center justify-center px-4">
    <div className="bg-white rounded-2xl shadow-sm border border-slate-100 p-8 w-full max-w-md">
      <Link to="/" className="block text-center mb-6"><img src="/foodflow-logo.png" alt="FoodFlow AI" className="h-12 mx-auto" /></Link>
      <h1 className="text-2xl font-black text-slate-900 mb-3">{title}</h1>
      {children}
    </div>
  </div>
);

export function VerifyEmail() {
  const [params] = useSearchParams();
  const [state, setState] = useState('working');
  const [msg, setMsg] = useState('');
  const ran = useRef(false);
  useEffect(() => {
    if (ran.current) return;
    ran.current = true;
    api.post('/auth/verify-email', { token: params.get('token') || '' })
      .then(() => setState('done'))
      .catch((e) => { setState('error'); setMsg(parseApiError(e, 'This link is invalid or has expired.')); });
  }, [params]);
  return (
    <Shell title={state === 'done' ? 'Email confirmed' : state === 'error' ? "Couldn't confirm" : 'Confirming…'}>
      {state === 'done' && <p className="text-slate-600 text-sm">Thanks, your email address is confirmed.</p>}
      {state === 'error' && <p className="text-red-700 text-sm">{msg} You can request a new link from Settings.</p>}
      <Link to="/store" className="inline-block mt-5 text-orange-600 font-semibold text-sm">Go to FoodFlow AI →</Link>
    </Shell>
  );
}

export function AcceptInvite() {
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const { login } = useAuth();
  const [pw, setPw] = useState('');
  const [pw2, setPw2] = useState('');
  const [err, setErr] = useState('');
  const strong = pw.length >= 8 && /[A-Z]/.test(pw) && /[0-9]/.test(pw);
  const submit = async (e) => {
    e.preventDefault();
    if (pw !== pw2) return setErr('Passwords do not match.');
    try {
      const r = await api.post('/auth/accept-invite', { token: params.get('token') || '', new_password: pw });
      ['access_token', 'refresh_token', 'organization_id', 'user_id', 'role'].forEach((k) => localStorage.setItem(k, r.data[k === 'user_id' ? 'user_id' : k]));
      localStorage.setItem('onboarding_completed', 'true');
      login();
      navigate('/store');
    } catch (x) { setErr(parseApiError(x, 'This invitation is invalid or has expired. Ask for a new one.')); }
  };
  const cls = 'w-full border border-slate-200 rounded-xl px-4 py-3 text-sm focus:outline-none focus:border-orange-400';
  return (
    <Shell title="Join your team on FoodFlow AI">
      <p className="text-slate-500 text-sm mb-4">Choose a password to finish setting up your account.</p>
      {err && <p role="alert" className="text-sm text-red-700 bg-red-50 border border-red-200 rounded-xl p-3 mb-3">{err}</p>}
      <form onSubmit={submit} className="space-y-3">
        <input type="password" required className={cls} placeholder="New password" value={pw} onChange={(e) => setPw(e.target.value)} autoComplete="new-password" />
        {pw && !strong && <p className="text-xs text-amber-700">8+ characters with an uppercase letter and a digit.</p>}
        <input type="password" required className={cls} placeholder="Confirm password" value={pw2} onChange={(e) => setPw2(e.target.value)} autoComplete="new-password" />
        <button disabled={!strong} className="w-full bg-orange-500 hover:bg-orange-600 disabled:opacity-50 text-white font-bold py-3 rounded-xl">Set password & sign in</button>
      </form>
    </Shell>
  );
}
