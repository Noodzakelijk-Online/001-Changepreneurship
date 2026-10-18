import React, { useState } from 'react';
import { useAuth } from '../../contexts/AuthContext';
import { useI18n } from '../../contexts/I18nContext.jsx';
import { ArrowUpRight, Eye, EyeOff, Loader2 } from 'lucide-react';

const COPY = {
  en: {
    title: 'Start with your idea.',
    intro: 'Create your free account. We will help you find your starting point, then guide you step by step.',
    username: 'Username',
    usernamePlaceholder: 'Choose a username',
    usernameHint: 'At least 3 characters.',
    email: 'Email address',
    emailPlaceholder: 'Your email address',
    password: 'Password',
    passwordPlaceholder: 'Choose a password',
    confirmPassword: 'Confirm password',
    confirmPlaceholder: 'Enter your password again',
    passwordHint: 'At least 8 characters, including a letter and a number.',
    showPassword: 'Show password',
    hidePassword: 'Hide password',
    showConfirmation: 'Show password confirmation',
    hideConfirmation: 'Hide password confirmation',
    usernameRequired: 'Enter a username.',
    usernameTooShort: 'Your username must be at least 3 characters.',
    emailRequired: 'Enter your email address.',
    emailInvalid: 'Enter a valid email address.',
    passwordRequired: 'Enter a password.',
    passwordTooShort: 'Your password must be at least 8 characters.',
    passwordCharacters: 'Use at least one letter and one number.',
    confirmationRequired: 'Enter your password again.',
    confirmationMismatch: 'The passwords do not match.',
    failed: 'Your account could not be created. Please try again.',
    submit: 'Create free account',
    creating: 'Creating your account…',
    existing: 'Already have an account?',
    signIn: 'Sign In',
    free: 'No credit card required. Optional paid services are separate.',
  },
  nl: {
    title: 'Begin met jouw idee.',
    intro: 'Maak je gratis account aan. We helpen je jouw startpunt te vinden en begeleiden je stap voor stap.',
    username: 'Gebruikersnaam',
    usernamePlaceholder: 'Kies een gebruikersnaam',
    usernameHint: 'Minimaal 3 tekens.',
    email: 'E-mailadres',
    emailPlaceholder: 'Je e-mailadres',
    password: 'Wachtwoord',
    passwordPlaceholder: 'Kies een wachtwoord',
    confirmPassword: 'Bevestig je wachtwoord',
    confirmPlaceholder: 'Vul je wachtwoord opnieuw in',
    passwordHint: 'Minimaal 8 tekens, met een letter en een cijfer.',
    showPassword: 'Wachtwoord tonen',
    hidePassword: 'Wachtwoord verbergen',
    showConfirmation: 'Wachtwoordbevestiging tonen',
    hideConfirmation: 'Wachtwoordbevestiging verbergen',
    usernameRequired: 'Vul een gebruikersnaam in.',
    usernameTooShort: 'Je gebruikersnaam moet minimaal 3 tekens bevatten.',
    emailRequired: 'Vul je e-mailadres in.',
    emailInvalid: 'Vul een geldig e-mailadres in.',
    passwordRequired: 'Vul een wachtwoord in.',
    passwordTooShort: 'Je wachtwoord moet minimaal 8 tekens bevatten.',
    passwordCharacters: 'Gebruik minimaal één letter en één cijfer.',
    confirmationRequired: 'Vul je wachtwoord opnieuw in.',
    confirmationMismatch: 'De wachtwoorden komen niet overeen.',
    failed: 'Je account kon niet worden aangemaakt. Probeer het opnieuw.',
    submit: 'Gratis account aanmaken',
    creating: 'Je account wordt aangemaakt…',
    existing: 'Heb je al een account?',
    signIn: 'Inloggen',
    free: 'Geen betaalkaart nodig. Optionele betaalde diensten staan hier los van.',
  },
};

