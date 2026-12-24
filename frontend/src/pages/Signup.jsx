import React, { useState } from 'react';
import { useNavigate, Link, Navigate, useSearchParams } from 'react-router-dom';
import {
  ArrowLeft, User, Building2, UtensilsCrossed,
  Mail, Lock, Eye, EyeOff, Rocket, Home, CheckCircle,
} from 'lucide-react';
import { api } from '../api/api';
import { useAuth } from '../context/AuthContext';
import { setMarket } from '../utils/market';

export default function Signup() {
  const navigate = useNavigate();
  const { login, user } = useAuth();
  const [params] = useSearchParams();
  const [loading, setLoading] = useState(false);
  const [loadingMsg, setLoadingMsg] = useState('Creating Account…');
  const [error, setError] = useState('');
  const [showPw, setShowPw] = useState(false);
  const [formData, setFormData] = useState({
    email: '', password: '', full_name: '', business_name: '', business_type: '', location_count: 1,
    // Chosen once here; it sets the currency, units, holidays and plan prices for the account
    country: params.get('market') === 'IN' ? 'IN' : 'US',
  });
  const isIndia = formData.country === 'IN';

  // Already signed in? Skip the signup screen, but only once the server has confirmed the
  // session. A stale token must not bounce the page away and back again.
  if (user && !loading) return <Navigate to="/store" replace />;

  const handleChange = e => {
    const { name, value } = e.target;
    setFormData(prev => ({ ...prev, [name]: value }));
  };

  // Extract a human-readable message from a FastAPI/Pydantic error response
  const parseApiError = (err, fallback) => {
    const status = err.response?.status;
    if (status === 502 || status === 503 || status === 504) {
      return 'The server is starting up. Please wait 10–15 seconds and try again.';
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
    setError('');

    // Client-side password validation matching backend rules
    const { password } = formData;
    if (password.length < 8) {
      return setError('Password must be at least 8 characters.');
    }
    if (!/[A-Z]/.test(password)) {
      return setError('Password must contain at least one uppercase letter.');
    }
    if (!/[0-9]/.test(password)) {
      return setError('Password must contain at least one digit.');
    }

    setLoading(true);
    setLoadingMsg('Creating Account…');
    try {
      const payload = {
        ...formData,
        email: formData.email.trim().toLowerCase(),
        full_name: formData.full_name.trim(),
        business_name: formData.business_name.trim(),
      };
      const res = await api.post('/auth/signup', payload);
      const { access_token, user_id, organization_id, role } = res.data;
      localStorage.setItem('access_token', access_token);
      if (res.data.refresh_token) localStorage.setItem('refresh_token', res.data.refresh_token);
      localStorage.setItem('organization_id', organization_id);
      localStorage.setItem('user_id', user_id);
      localStorage.setItem('role', role);
      setMarket(res.data.market);
      api.defaults.headers.common['Authorization'] = `Bearer ${access_token}`;
      login(res.data);
      navigate('/onboarding');
    } catch (err) {
      console.error('[Signup] Error:', err);
      const isNetworkError = !err.response;
      setError(isNetworkError
        ? 'Connecting to server… If the server is restarting, please retry in 10-15 seconds.'
        : parseApiError(err, 'Signup failed. Please try again.')
      );
    } finally {
      setLoading(false);
    }
  };

  const inputCls =
    'w-full border-2 border-stone-200 rounded-xl px-4 py-3 text-sm font-medium text-stone-800 placeholder-stone-500 focus:outline-none focus:border-brand-500 focus:ring-2 focus:ring-brand-200 bg-white transition-all';
  const labelCls = 'block text-xs font-bold uppercase tracking-wider text-stone-600 mb-1.5';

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
      {/* Decorative blobs */}
      <div className="fixed top-0 right-0 w-72 h-72 bg-orange-200 rounded-full mix-blend-multiply filter blur-3xl opacity-15 pointer-events-none" />
      <div className="fixed bottom-0 left-0 w-72 h-72 bg-yellow-200 rounded-full mix-blend-multiply filter blur-3xl opacity-15 pointer-events-none" />

      {/* Navbar */}
      <nav className="bg-white/80 backdrop-blur-sm border-b border-stone-100 px-4 py-3">
        <div className="max-w-lg mx-auto flex items-center justify-between">
          <button onClick={() => navigate('/')} className="flex items-center gap-2 group hover:opacity-80 transition-opacity">
            <img 
              src="/foodsavo.png" 
              alt="FoodSavo Logo" 
              width="2172" height="724"src="/foodsavo.png" 
              alt="FoodSavo Logo" 
              className="h-8 w-auto object-contain"
            />
          </button>
          <button
            onClick={() => navigate('/')}
            className="flex items-center gap-1.5 text-sm text-stone-500 hover:text-stone-900 font-semibold transition-colors"
          >
            <ArrowLeft className="w-4 h-4" />
            Back
          </button>
        </div>
      </nav>

      {/* Page content */}
      <div className="relative flex flex-col items-center px-4 py-8">
        {/* Header */}
        <div className="text-center mb-6 w-full max-w-sm">
          <div className="inline-flex items-center justify-center w-12 h-12 bg-brand-500 rounded-2xl mb-4 shadow-lg">
              <Rocket className="w-6 h-6 text-white" />
            </div>
          <h1 className="text-3xl font-black text-stone-900 mb-1" style={{ letterSpacing: '-0.02em' }}>
            Create Account
          </h1>
          <p className="text-stone-500 text-sm">14-day free trial · No credit card required</p>
        </div>

        {/* Card */}
        <div className="w-full max-w-sm bg-white rounded-2xl border border-stone-200 shadow-xl p-6">
          {error && (
            <div className="mb-4 p-3 bg-red-50 border border-red-200 rounded-xl flex items-start gap-2">
              <Lock className="w-4 h-4 text-red-500 mt-0.5 flex-shrink-0" />
              <p className="text-red-600 text-sm font-semibold">{error}</p>
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
            {/* Market: picked once, at signup */}
            <div>
              <span className={labelCls}>Where is your restaurant?</span>
              <div className="grid grid-cols-2 gap-2" role="radiogroup" aria-label="Country">
                {[['US', 'United States', '$ · lb · oz'], ['IN', 'India', '₹ · kg · litres']].map(([code, label, hint]) => (
                  <button key={code} type="button" role="radio" aria-checked={formData.country === code}
                    onClick={() => setFormData(prev => ({ ...prev, country: code }))}
                    className={`text-left rounded-xl border-2 px-3 py-2 transition-all ${formData.country === code ? 'border-brand-500 bg-orange-50' : 'border-stone-200 bg-white hover:border-stone-300'}`}>
                    <span className="block text-sm font-bold text-stone-800">{label}</span>
                    <span className="block text-xs text-stone-500">{hint}</span>
                  </button>
                ))}
              </div>
              <p className="mt-1.5 text-xs text-stone-400">This sets your currency, units and plan prices. It can't be changed later.</p>
            </div>

            {/* Full Name */}
            <div>
              <label className={labelCls + ' flex items-center gap-1.5'}><User className="w-3 h-3" /> Full Name</label>
              <input
                type="text"
                name="full_name"
                value={formData.full_name}
                onChange={handleChange}
                required
                placeholder="Your full name"
                className={inputCls}
              />
            </div>

            {/* Restaurant Name */}
            <div>
              <label className={labelCls + ' flex items-center gap-1.5'}><Building2 className="w-3 h-3" /> Restaurant Name</label>
              <input
                type="text"
                name="business_name"
                value={formData.business_name}
                onChange={handleChange}
                required
                placeholder={isIndia ? 'e.g. Spice Route' : 'My Kitchen'}
                className={inputCls}
              />
            </div>

            {/* Business Type */}
            <div>
              <label className={labelCls + ' flex items-center gap-1.5'}><UtensilsCrossed className="w-3 h-3" /> Business Type</label>
              <select
                name="business_type"
                value={formData.business_type}
                onChange={handleChange}
                required
                className={`${inputCls} appearance-none`}
                style={{
                  backgroundImage: `url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='12' height='12' viewBox='0 0 12 12'%3E%3Cpath fill='%23f97316' d='M6 9L1 4h10z'/%3E%3C/svg%3E")`,
                  backgroundRepeat: 'no-repeat',
                  backgroundPosition: 'right 14px center',
                  paddingRight: '36px',
                }}
              >
                <option value="">Select type…</option>
                <option value="independent_restaurant">Independent Restaurant</option>
                <option value="restaurant_group">Restaurant Group</option>
                <option value="franchise_operator">Franchise Operator</option>
                <option value="franchise_hq">Franchise Headquarters</option>
                <option value="cafe_chain">Café / Coffee Chain</option>
                <option value="qsr">Quick-Service Restaurant (QSR)</option>
                <option value="fast_casual">Fast Casual</option>
                {isIndia && <option value="cloud_kitchen">Cloud Kitchen</option>}
                {isIndia && <option value="catering">Catering</option>}
                <option value="other">Other Food Business</option>
              </select>
            </div>

            {/* Email */}
            <div>
              <label className={labelCls + ' flex items-center gap-1.5'}><Mail className="w-3 h-3" /> Work Email</label>
              <input
                type="email"
                name="email"
                value={formData.email}
                onChange={handleChange}
                required
                placeholder="you@restaurant.com"
                className={inputCls}
              />
            </div>

            <div>
              <label className={labelCls + ' flex items-center gap-1.5'}><Lock className="w-3 h-3" /> Password</label>
              <div className="relative">
                <input
                  type={showPw ? 'text' : 'password'}
                  name="password"
                  value={formData.password}
                  onChange={handleChange}
                  required
                  minLength="8"
                  placeholder="Min. 8 chars, 1 uppercase, 1 number"
                  className={`${inputCls} pr-12`}
                  autoComplete="new-password"
                />
                <button
                  type="button"
                  onClick={() => setShowPw(v => !v)}
                  className="absolute right-3 top-1/2 -translate-y-1/2 text-stone-400 hover:text-stone-700 transition-colors"
                  aria-label={showPw ? 'Hide password' : 'Show password'}
                >
                  {showPw ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                </button>
              </div>
              <p className="mt-1.5 text-xs text-stone-400">At least 8 characters · one uppercase letter · one number</p>
            </div>

            <button
              type="submit"
              disabled={loading}
              className="w-full bg-brand-500 hover:bg-brand-600 disabled:opacity-50 disabled:cursor-not-allowed text-white font-bold py-3 rounded-xl transition-all text-sm shadow hover:shadow-md mt-1 flex items-center justify-center gap-2"
            >
              {loading ? (
                <>
                  <svg className="animate-spin w-4 h-4 text-white" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" aria-hidden="true">
                    <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
                    <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v8H4z" />
                  </svg>
                  {loadingMsg}
                </>
              ) : (
                <>
                  <Rocket className="w-4 h-4" />
                  Create Account Free
                </>
              )}
            </button>
          </form>

          <div className="mt-5 pt-5 border-t border-stone-100">
            <p className="text-center text-stone-600 text-sm font-medium">
              Already have an account?{' '}
              <Link to="/login" className="text-brand-500 hover:text-brand-600 font-bold transition-colors">
                Sign in
              </Link>
            </p>
          </div>

          <div className="mt-3 flex items-center justify-center gap-3 text-xs font-medium flex-wrap">
            <span className="text-green-600 font-bold flex items-center gap-1"><CheckCircle className="w-3 h-3" /> Free trial</span>
            <span className="text-stone-300">•</span>
            <span className="text-yellow-600 font-bold flex items-center gap-1"><CheckCircle className="w-3 h-3" /> No credit card</span>
            <span className="text-stone-300">•</span>
            <span className="text-brand-500 font-bold flex items-center gap-1"><CheckCircle className="w-3 h-3" /> Cancel anytime</span>
          </div>
        </div>

        <p className="text-center text-stone-400 text-xs mt-5 font-medium">
          <button
            onClick={() => navigate('/')}
            className="inline-flex items-center gap-1.5 text-brand-500 hover:text-brand-600 font-semibold transition-colors"
          >
            <Home className="w-3.5 h-3.5" />
            Return to homepage
          </button>
        </p>
      </div>
    </div>
  );
}
