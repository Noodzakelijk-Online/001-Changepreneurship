import React, { useState } from 'react';
import { Link } from 'react-router';
import { useAuth } from '../../contexts/AuthContext';
import { ArrowUpRight } from 'lucide-react';
import { useI18n } from '../../contexts/I18nContext.jsx';

const RegisterForm = ({ onSwitchToLogin, onClose }) => {
  const { register } = useAuth();
  const { t, locale } = useI18n();
  const copy = locale === 'nl'
    ? {
        failed: 'Registreren is niet gelukt. Controleer je gegevens en probeer het opnieuw.',
        usernameHint: 'Kies een gebruikersnaam van minimaal 3 tekens.',
        emailPlaceholder: 'naam@voorbeeld.nl',
        accountNote: 'Je gegevens worden gebruikt om je account aan te maken.',
        privacy: 'Privacyinformatie',
      }
    : {
        failed: 'Registration failed. Check your details and try again.',
        usernameHint: 'Choose a username with at least 3 characters.',
        emailPlaceholder: 'name@example.com',
        accountNote: 'Your details are used to create your account.',
        privacy: 'Privacy information',
      };
  const [formData, setFormData] = useState({
    username: '',
    email: '',
    password: '',
    confirmPassword: ''
  });
  const [errors, setErrors] = useState({});
  const [isLoading, setIsLoading] = useState(false);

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
      newErrors.username = t('auth.register.usernameRequired');
    } else if (formData.username.trim().length < 3) {
      newErrors.username = t('auth.register.usernameLength');
    }

    if (!formData.email.trim()) {
      newErrors.email = t('auth.register.emailRequired');
    } else if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(formData.email)) {
      newErrors.email = t('auth.register.emailInvalid');
    }

    if (!formData.password) {
      newErrors.password = t('auth.register.passwordRequired');
    } else if (formData.password.length < 8) {
      newErrors.password = t('auth.register.passwordLength');
    } else if (!/(?=.*[a-zA-Z])(?=.*\d)/.test(formData.password)) {
      newErrors.password = t('auth.register.passwordFormat');
    }

    if (!formData.confirmPassword) {
      newErrors.confirmPassword = t('auth.register.confirmRequired');
    } else if (formData.password !== formData.confirmPassword) {
      newErrors.confirmPassword = t('auth.register.passwordMismatch');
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
      const form = e.currentTarget;
      const firstInvalid = Object.keys(validationErrors)[0];
      requestAnimationFrame(() => form.elements.namedItem(firstInvalid)?.focus());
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

      <h2 id="register-dialog-title" className="login-title">{t('auth.register.title')}</h2>
      <p id="register-dialog-description" className="login-sub">{t('auth.register.subtitle')}</p>

      {errors.general && (
        <div id="modal-register-error" className="login-error" role="alert">{errors.general}</div>
      )}

      <form onSubmit={handleSubmit} noValidate className="login-form">
        <div className="login-field">
          <label htmlFor="username" className="login-label">{t('auth.register.username')}</label>
          <input
            type="text" id="username" name="username" autoComplete="username"
            autoCapitalize="none" spellCheck={false}
            value={formData.username} onChange={handleChange}
            className="login-input" required minLength={3}
            aria-invalid={Boolean(errors.username)}
            aria-describedby={errors.username ? 'register-username-error' : 'register-username-hint'}
            placeholder={t('auth.register.usernamePlaceholder')} disabled={isLoading}
          />
          {errors.username
            ? <p id="register-username-error" className="login-field-error" role="alert">{errors.username}</p>
            : <p id="register-username-hint" className="login-hint">{copy.usernameHint}</p>}
        </div>

        <div className="login-field">
          <label htmlFor="email" className="login-label">{t('auth.register.email')}</label>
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
          <label htmlFor="password" className="login-label">{t('auth.register.password')}</label>
          <input
            type="password" id="password" name="password" autoComplete="new-password"
            value={formData.password} onChange={handleChange}
            className="login-input" required minLength={8}
            aria-invalid={Boolean(errors.password)}
            aria-describedby={errors.password ? 'register-password-error register-password-hint' : 'register-password-hint'}
            placeholder="••••••••" disabled={isLoading}
          />
          {errors.password && <p id="register-password-error" className="login-field-error" role="alert">{errors.password}</p>}
          <p id="register-password-hint" className="login-hint">{t('auth.register.passwordHint')}</p>
        </div>

        <div className="login-field">
          <label htmlFor="confirmPassword" className="login-label">{t('auth.register.confirmPassword')}</label>
          <input
            type="password" id="confirmPassword" name="confirmPassword" autoComplete="new-password"
            value={formData.confirmPassword} onChange={handleChange}
            className="login-input" required
            aria-invalid={Boolean(errors.confirmPassword)}
            aria-describedby={errors.confirmPassword ? 'register-confirm-error' : undefined}
            placeholder="••••••••" disabled={isLoading}
          />
          {errors.confirmPassword && <p id="register-confirm-error" className="login-field-error" role="alert">{errors.confirmPassword}</p>}
        </div>

        <Link to="/privacy-notice" className="login-link">{copy.privacy}</Link>
        <button
          type="submit" disabled={isLoading}
          className="login-btn"
        >
          {isLoading ? (
            <>
              <svg className="animate-spin -ml-1 mr-3 h-4 w-4 text-white" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24">
                <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"></circle>
                <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
              </svg>
              {t('auth.register.submitting')}
            </>
          ) : t('auth.register.submit')}
        </button>
        <p className="login-hint">{copy.accountNote}</p>
      </form>

      <p className="login-footer">
        {t('auth.register.haveAccount')}{' '}
        <button type="button" onClick={onSwitchToLogin} className="login-back">
          {t('auth.register.signIn')}
        </button>
      </p>
    </div>
  );
};

export default RegisterForm;