const RegisterForm = ({ onSwitchToLogin, onClose }) => {
  const { register } = useAuth();
  const { locale } = useI18n();
  const copy = COPY[locale] || COPY.en;
  const [formData, setFormData] = useState({
    username: '',
    email: '',
    password: '',
    confirmPassword: ''
  });
  const [errors, setErrors] = useState({});
  const [isLoading, setIsLoading] = useState(false);
  const [showPassword, setShowPassword] = useState(false);
  const [showConfirmation, setShowConfirmation] = useState(false);

  const handleChange = (e) => {
    const { name, value } = e.target;
    setFormData(prev => ({ ...prev, [name]: value }));
    if (errors[name]) {
      setErrors(prev => ({ ...prev, [name]: '' }));
    }
  };

  const validateForm = () => {
    const newErrors = {};
    if (!formData.username.trim()) {
      newErrors.username = copy.usernameRequired;
    } else if (formData.username.length < 3) {
      newErrors.username = copy.usernameTooShort;
    }

    if (!formData.email.trim()) {
      newErrors.email = copy.emailRequired;
    } else if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(formData.email)) {
      newErrors.email = copy.emailInvalid;
    }

    if (!formData.password) {
      newErrors.password = copy.passwordRequired;
    } else if (formData.password.length < 8) {
      newErrors.password = copy.passwordTooShort;
    } else if (!/(?=.*[a-zA-Z])(?=.*\d)/.test(formData.password)) {
      newErrors.password = copy.passwordCharacters;
    }

    if (!formData.confirmPassword) {
      newErrors.confirmPassword = copy.confirmationRequired;
    } else if (formData.password !== formData.confirmPassword) {
      newErrors.confirmPassword = copy.confirmationMismatch;
    }
    return newErrors;
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setIsLoading(true);
    setErrors({});

    const validationErrors = validateForm();
    if (Object.keys(validationErrors).length > 0) {
      setErrors(validationErrors);
      setIsLoading(false);
      return;
    }

    try {
      const result = await register({
        username: formData.username.trim(),
        email: formData.email.trim().toLowerCase(),
        password: formData.password
      });
      if (result.success) {
        onClose();
      } else {
        setErrors({ general: result.error || copy.failed });
      }
    } catch (error) {
      setErrors({ general: error.message || copy.failed });
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="auth-form">
      <div className="login-brand">
        <span className="login-logo"><ArrowUpRight aria-hidden="true" /></span>
        <span className="login-brand-name">Changepreneurship</span>
      </div>
      <p className="login-motto">Venture-building simplified.</p>
      <h2 id="register-dialog-title" className="login-title">{copy.title}</h2>
      <p id="register-dialog-description" className="login-sub">{copy.intro}</p>

      {errors.general && (
        <div id="modal-register-error" className="login-error" role="alert">{errors.general}</div>
      )}

      <form onSubmit={handleSubmit} className="login-form" noValidate aria-busy={isLoading} aria-describedby={errors.general ? 'modal-register-error' : undefined}>
        <div className="login-field">
          <label htmlFor="username" className="login-label">{copy.username}</label>
          <input
            type="text" id="username" name="username" autoComplete="username"
            autoCapitalize="none" spellCheck={false}
            value={formData.username} onChange={handleChange}
            className="login-input" placeholder={copy.usernamePlaceholder}
            disabled={isLoading} required
            aria-invalid={Boolean(errors.username)}
            aria-describedby={errors.username ? 'register-username-error' : 'register-username-hint'}
          />
          {errors.username
            ? <p id="register-username-error" className="login-field-error" role="alert">{errors.username}</p>
            : <p id="register-username-hint" className="login-hint">{copy.usernameHint}</p>}
        </div>

        <div className="login-field">
          <label htmlFor="email" className="login-label">{copy.email}</label>
          <input
            type="email" id="email" name="email" autoComplete="email"
            autoCapitalize="none" spellCheck={false}
            value={formData.email} onChange={handleChange}
            className="login-input" placeholder={copy.emailPlaceholder}
            disabled={isLoading} required
            aria-invalid={Boolean(errors.email)}
            aria-describedby={errors.email ? 'register-email-error' : undefined}
          />
          {errors.email && <p id="register-email-error" className="login-field-error" role="alert">{errors.email}</p>}
        </div>

        <div className="login-field">
          <label htmlFor="password" className="login-label">{copy.password}</label>
          <div className="login-pass-wrap">
            <input
              type={showPassword ? 'text' : 'password'} id="password" name="password"
              autoComplete="new-password"
              value={formData.password} onChange={handleChange}
              className="login-input" placeholder={copy.passwordPlaceholder}
              disabled={isLoading} required
              aria-invalid={Boolean(errors.password)}
              aria-describedby={errors.password ? 'register-password-error register-password-hint' : 'register-password-hint'}
            />
            <button
              type="button" className="login-eye" disabled={isLoading}
              onClick={() => setShowPassword((previous) => !previous)}
              aria-label={showPassword ? copy.hidePassword : copy.showPassword}
              aria-pressed={showPassword} aria-controls="password"
            >
              {showPassword ? <EyeOff aria-hidden="true" /> : <Eye aria-hidden="true" />}
            </button>
          </div>
          <p id="register-password-hint" className="login-hint">{copy.passwordHint}</p>
          {errors.password && <p id="register-password-error" className="login-field-error" role="alert">{errors.password}</p>}
        </div>

        <div className="login-field">
          <label htmlFor="confirmPassword" className="login-label">{copy.confirmPassword}</label>
          <div className="login-pass-wrap">
            <input
              type={showConfirmation ? 'text' : 'password'} id="confirmPassword" name="confirmPassword"
              autoComplete="new-password"
              value={formData.confirmPassword} onChange={handleChange}
              className="login-input" placeholder={copy.confirmPlaceholder}
              disabled={isLoading} required
              aria-invalid={Boolean(errors.confirmPassword)}
              aria-describedby={errors.confirmPassword ? 'register-confirmation-error' : undefined}
            />
            <button
              type="button" className="login-eye" disabled={isLoading}
              onClick={() => setShowConfirmation((previous) => !previous)}
              aria-label={showConfirmation ? copy.hideConfirmation : copy.showConfirmation}
              aria-pressed={showConfirmation} aria-controls="confirmPassword"
            >
              {showConfirmation ? <EyeOff aria-hidden="true" /> : <Eye aria-hidden="true" />}
            </button>
          </div>
          {errors.confirmPassword && <p id="register-confirmation-error" className="login-field-error" role="alert">{errors.confirmPassword}</p>}
        </div>

        <p className="login-hint">
          <a href="/privacy-notice" target="_blank" rel="noopener noreferrer" className="underline">
            {locale === 'nl' ? 'Lees de privacyinformatie vóór registratie (nieuw tabblad).' : 'Read the privacy information before registering (new tab).'}
          </a>
        </p>
        <button type="submit" disabled={isLoading} className="login-btn">
          {isLoading && <Loader2 className="login-spinner" aria-hidden="true" />}
          {isLoading ? copy.creating : copy.submit}
        </button>
        <p className="login-hint">{copy.free}</p>
      </form>

      <div className="login-footer">
        <p>{copy.existing}</p>
        <button type="button" onClick={onSwitchToLogin} disabled={isLoading} className="login-btn login-btn-secondary">
          {copy.signIn}
        </button>
      </div>
    </div>
  );
};

export default RegisterForm;
