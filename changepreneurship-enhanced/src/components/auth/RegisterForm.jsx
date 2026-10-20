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
    } else if (formData.username.length < 3) {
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

      <h2 id="register-dialog-title" className="text-2xl font-bold text-white text-center mb-1">{t('auth.register.title')}</h2>
      <p className="text-gray-500 text-sm text-center mb-8">{t('auth.register.subtitle')}</p>

      {errors.general && (
        <div id="modal-register-error" className="login-error" role="alert">{errors.general}</div>
      )}

      <form onSubmit={handleSubmit} className="space-y-4">
        <div>
          <label htmlFor="username" className="block text-xs font-medium text-gray-400 mb-1.5 uppercase tracking-wider">{t('auth.register.username')}</label>
          <input
            type="text" id="username" name="username" autoComplete="username"
            autoCapitalize="none" spellCheck={false}
            value={formData.username} onChange={handleChange}
            className="w-full px-4 py-3 bg-black/50 border border-gray-800 rounded-xl text-white placeholder-gray-600 focus:outline-none focus:border-cyan-500/60 focus:ring-1 focus:ring-cyan-500/30 transition-all"
            placeholder={t('auth.register.usernamePlaceholder')} disabled={isLoading}
          />
          {errors.username
            ? <p id="register-username-error" className="login-field-error" role="alert">{errors.username}</p>
            : <p id="register-username-hint" className="login-hint">{copy.usernameHint}</p>}
        </div>

        <div>
          <label htmlFor="email" className="block text-xs font-medium text-gray-400 mb-1.5 uppercase tracking-wider">{t('auth.register.email')}</label>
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

        <div>
          <label htmlFor="password" className="block text-xs font-medium text-gray-400 mb-1.5 uppercase tracking-wider">{t('auth.register.password')}</label>
          <input
            type="password" id="password" name="password" autoComplete="new-password"
            value={formData.password} onChange={handleChange}
            className="w-full px-4 py-3 bg-black/50 border border-gray-800 rounded-xl text-white placeholder-gray-600 focus:outline-none focus:border-cyan-500/60 focus:ring-1 focus:ring-cyan-500/30 transition-all"
            placeholder="••••••••" disabled={isLoading}
          />
          {errors.password
            ? <p className="mt-1.5 text-xs text-red-400">{errors.password}</p>
            : <p className="mt-1 text-xs text-gray-600">{t('auth.register.passwordHint')}</p>
          }
        </div>

        <div>
          <label htmlFor="confirmPassword" className="block text-xs font-medium text-gray-400 mb-1.5 uppercase tracking-wider">{t('auth.register.confirmPassword')}</label>
          <input
            type="password" id="confirmPassword" name="confirmPassword" autoComplete="new-password"
            value={formData.confirmPassword} onChange={handleChange}
            className="w-full px-4 py-3 bg-black/50 border border-gray-800 rounded-xl text-white placeholder-gray-600 focus:outline-none focus:border-cyan-500/60 focus:ring-1 focus:ring-cyan-500/30 transition-all"
            placeholder="••••••••" disabled={isLoading}
          />
          {errors.confirmPassword && <p className="mt-1.5 text-xs text-red-400">{errors.confirmPassword}</p>}
        </div>

        <Link to="/privacy-notice" className="inline-flex min-h-11 items-center text-sm text-cyan-400 underline">{copy.privacy}</Link>
        <button
          type="submit" disabled={isLoading}
          className="w-full mt-2 bg-gradient-to-r from-cyan-500 to-purple-500 hover:from-cyan-400 hover:to-purple-400 disabled:opacity-50 disabled:cursor-not-allowed text-white font-semibold py-3 px-4 rounded-xl transition-all duration-200 flex items-center justify-center shadow-lg shadow-cyan-500/20"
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

      <p className="mt-6 text-center text-sm text-gray-500">
        {t('auth.register.haveAccount')}{' '}
        <button onClick={onSwitchToLogin} className="text-cyan-400 hover:text-cyan-300 font-medium transition-colors">
          {t('auth.register.signIn')}
        </button>
      </p>
    </div>
  );
};

export default RegisterForm;
