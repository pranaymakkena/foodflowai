import React, { useState, useRef } from 'react';
import { useNavigate, useLocation, Link, Navigate } from 'react-router-dom';
import { LogIn, ArrowLeft, Mail, Lock, Eye, EyeOff, Home } from 'lucide-react';
import { api, BASE_URL } from '../api/api';
import { useAuth } from '../context/AuthContext';
import { setMarket } from '../utils/market';
import { LanguagePicker, useT } from '../i18n/LanguageContext';

export default function Login() {
  const navigate = useNavigate();
  const location = useLocation();
  const { login, user } = useAuth();
  const { t } = useT();
  const [loading, setLoading] = useState(false);
  const [loadingMsg, setLoadingMsg] = useState('Signing In…');
  const [error, setError] = useState('');
  const [showPw, setShowPw] = useState(false);
  const submittingRef = useRef(false);

  const [formData, setFormData] = useState({ email: '', password: '' });
  const [mfaToken, setMfaToken] = useState(null);      // set after the password step when two-step login is on
  const [code, setCode] = useState('');
  const [useRecovery, setUseRecovery] = useState(false);

  // Already signed in? Skip the login screen, but only once the server has confirmed the
  // session (a stale token must not bounce the page away and back). Not while submitting.
  if (user && !loading && !submittingRef.current) {
    return <Navigate to={user.role === 'kitchen_staff' ? '/kitchen' : '/store'} replace />;
  }

  const handleChange = e => {
    const { name, value } = e.target;
    setFormData(prev => ({ ...prev, [name]: value }));
  };

  // Extract a human-readable message from a FastAPI/Pydantic error response
  const parseApiError = (err, fallback) => {
    const status = err.response?.status;
    if (status === 401) {
      return 'Invalid email or password. Please check your credentials, or click "Create one free" below if you haven\'t signed up yet.';
    }
    if (status === 502 || status === 503 || status === 504) {
      return 'The backend server is temporarily unavailable. Please wait 10–15 seconds and try again.';
    }
    const detail = err.response?.data?.detail;
    if (!detail) return fallback;
    // Pydantic 422 returns detail as an array of objects: [{ loc, msg, type }]
    if (Array.isArray(detail)) {
      return detail.map(d => d.msg || JSON.stringify(d)).join('; ');
    }
    if (typeof detail === 'string') return detail;
    return fallback;
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (loading || submittingRef.current) return;
    submittingRef.current = true;
    setError('');
    setLoading(true);
    setLoadingMsg('Signing In…');
    try {
      const payload = { email: formData.email.trim().toLowerCase(), password: formData.password };
      const res = await api.post('/auth/login', payload);
      if (res.data.mfa_required) { setMfaToken(res.data.mfa_token); setCode(''); setUseRecovery(false); return; }
      startSession(res.data);
    } catch (err) {
      console.error('[Login] Error:', err);
      const isNetworkError = !err.response;
      setError(isNetworkError
        ? 'Connecting to server… Please check your internet connection or retry in a few moments.'
        : parseApiError(err, 'Login failed. Please check your credentials and try again.')
      );
    } finally {
      submittingRef.current = false;
      setLoading(false);
    }
  };

  // Second step: the 6-digit code from the authenticator app (or a recovery code)
  const submitMfa = async (e) => {
    e.preventDefault();
    if (loading || submittingRef.current) return;
    submittingRef.current = true;
    setError('');
    setLoading(true);
    setLoadingMsg('Checking…');
    try {
      const res = await api.post('/auth/login/mfa', { mfa_token: mfaToken, code: code.trim() });
      startSession(res.data);
    } catch (err) {
      const detail = err.response?.data?.detail;
      if (err.response?.status === 401 && /timed out/i.test(String(detail))) { setMfaToken(null); setCode(''); }
      setError(!err.response ? 'Connecting to server… Please check your internet connection and try again.'
        : typeof detail === 'string' ? detail : 'That code did not work. Please try again.');
    } finally {
      submittingRef.current = false;
      setLoading(false);
    }
  };

  const startSession = (data) => {
    {
      const res = { data };
      const { access_token, user_id, organization_id, role } = res.data;
      localStorage.setItem('access_token', access_token);
      if (res.data.refresh_token) localStorage.setItem('refresh_token', res.data.refresh_token);
      localStorage.setItem('organization_id', organization_id);
      localStorage.setItem('user_id', user_id);
      localStorage.setItem('role', role);
      setMarket(res.data.market);
      api.defaults.headers.common['Authorization'] = `Bearer ${access_token}`;

      // The login response says whether onboarding is done, so we don't wait for another request
      if (res.data.has_locations) {
        localStorage.setItem('onboarding_completed', 'true');
        if (res.data.first_location_id) localStorage.setItem('location_id', res.data.first_location_id);
      }

      login(res.data);

      // Send the user back where they came from (e.g. /plans) or to dashboard.
      // Kitchen staff open Kitchen mode (picture buttons); everyone else opens the store's Today page.
      const from = location.state?.from;
      const home = (typeof role === 'string' ? role : role?.value) === 'kitchen_staff' ? '/kitchen' : '/store';
      navigate(from && from !== '/login' ? from : home, { replace: true });
    }
  };

  const inputCls =
    'w-full border-2 border-stone-200 rounded-2xl px-5 py-4 text-base font-medium text-stone-800 placeholder-stone-400 focus:outline-none focus:border-brand-500 focus:ring-2 focus:ring-brand-200 transition-all bg-white';

  return (
    <div
      className="min-h-screen"
      style={{
        fontFamily: "Inter, 'Inter Fallback', system-ui, sans-serif",
        backgroundImage: 'url(/food-bg.svg)',
        backgroundSize: 'cover',
        backgroundPosition: 'center',
      }}
    >
      {/* Decorative circles */}
      <div className="absolute top-0 right-0 w-96 h-96 bg-orange-200 rounded-full mix-blend-multiply filter blur-3xl opacity-10 pointer-events-none" />
      <div className="absolute bottom-0 left-0 w-96 h-96 bg-yellow-300 rounded-full mix-blend-multiply filter blur-3xl opacity-10 pointer-events-none" />

      <div className="relative min-h-screen flex flex-col">
        {/* Navbar */}
        <nav className="bg-white/80 backdrop-blur-sm border-b border-stone-100 px-6 py-4">
          <div className="max-w-6xl mx-auto flex items-center justify-between gap-4">
            <button onClick={() => navigate('/')} className="flex items-center gap-2.5 group hover:opacity-80 transition-opacity">
              <img 
                src="/foodsavo.png" 
                alt="FoodSavo Logo" 
                width="2172" height="724"src="/foodsavo.png" 
                alt="FoodSavo Logo" 
                className="h-9 w-auto object-contain"
              />
            </button>
            <div className="flex items-center gap-2">
              <LanguagePicker />
              <button
                onClick={() => navigate('/')}
                className="flex items-center gap-1.5 text-sm text-stone-600 hover:text-stone-900 font-semibold px-3 min-h-[44px] transition-colors"
              >
                <ArrowLeft className="w-4 h-4" />
                {t('back')}
              </button>
            </div>
          </div>
        </nav>

        {/* Centered Login Card */}
        <div className="flex-1 flex items-center justify-center px-4 py-8">
          <div className="w-full max-w-md">
            {/* Header */}
            <div className="text-center mb-10">
              <div className="inline-flex items-center justify-center w-16 h-16 bg-brand-500 rounded-2xl mb-6 shadow-lg">
                <LogIn className="w-8 h-8 text-white" />
              </div>
              <h1 className="text-4xl font-black text-stone-900 mb-3" style={{ letterSpacing: '-0.02em' }}>
                {t('login_title')}
              </h1>
              <p className="text-stone-500 text-base">{t('login_sub')}</p>
            </div>

            {/* Login Card */}
            <div className="bg-white rounded-3xl border border-stone-200 shadow-2xl p-10 bg-white/95">
              {error && (
                <div className="mb-6 p-4 bg-red-50 border border-red-200 rounded-2xl flex items-start gap-3">
                  <Lock className="w-4 h-4 text-red-500 mt-0.5 flex-shrink-0" />
                  <p className="text-red-600 text-sm font-semibold">{error}</p>
                </div>
              )}

              {mfaToken && (
                <form onSubmit={submitMfa} className="space-y-6">
                  <div>
                    <h2 className="text-xl font-black text-stone-900 mb-1">{t('ts_title')}</h2>
                    <p className="text-sm text-stone-500">{useRecovery ? '' : t('ts_help')}</p>
                  </div>
                  <input
                    type="text" name="code" value={code} onChange={(e) => setCode(e.target.value)} required autoFocus
                    inputMode={useRecovery ? 'text' : 'numeric'} autoComplete="one-time-code"
                    maxLength={useRecovery ? 12 : 7} aria-label={t('ts_code')}
                    placeholder={useRecovery ? 'XXXXX-XXXXX' : '123456'}
                    className={`${inputCls} text-center text-2xl tracking-widest font-black`}
                  />
                  <button type="submit" disabled={loading || code.trim().length < 6}
                    className="w-full bg-brand-500 hover:bg-brand-600 disabled:opacity-50 text-white font-bold py-4 rounded-2xl text-base shadow-lg">
                    {loading ? loadingMsg : t('ts_submit')}
                  </button>
                  <div className="flex flex-wrap justify-between gap-2 text-sm">
                    <button type="button" className="text-brand-500 font-semibold min-h-[44px]"
                      onClick={() => { setUseRecovery((v) => !v); setCode(''); setError(''); }}>
                      {useRecovery ? t('ts_use_app') : t('ts_recovery')}</button>
                    <button type="button" className="text-stone-500 min-h-[44px]"
                      onClick={() => { setMfaToken(null); setCode(''); setError(''); }}>{t('ts_back')}</button>
                  </div>
                </form>)}
              <form onSubmit={handleSubmit} className={mfaToken ? 'hidden' : 'space-y-6'}>
                <div>
                  <label className="block text-xs font-black uppercase tracking-widest text-stone-600 mb-3 flex items-center gap-1.5">
                    <Mail className="w-3.5 h-3.5" />
                    {t('login_email')}
                  </label>
                  <input
                    type="email"
                    name="email"
                    value={formData.email}
                    onChange={handleChange}
                    required
                    placeholder="you@restaurant.com"
                    className={inputCls}
                    autoComplete="email"
                  />
                </div>

                <div>
                  <label className="block text-xs font-black uppercase tracking-widest text-stone-600 mb-3 flex items-center gap-1.5">
                    <Lock className="w-3.5 h-3.5" />
                    {t('login_password')}
                  </label>
                  <div className="relative">
                    <input
                      type={showPw ? 'text' : 'password'}
                      name="password"
                      value={formData.password}
                      onChange={handleChange}
                      required
                      placeholder="••••••••"
                      className={`${inputCls} pr-14`}
                      autoComplete="current-password"
                    />
                    <button
                      type="button"
                      onClick={() => setShowPw(v => !v)}
                      className="absolute right-4 top-1/2 -translate-y-1/2 text-stone-400 hover:text-stone-700 transition-colors"
                      aria-label={showPw ? 'Hide password' : 'Show password'}
                    >
                      {showPw ? <EyeOff className="w-5 h-5" /> : <Eye className="w-5 h-5" />}
                    </button>
                  </div>
                </div>

                <button
                  type="submit"
                  disabled={loading}
                  className="w-full bg-brand-500 hover:bg-brand-600 disabled:opacity-50 disabled:cursor-not-allowed text-white font-bold py-4 rounded-2xl transition-all text-base shadow-lg hover:shadow-xl flex items-center justify-center gap-2"
                >
                  {loading ? (
                    <>
                      <svg className="animate-spin w-5 h-5 text-white" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" aria-hidden="true">
                        <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
                        <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v8H4z" />
                      </svg>
                      {loadingMsg}
                    </>
                  ) : (
                    <>
                      <LogIn className="w-5 h-5" />
                      {t('login_button')}
                    </>
                  )}
                </button>

              </form>

              <div className="mt-8 pt-8 border-t border-stone-100">
                <p className="text-center text-stone-500 text-sm mb-3">
                  <Link to="/forgot-password" className="text-brand-500 hover:text-brand-600 font-semibold transition-colors">
                    {t('login_forgot')}
                  </Link>
                </p>
                <p className="text-center text-stone-600 text-sm font-medium">
                  {t('login_no_account')}{' '}
                  <Link to="/signup" className="text-brand-500 hover:text-brand-600 font-black transition-colors">
                    {t('login_create')}
                  </Link>
                </p>
              </div>
            </div>

            {/* Bottom link */}
            <div className="text-center mt-6">
              <button
                onClick={() => navigate('/')}
                className="inline-flex items-center gap-1.5 text-stone-400 hover:text-brand-500 text-xs font-medium transition-colors"
              >
                <Home className="w-3.5 h-3.5" />
                {t('home')}
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
