/**
 * LoginPage — focused entry to the guided venture experience.
 * Redirects to the page the user was trying to access, or /dashboard.
 */
import React, { useState, useEffect } from "react";
import { useNavigate, useLocation, Link } from "react-router";
import { Loader2, Eye, EyeOff, ArrowLeft, ArrowUpRight } from "lucide-react";
import { useAuth } from "@/contexts/AuthContext.jsx";
import { useI18n } from "@/contexts/I18nContext.jsx";
import { markOnboardingDone } from "@/pages/OnboardingPage.jsx";
import { loadOnboardingStatus, ONBOARDING_STATUS } from "@/lib/onboardingState.js";
import {
  hasPendingWorkspaceInvitation,
  WORKSPACE_INVITATION_STORAGE_KEY,
} from "@/lib/workspaceInvitationState.js";
import apiService from "@/services/api.js";
import "./LoginPage.css";

const COPY = {
  en: {
    title: 'Welcome back.',
    intro: 'Sign in to continue building your venture, one step at a time.',
    username: 'Username or Email',
    usernamePlaceholder: 'Your username or email address',
    password: 'Password',
    passwordPlaceholder: 'Your password',
    showPassword: 'Show password',
    hidePassword: 'Hide password',
    signIn: 'Sign In',
    signingIn: 'Signing in…',
    checking: 'Checking your session…',
    required: 'Enter your username or email and password.',
    invalid: 'Invalid username or password.',
    unexpected: 'Something went wrong. Please try again.',
    newHere: 'New to Changepreneurship?',
    getStarted: 'Get started on the website',
    back: 'Back to the website',
    forgotPassword: 'Forgot password?',
    forgotTitle: 'Reset your password',
    forgotIntro: 'Enter the email address for your account and we will send a single-use reset link.',
    forgotEmailLabel: 'Email address',
    forgotEmailPlaceholder: 'you@example.com',
    forgotSend: 'Send reset link',
    forgotSending: 'Sending…',
    forgotSent: 'If an active account matches that email, a reset link has been sent.',
    forgotBack: 'Back to sign in',
    returnNote: 'After signing in, you will return to the page you wanted to open.',
    resourceNote: 'Sign in for the document centre. Your account permissions determine what you can view.',
    invitationNote: 'Sign in with the email address that received the workspace invitation.',
    language: 'Display language',
  },
  nl: {
    title: 'Welkom terug.',
    intro: 'Log in en bouw stap voor stap verder aan jouw venture.',
    username: 'Gebruikersnaam of e-mailadres',
    usernamePlaceholder: 'Je gebruikersnaam of e-mailadres',
    password: 'Wachtwoord',
    passwordPlaceholder: 'Je wachtwoord',
    showPassword: 'Wachtwoord tonen',
    hidePassword: 'Wachtwoord verbergen',
    signIn: 'Inloggen',
    signingIn: 'Bezig met inloggen…',
    checking: 'Je sessie wordt gecontroleerd…',
    required: 'Vul je gebruikersnaam of e-mailadres en wachtwoord in.',
    invalid: 'Ongeldige gebruikersnaam of ongeldig wachtwoord.',
    unexpected: 'Er ging iets mis. Probeer het opnieuw.',
    newHere: 'Nieuw bij Changepreneurship?',
    getStarted: 'Begin op de website',
    back: 'Terug naar de website',
    forgotPassword: 'Wachtwoord vergeten?',
    forgotTitle: 'Wachtwoord opnieuw instellen',
    forgotIntro: 'Vul het e-mailadres van je account in; we sturen een eenmalige herstellink.',
    forgotEmailLabel: 'E-mailadres',
    forgotEmailPlaceholder: 'naam@voorbeeld.nl',
    forgotSend: 'Herstellink verzenden',
    forgotSending: 'Verzenden…',
    forgotSent: 'Als er een actief account bij dit e-mailadres hoort, is een herstellink verzonden.',
    forgotBack: 'Terug naar inloggen',
    returnNote: 'Na het inloggen keer je terug naar de pagina die je wilde openen.',
    resourceNote: 'Log in voor toegang tot het documentencentrum. Je accountrechten bepalen welke bestanden je kunt bekijken.',
    invitationNote: 'Log in met het e-mailadres waarvoor de werkruimte-uitnodiging is bedoeld.',
    language: 'Weergavetaal',
  },
};

