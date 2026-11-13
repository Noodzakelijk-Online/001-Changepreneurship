import React, { useEffect, useRef, useState } from 'react';
import { Link, useSearchParams } from 'react-router';
import { AlertTriangle, CheckCircle2, Loader2, MailCheck } from 'lucide-react';
import apiService from '../services/api.js';
import { useAuth } from '../contexts/AuthContext.jsx';
import { useI18n } from '../contexts/I18nContext.jsx';
import { trackFunnelEvent } from '../lib/funnelTelemetry.js';

export default function VerifyEmailPage() {
  const [searchParams] = useSearchParams();
  const token = (searchParams.get('token') || '').trim();
  const { isAuthenticated, retrySessionVerification } = useAuth();
  const { locale } = useI18n();
  const isNl = locale === 'nl';

  const [state, setState] = useState(token ? 'verifying' : 'missing');
  const [grantedCredits, setGrantedCredits] = useState(0);
  const [error, setError] = useState('');
  const attemptedRef = useRef(false);

  useEffect(() => {
    if (!token || attemptedRef.current) return;
    attemptedRef.current = true;
    (async () => {
      const res = await apiService.post('/auth/verify-email', { token });
      if (res?.success && res.data?.email_verified) {
        setGrantedCredits(Number(res.data?.starter_credits_granted || 0));
        setState('verified');
        trackFunnelEvent('email_verified', isNl ? 'nl' : 'en');
        if (isAuthenticated && retrySessionVerification) {
          await retrySessionVerification();
        }
      } else {
        setError(res?.error || (isNl ? 'Verificatielink is ongeldig of verlopen.' : 'Verification link is invalid or expired.'));
        setState('error');
      }
    })();
  }, [isAuthenticated, isNl, retrySessionVerification, token]);

  return (
    <main className="flex min-h-screen items-center justify-center bg-[#04070f] px-4 py-12 text-white">
      <section className="w-full max-w-md rounded-2xl border border-white/10 bg-white/[0.04] p-7 text-center">
        <div className="mx-auto mb-4 flex h-12 w-12 items-center justify-center rounded-2xl border border-cyan-300/30 bg-cyan-300/10 text-cyan-200">
          {state === 'verifying' ? (
            <Loader2 className="h-6 w-6 animate-spin" aria-hidden="true" />
          ) : state === 'verified' ? (
            <CheckCircle2 className="h-6 w-6 text-emerald-300" aria-hidden="true" />
          ) : state === 'missing' ? (
            <MailCheck className="h-6 w-6" aria-hidden="true" />
          ) : (
            <AlertTriangle className="h-6 w-6 text-amber-300" aria-hidden="true" />
          )}
        </div>

        {state === 'verifying' && (
          <>
            <h1 className="text-xl font-bold">{isNl ? 'E-mailadres verifiëren…' : 'Verifying your email…'}</h1>
            <p className="mt-2 text-sm text-slate-300">
              {isNl ? 'Een moment geduld.' : 'Just a moment while we confirm your link.'}
            </p>
          </>
        )}

        {state === 'verified' && (
          <>
            <h1 className="text-2xl font-bold">
              {isNl ? 'E-mailadres geverifieerd' : 'Email address verified'}
            </h1>
            <p className="mt-3 text-sm leading-relaxed text-slate-300">
              {grantedCredits > 0
                ? (isNl
                    ? `Je account is geverifieerd en er zijn ${grantedCredits} startercredits bijgeschreven.`
                    : `Your email is verified and ${grantedCredits} starter Venture Credits have been credited to your account.`)
                : (isNl
                    ? 'Je e-mailadres is geverifieerd.'
                    : 'Your email address is verified.')}
            </p>
            <Link
              to={isAuthenticated ? '/dashboard' : '/login'}
              className="mt-6 inline-flex items-center justify-center rounded-lg bg-cyan-400 px-5 py-2.5 text-sm font-semibold text-slate-950 hover:bg-cyan-300"
            >
              {isAuthenticated
                ? (isNl ? 'Ga naar dashboard' : 'Open dashboard')
                : (isNl ? 'Inloggen' : 'Sign in')}
            </Link>
          </>
        )}

        {(state === 'missing' || state === 'error') && (
          <>
            <h1 className="text-xl font-bold">
              {isNl ? 'Verificatie niet gelukt' : 'Could not verify email'}
            </h1>
            <p className="mt-2 text-sm text-slate-300">
              {state === 'missing'
                ? (isNl ? 'De verificatietoken ontbreekt in deze link.' : 'No verification token was included in this URL.')
                : error}
            </p>
            <Link
              to={isAuthenticated ? '/dashboard' : '/login'}
              className="mt-6 inline-flex items-center justify-center rounded-lg border border-white/20 px-4 py-2 text-sm font-semibold text-white hover:bg-white/10"
            >
              {isAuthenticated ? (isNl ? 'Terug naar dashboard' : 'Back to dashboard') : (isNl ? 'Naar inloggen' : 'Back to sign in')}
            </Link>
          </>
        )}
      </section>
    </main>
  );
}
