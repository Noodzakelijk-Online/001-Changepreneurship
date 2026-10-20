import React, { useState } from "react";
import { useAuth } from "../../contexts/AuthContext";
import { ArrowUpRight } from "lucide-react";
import { useI18n } from '../../contexts/I18nContext.jsx';

const LoginForm = ({ onSwitchToRegister, onClose }) => {
  const { login } = useAuth();
  const { t, locale } = useI18n();
  const copy = {
    failed: locale === 'nl'
      ? 'Inloggen is niet gelukt. Controleer je gegevens en probeer het opnieuw.'
      : 'Sign-in failed. Check your details and try again.',
  };
  const [formData, setFormData] = useState({
    username: "",
    password: "",
  });
  const [errors, setErrors] = useState({});
  const [isLoading, setIsLoading] = useState(false);

  const handleChange = (e) => {
    const { name, value } = e.target;
    setFormData((prev) => ({ ...prev, [name]: value }));
    if (errors[name]) {
      setErrors((prev) => ({ ...prev, [name]: "" }));
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setIsLoading(true);
    setErrors({});

    const newErrors = {};
    if (!formData.username.trim()) {
      newErrors.username = t('auth.login.usernameRequired');
    }
    if (!formData.password) {
      newErrors.password = t('auth.login.passwordRequired');
    }

    if (Object.keys(newErrors).length > 0) {
      setErrors(newErrors);
      setIsLoading(false);
      const form = e.currentTarget;
      const firstInvalid = Object.keys(newErrors)[0];
      requestAnimationFrame(() => form.elements.namedItem(firstInvalid)?.focus());
      return;
    }

    const credentials = formData.username.includes("@")
      ? { email: formData.username.trim(), password: formData.password }
      : { username: formData.username.trim(), password: formData.password };

    try {
      const result = await login(credentials);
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

      <h2 id="login-dialog-title" className="login-title">{t('auth.login.title')}</h2>
      <p id="login-dialog-description" className="login-sub">{t('auth.login.subtitle')}</p>

      {errors.general && (
        <div id="modal-login-error" className="login-error" role="alert">{errors.general}</div>
      )}

      <form onSubmit={handleSubmit} noValidate className="login-form">
        <div className="login-field">
          <label htmlFor="username" className="login-label">
            {t('auth.login.username')}
          </label>
          <input
            type="text"
            id="username"
            name="username"
            autoComplete="username"
            value={formData.username}
            onChange={handleChange}
            className="login-input" required
            aria-invalid={Boolean(errors.username)}
            aria-describedby={errors.username ? 'modal-login-username-error' : errors.general ? 'modal-login-error' : undefined}
            placeholder={t('auth.login.usernamePlaceholder')}
            disabled={isLoading}
          />
          {errors.username && <p id="modal-login-username-error" className="login-field-error" role="alert">{errors.username}</p>}
        </div>

        <div className="login-field">
          <label htmlFor="password" className="login-label">
            {t('auth.login.password')}
          </label>
          <input
            type="password"
            id="password"
            name="password"
            autoComplete="current-password"
            value={formData.password}
            onChange={handleChange}
            className="login-input" required
            aria-invalid={Boolean(errors.password)}
            aria-describedby={errors.password ? 'modal-login-password-error' : errors.general ? 'modal-login-error' : undefined}
            placeholder="••••••••"
            disabled={isLoading}
          />
          {errors.password && <p id="modal-login-password-error" className="login-field-error" role="alert">{errors.password}</p>}
        </div>

        <button
          type="submit"
          disabled={isLoading}
          className="login-btn"
        >
          {isLoading ? (
            <>
              <svg className="animate-spin -ml-1 mr-3 h-4 w-4 text-white" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24">
                <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"></circle>
                <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
              </svg>
              {t('auth.login.submitting')}
            </>
          ) : (
            t('auth.login.submit')
          )}
        </button>
      </form>

      <p className="login-footer">
        {t('auth.login.noAccount')}{' '}
        <button type="button" onClick={onSwitchToRegister} className="login-back">
          {t('auth.login.createAccount')}
        </button>
      </p>
    </div>
  );
};

export default LoginForm;
