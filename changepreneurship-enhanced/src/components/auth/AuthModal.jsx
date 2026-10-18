import React, { useState, useEffect, useRef } from 'react';
import { useLocation, useNavigate } from 'react-router';
import { ArrowLeft, X } from 'lucide-react';
import { useI18n } from '../../contexts/I18nContext.jsx';
import { canonicalInternalPath } from '../../lib/internalNavigation.js';
import { hasPendingWorkspaceInvitation, WORKSPACE_INVITATION_STORAGE_KEY } from '../../lib/workspaceInvitationState.js';
import LoginForm from './LoginForm';
import RegisterForm from './RegisterForm';
import { useI18n } from '../../contexts/I18nContext.jsx';

const AuthModal = ({ isOpen, onClose, initialMode = 'login' }) => {
  const { t } = useI18n();
  const [mode, setMode] = useState(initialMode);
  const dialogRef = useRef(null);
  const closeRef = useRef(null);
  const navigate = useNavigate();
  const location = useLocation();
  const { locale, setLocale } = useI18n();
  const copy = locale === 'nl'
    ? { close: 'Inlogvenster sluiten', back: 'Terug naar de website', language: 'Weergavetaal' }
    : { close: 'Close authentication dialog', back: 'Back to the website', language: 'Display language' };

  const handleAuthenticated = () => {
    const requested = canonicalInternalPath(location.state?.from);
    const requestedPage = requested?.split(/[?#]/)[0];
    const destination = requested && !['/', '/login'].includes(requestedPage)
      ? requested
      : hasPendingWorkspaceInvitation(WORKSPACE_INVITATION_STORAGE_KEY)
        ? '/workspaces/invitations/accept'
        : '/dashboard';
    onClose();
    // Only an explicit successful sign-in or registration enters the app.
    // OnboardingGate checks canonical server state; the modal never marks
    // onboarding complete or bypasses the separate resource/invitation gates.
    navigate(destination, { replace: true });
  };

  const switchMode = (nextMode) => {
    setMode(nextMode);
    closeRef.current?.focus();
  };

  useEffect(() => {
    setMode(initialMode);
  }, [initialMode]);

  useEffect(() => {
    if (!isOpen) return undefined;

    const handleKeyDown = (event) => {
      if (event.key === 'Escape') onClose();
    };

    document.addEventListener('keydown', handleKeyDown);
    return () => document.removeEventListener('keydown', handleKeyDown);
  }, [isOpen, onClose]);

  useEffect(() => {
    if (!isOpen) return undefined;
    const previouslyFocused = document.activeElement;
    const previousOverflow = document.body.style.overflow;
    const isolated = [];
    // Isolate siblings along the ancestor path without hiding the dialog itself.
    // Preserve the original states for nested layouts and existing overlays.
    let branch = dialogRef.current;
    while (branch?.parentElement) {
      for (const sibling of branch.parentElement.children) {
        if (sibling !== branch && sibling instanceof HTMLElement) {
          isolated.push({ element: sibling, inert: sibling.inert });
          sibling.inert = true;
        }
      }
      if (branch.parentElement === document.body) break;
      branch = branch.parentElement;
    }
    document.body.style.overflow = 'hidden';
    closeRef.current?.focus();
    return () => {
      isolated.forEach(({ element, inert }) => { element.inert = inert; });
      document.body.style.overflow = previousOverflow;
      if (previouslyFocused instanceof HTMLElement && previouslyFocused.isConnected) previouslyFocused.focus();
    };
  }, [isOpen]);

  const containFocus = (event) => {
    if (event.key !== 'Tab') return;
    const dialog = dialogRef.current;
    const focusable = [...dialog.querySelectorAll('button:not(:disabled), a[href], input:not(:disabled), select:not(:disabled), textarea:not(:disabled), [tabindex]:not([tabindex="-1"])')]
      .filter(element => element.tabIndex >= 0 && element.getClientRects().length > 0);
    const first = focusable[0];
    const last = focusable[focusable.length - 1];
    if (!first) { event.preventDefault(); dialog.focus(); return; }
    if (event.shiftKey && (document.activeElement === first || !dialog.contains(document.activeElement))) {
      event.preventDefault(); last.focus();
    } else if (!event.shiftKey && (document.activeElement === last || !dialog.contains(document.activeElement))) {
      event.preventDefault(); first.focus();
    }
  };

  if (!isOpen) return null;

  return (
    <div
      className="auth-overlay"
      lang={locale}
      onClick={(e) => { if (e.target === e.currentTarget) onClose(); }}
    >
      <div
        ref={dialogRef}
        tabIndex={-1}
        onKeyDown={containFocus}
        className="auth-dialog"
        role="dialog"
        aria-modal="true"
        aria-labelledby={`${mode}-dialog-title`}
        aria-describedby={`${mode}-dialog-description`}
      >
        <button
          ref={closeRef}
          type="button"
          onClick={onClose}
          aria-label={t('auth.dialog.close')}
          className="absolute top-4 right-4 text-gray-600 hover:text-white transition-colors p-1.5 rounded-lg hover:bg-white/5"
        >
          <X aria-hidden="true" />
        </button>

        {mode === 'login' ? (
          <LoginForm onSwitchToRegister={() => switchMode('register')} onClose={handleAuthenticated} />
        ) : (
          <RegisterForm onSwitchToLogin={() => switchMode('login')} onClose={handleAuthenticated} />
        )}
        <button className="login-back" type="button" onClick={onClose}>
          <ArrowLeft aria-hidden="true" />{copy.back}
        </button>
        <div className="login-language">
          <label htmlFor="auth-language">{copy.language}</label>
          <select id="auth-language" value={locale} onChange={(event) => setLocale(event.target.value)}>
            <option value="en">English</option>
            <option value="nl">Nederlands</option>
          </select>
        </div>
      </div>
    </div>
  );
};

export default AuthModal;
