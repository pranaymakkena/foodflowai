import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { forgotPassword } from '../api/api';
import { parseApiError } from '../api/api';

export default function ForgotPassword() {
  const [email, setEmail] = useState('');
  const [loading, setLoading] = useState(false);
  const [sent, setSent] = useState(false);
  const [devToken, setDevToken] = useState(null);
  const [error, setError] = useState('');

  const handleSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);
    setError('');
    try {
      const res = await forgotPassword(email.trim().toLowerCase());
      setSent(true);
      // In development the API returns the token directly
      if (res.data?.dev_token) {
        setDevToken(res.data.dev_token);
      }
    } catch (err) {
      setError(parseApiError(err, 'Failed to send reset email. Please try again.'));
    } finally {
      setLoading(false);
    }
  };

  if (sent) {
    return (
      <div className="min-h-screen bg-slate-50 flex items-center justify-center px-4">
        <div className="bg-white rounded-2xl shadow-sm border border-slate-100 p-8 w-full max-w-md text-center">
          <div className="text-5xl mb-4">📧</div>
          <h1 className="text-2xl font-black text-slate-900 mb-2">Check your email</h1>
          <p className="text-slate-500 mb-6">
            If <span className="font-semibold text-slate-700">{email}</span> is registered,
            you'll receive a password reset link shortly.
          </p>
          {devToken && (
            <div className="bg-amber-50 border border-amber-200 rounded-xl p-4 mb-6 text-left">
              <p className="text-xs font-bold text-amber-800 mb-1">🛠 Development mode — token:</p>
              <code className="text-xs text-amber-700 break-all">{devToken}</code>
              <p className="text-xs text-amber-600 mt-2">
                Use this at: <Link to={`/reset-password?token=${devToken}`} className="underline">/reset-password</Link>
              </p>
            </div>
          )}
          <Link to="/login" className="text-orange-600 font-semibold hover:underline text-sm">
            ← Back to sign in
          </Link>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-slate-50 flex items-center justify-center px-4">
      <div className="bg-white rounded-2xl shadow-sm border border-slate-100 p-8 w-full max-w-md">
        {/* Logo */}
        <div className="text-center mb-8">
          <Link to="/" className="inline-flex items-center gap-2">
            <span className="text-2xl">🍽️</span>
            <span className="text-xl font-black text-slate-900">FoodFlow AI</span>
          </Link>
        </div>

        <h1 className="text-2xl font-black text-slate-900 mb-1">Forgot your password?</h1>
        <p className="text-slate-500 text-sm mb-6">
          Enter your business email and we'll send you a reset link.
        </p>

        {error && (
          <div className="bg-red-50 border border-red-200 rounded-xl p-3 mb-4">
            <p className="text-sm text-red-700 font-medium">{error}</p>
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="block text-sm font-semibold text-slate-700 mb-1">
              Business email
            </label>
            <input
              type="email"
              value={email}
              onChange={e => setEmail(e.target.value)}
              placeholder="you@restaurant.com"
              required
              className="w-full border border-slate-200 rounded-xl px-4 py-3 text-slate-900 placeholder-slate-400 focus:outline-none focus:border-orange-400 focus:ring-2 focus:ring-orange-100 text-sm"
            />
          </div>

          <button
            type="submit"
            disabled={loading || !email.trim()}
            className="w-full bg-orange-500 hover:bg-orange-600 disabled:opacity-50 text-white font-bold py-3 rounded-xl transition-colors"
          >
            {loading ? 'Sending…' : 'Send reset link'}
          </button>
        </form>

        <p className="text-center text-sm text-slate-500 mt-6">
          Remember your password?{' '}
          <Link to="/login" className="text-orange-600 font-semibold hover:underline">
            Sign in
          </Link>
        </p>
      </div>
    </div>
  );
}
