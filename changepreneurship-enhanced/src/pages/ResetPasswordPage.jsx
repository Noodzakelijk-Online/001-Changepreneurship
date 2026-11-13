import React, { useState } from 'react';
import { Link, useSearchParams } from 'react-router';
import { ArrowLeft, CheckCircle2, Lock } from 'lucide-react';
import apiService from '../services/api.js';
import { useI18n } from '../contexts/I18nContext.jsx';

const PASSWORD_POLICY = /^(?=.*[A-Z])(?=.*\d)(?=.*[!@#$%^&*()_+\-=[\]{};':"\\|,.<>/?`~]).{12,}$/;

export default function ResetPasswordPage() {
  const [searchParams] = useSearchParams();
  const token = (searchParams.get('token') || '').trim();
  const { locale } = useI18n();
  const isNl = locale === 'nl';

  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');
  const [done, setDone] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    if (!token) {
      setError(isNl ? 'Hersteltoken ontbreekt in de URL.' : 'Reset token is missing from the link.');
      return;
    }
    if (!PASSWORD_POLICY.test(password)) {
      setError(
        isNl
          ? 'Gebruik minimaal 12 tekens met een hoofdletter, cijfer en speciaal teken.'
          : 'Password must be at least 12 characters with an uppercase letter, number, and special character.',
      );
      return;
    }
    if (password !== confirmPassword) {
      setError(isNl ? 'De wachtwoorden komen niet overeen.' : 'Passwords do not match.');
      return;
    }
    setSubmitting(true);
    const res = await apiService.post('/auth/reset-password', { token, password });
    setSubmitting(false);
    if (res?.success) {
      setDone(true);
    } else {
      setError(res?.error || (isNl ? 'Kon wachtwoord niet resetten.' : 'Could not reset password.'));
    }
  };

  return (
    <main className="flex min-h-screen items-center justify-center bg-[#04070f] px-4 py-12 text-white">
      <section className="w-full max-w-md rounded-2xl border border-white/10 bg-white/[0.04] p-7">
        <div className="mb-4 inline-flex h-10 w-10 items-center justify-center rounded-xl border border-cyan-300/30 bg-cyan-300/10 text-cyan-200">
          <Lock className="h-5 w-5" aria-hidden="true" />
        </div>
        <h1 className="text-2xl font-bold">
          {isNl ? 'Nieuw wachtwoord instellen' : 'Set a new password'}
        </h1>
        <p className="mt-2 text-sm text-slate-300">
          {isNl
            ? 'Kies een sterk wachtwoord voor je Changepreneurship-account. Bestaande sessies worden uitgelogd.'
            : 'Choose a strong password for your Changepreneurship account. Prior active sessions will be signed out.'}
        </p>

        {done ? (
          <div className="mt-6 rounded-xl border border-emerald-400/30 bg-emerald-500/10 p-4 text-sm text-emerald-100">
            <div className="flex items-center gap-2 font-semibold">
              <CheckCircle2 className="h-4 w-4 text-emerald-300" aria-hidden="true" />
              {isNl ? 'Wachtwoord bijgewerkt' : 'Password updated'}
            </div>
            <p className="mt-2 text-xs text-emerald-200/90">
              {isNl
                ? 'Je kunt nu opnieuw inloggen met je nieuwe wachtwoord.'
                : 'You can now sign in with your new password.'}
            </p>
            <Link
              to="/login"
              className="mt-4 inline-flex items-center gap-2 rounded-lg bg-cyan-400 px-4 py-2 text-xs font-semibold text-slate-950 hover:bg-cyan-300"
            >
              {isNl ? 'Naar inloggen' : 'Sign in'}
            </Link>
          </div>
        ) : (
          <form onSubmit={handleSubmit} className="mt-6 space-y-4">
            {error && (
              <div role="alert" className="rounded-lg border border-red-400/40 bg-red-500/10 px-3 py-2 text-xs text-red-200">
                {error}
              </div>
            )}
            <div>
              <label htmlFor="reset-password" className="block text-xs font-medium text-slate-200">
                {isNl ? 'Nieuw wachtwoord' : 'New password'}
              </label>
              <input
                id="reset-password"
                type="password"
                required
                minLength={12}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                disabled={submitting}
                className="mt-1.5 w-full rounded-lg border border-white/15 bg-slate-950 px-3 py-2.5 text-sm text-white outline-none focus:border-cyan-300"
              />
            </div>
            <div>
              <label htmlFor="reset-password-confirm" className="block text-xs font-medium text-slate-200">
                {isNl ? 'Bevestig nieuw wachtwoord' : 'Confirm new password'}
              </label>
              <input
                id="reset-password-confirm"
                type="password"
                required
                minLength={12}
                value={confirmPassword}
                onChange={(e) => setConfirmPassword(e.target.value)}
                disabled={submitting}
                className="mt-1.5 w-full rounded-lg border border-white/15 bg-slate-950 px-3 py-2.5 text-sm text-white outline-none focus:border-cyan-300"
              />
            </div>
            <button
              type="submit"
              disabled={submitting}
              className="w-full rounded-lg bg-cyan-400 px-4 py-2.5 text-sm font-semibold text-slate-950 hover:bg-cyan-300 disabled:opacity-50"
            >
              {submitting
                ? (isNl ? 'Opslaan…' : 'Updating…')
                : (isNl ? 'Wachtwoord opslaan' : 'Save new password')}
            </button>
          </form>
        )}

        <Link to="/login" className="mt-6 inline-flex items-center gap-1.5 text-xs text-slate-300 hover:text-white">
          <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
          {isNl ? 'Terug naar inloggen' : 'Back to sign in'}
        </Link>
      </section>
    </main>
  );
}