const LoginPage = () => {
  const navigate   = useNavigate();
  const location   = useLocation();
  const { login, isAuthenticated, isLoading: authLoading } = useAuth();
  const { locale, setLocale } = useI18n();
  const copy = COPY[locale] || COPY.en;

  const from = location.state?.from
    || (hasPendingWorkspaceInvitation(WORKSPACE_INVITATION_STORAGE_KEY)
      ? "/workspaces/invitations/accept"
      : "/dashboard");
  const notice = location.state?.notice;

  const [credentials, setCredentials] = useState({ username: "", password: "" });
  const [showPass,    setShowPass]    = useState(false);
  const [loading,     setLoading]     = useState(false);
  const [error,       setError]       = useState(null);
  const [forgotMode,  setForgotMode]  = useState(false);
  const [forgotEmail, setForgotEmail] = useState("");
  const [forgotBusy,  setForgotBusy]  = useState(false);
  const [forgotDone,  setForgotDone]  = useState(false);

  const handleForgotSubmit = async (e) => {
    e.preventDefault();
    if (!forgotEmail.trim()) return;
    setForgotBusy(true);
    await apiService.post('/auth/forgot-password', { email: forgotEmail.trim().toLowerCase() });
    setForgotBusy(false);
    setForgotDone(true);
  };

  // If already authenticated, redirect immediately
  useEffect(() => {
    // During an explicit submit, handleSubmit owns the canonical onboarding
    // check and final navigation. A second same-route redirect can interrupt
    // the invitation acceptance effect after its request already succeeded.
    if (!loading && !authLoading && isAuthenticated) {
      navigate(from, { replace: true });
    }
  }, [isAuthenticated, authLoading, from, loading, navigate]);

  const handleChange = (e) => {
    setError(null);
    setCredentials((prev) => ({ ...prev, [e.target.name]: e.target.value }));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!credentials.username.trim() || !credentials.password) {
      setError(copy.required);
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const result = await login(credentials);
      if (result.success) {
        // Company resources are independently authorized, not founder onboarding.
        if (from === '/resources') {
          navigate('/resources', { replace: true });
          return;
        }
        // P1-1: Check backend canonical onboarding state first (not localStorage bypass).
        // GET /api/v1/onboarding/state is the source of truth for whether onboarding is done.
        let onboardingDone = false;
        let onboardingStatus = ONBOARDING_STATUS.UNKNOWN;
        try {
          onboardingStatus = await loadOnboardingStatus();
          onboardingDone = onboardingStatus === ONBOARDING_STATUS.COMPLETE;
        } catch (_) {
          // Defensive fail-closed path if the status helper itself ever throws.
          // Never use the local cache as proof that onboarding is complete.
          onboardingDone = false;
          navigate(from, { replace: true });
          return;
        }
        if (onboardingStatus === ONBOARDING_STATUS.UNKNOWN) {
          // The authenticated route gate shows a retryable outage state. Never
          // misclassify an unavailable authority as destructive first-run setup.
          navigate(from, { replace: true });
          return;
        }
        if (onboardingDone) markOnboardingDone(); // sync localStorage cache

        if (onboardingDone) {
          // TASK-05: check re-entry level before routing to dashboard
          try {
            const reentryRes = await apiService.request('/v1/routing/reentry')
            if (reentryRes.success && (reentryRes.data?.inactivity_level || 0) >= 2 && from === '/dashboard') {
              navigate('/welcome-back', { replace: true })
              return
            }
          } catch (_) {}
          navigate(from, { replace: true });
          return;
        }
        // loadOnboardingStatus also checks canonical venture progress for
        // legacy/imported accounts. Reaching this branch proves both sources
        // succeeded and reported a genuine first-run state.
        const dest = (from !== '/dashboard' && from !== '/')
          ? from
          : '/onboarding';
        navigate(dest, { replace: true });
      } else {
        const msg = result.error || result.data?.message || copy.invalid;
        setError(msg.includes("401") || msg.includes("unauthorized") ? copy.invalid : msg);
      }
    } catch (err) {
      setError(err.message || copy.unexpected);
    } finally {
      setLoading(false);
    }
  };

  if (authLoading) {
    return (
      <main className="login-page" lang={locale}>
        <p className="login-loading" role="status">
          <Loader2 className="login-spinner" aria-hidden="true" />
          {copy.checking}
        </p>
      </main>
    );
  }

  return (
    <main className="login-page" lang={locale}>
      <div className="login-center">
        <div className="login-language">
          <label className="login-language-label" htmlFor="login-language">{copy.language}</label>
          <select id="login-language" value={locale} onChange={(event) => setLocale(event.target.value)}>
            <option value="en">English</option>
            <option value="nl">Nederlands</option>
          </select>
        </div>

        <div className="login-card">
          <Link to="/" className="login-brand" aria-label={`Changepreneurship — ${copy.back}`}>
            <span className="login-logo"><ArrowUpRight aria-hidden="true" /></span>
            <span className="login-brand-name">Changepreneurship</span>
          </Link>
          <p className="login-motto">Venture-building simplified.</p>
          <h1 className="login-title">{copy.title}</h1>
          <p className="login-sub" id="login-description">{copy.intro}</p>

          {from !== "/dashboard" && (
            <p className="login-return-context">
              {from === '/resources' ? copy.resourceNote
                : from === '/workspaces/invitations/accept' ? copy.invitationNote
                  : copy.returnNote}
            </p>
          )}

          {notice && (
            <div className="login-notice" role="status">{notice}</div>
          )}

          {forgotMode ? (
            <form onSubmit={handleForgotSubmit} className="login-form" aria-busy={forgotBusy}>
              <h2 className="text-base font-semibold text-white">{copy.forgotTitle}</h2>
              <p className="text-xs leading-relaxed text-slate-300">{copy.forgotIntro}</p>
              <div className="login-field">
                <label htmlFor="forgot-email" className="login-label">{copy.forgotEmailLabel}</label>
                <input
                  id="forgot-email"
                  type="email"
                  required
                  value={forgotEmail}
                  onChange={(e) => setForgotEmail(e.target.value)}
                  placeholder={copy.forgotEmailPlaceholder}
                  disabled={forgotBusy}
                  className="login-input"
                />
              </div>
              {forgotDone && (
                <div className="login-notice" role="status">{copy.forgotSent}</div>
              )}
              <button type="submit" className="login-btn" disabled={forgotBusy}>
                {forgotBusy ? copy.forgotSending : copy.forgotSend}
              </button>
              <button
                type="button"
                onClick={() => { setForgotMode(false); setForgotDone(false); }}
                className="text-xs text-cyan-300 underline underline-offset-4 hover:text-cyan-200"
              >
                {copy.forgotBack}
              </button>
            </form>
          ) : (
            <form onSubmit={handleSubmit} className="login-form" noValidate aria-describedby="login-description" aria-busy={loading}>
              <div className="login-field">
                <label htmlFor="login-username" className="login-label">{copy.username}</label>
                <input
                  id="login-username"
                  className={`login-input ${error ? "login-input-err" : ""}`}
                  type="text"
                  name="username"
                  autoComplete="username"
                  autoCapitalize="none"
                  spellCheck={false}
                  placeholder={copy.usernamePlaceholder}
                  value={credentials.username}
                  onChange={handleChange}
                  disabled={loading}
                  required
                  aria-invalid={Boolean(error)}
                  aria-describedby={error ? 'login-error' : undefined}
                />
              </div>

              <div className="login-field">
                <div className="flex items-center justify-between gap-2">
                  <label htmlFor="login-password" className="login-label">{copy.password}</label>
                  <button
                    type="button"
                    onClick={() => { setForgotMode(true); setForgotDone(false); }}
                    className="text-xs text-cyan-300 underline underline-offset-4 hover:text-cyan-200"
                  >
                    {copy.forgotPassword}
                  </button>
                </div>
                <div className="login-pass-wrap">
                  <input
                    id="login-password"
                    className={`login-input ${error ? "login-input-err" : ""}`}
                    type={showPass ? "text" : "password"}
                    name="password"
                    autoComplete="current-password"
                    placeholder={copy.passwordPlaceholder}
                    value={credentials.password}
                    onChange={handleChange}
                    disabled={loading}
                    required
                    aria-invalid={Boolean(error)}
                    aria-describedby={error ? 'login-error' : undefined}
                  />
                  <button
                    type="button"
                    className="login-eye"
                    onClick={() => setShowPass((p) => !p)}
                    disabled={loading}
                    aria-label={showPass ? copy.hidePassword : copy.showPassword}
                    aria-pressed={showPass}
                    aria-controls="login-password"
                  >
                    {showPass ? <EyeOff aria-hidden="true" /> : <Eye aria-hidden="true" />}
                  </button>
                </div>
              </div>

              {error && (
                <div className="login-error" id="login-error" role="alert">{error}</div>
              )}

              <button
                type="submit"
                className="login-btn"
                disabled={loading}
              >
                {loading
                  ? <><Loader2 className="login-spinner" aria-hidden="true" />{copy.signingIn}</>
                  : copy.signIn}
              </button>
            </form>
          )}

          <div className="login-footer">
            <Link to="/privacy-notice" className="underline">{locale === 'nl' ? 'Privacyinformatie' : 'Privacy information'}</Link>
            <p>{copy.newHere}</p>
            <Link to="/" className="login-btn login-btn-secondary">{copy.getStarted}</Link>
          </div>
        </div>

        <Link to="/" className="login-back"><ArrowLeft aria-hidden="true" />{copy.back}</Link>
      </div>
    </main>
  );
};

export default LoginPage;
