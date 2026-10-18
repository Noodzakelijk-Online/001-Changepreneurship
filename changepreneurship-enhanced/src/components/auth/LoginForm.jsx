import React, { useState } from "react";
import { useAuth } from "../../contexts/AuthContext";
import { useI18n } from "../../contexts/I18nContext.jsx";
import { ArrowUpRight, Eye, EyeOff, Loader2 } from "lucide-react";

const COPY = {
  en: {
    title: 'Welcome back.',
    intro: 'Sign in to continue building your venture, one step at a time.',
    username: 'Username or Email',
    usernamePlaceholder: 'Your username or email address',
    password: 'Password',
    passwordPlaceholder: 'Your password',
    usernameRequired: 'Enter your username or email address.',
    passwordRequired: 'Enter your password.',
    failed: 'Sign-in failed. Please try again.',
    showPassword: 'Show password',
    hidePassword: 'Hide password',
    signIn: 'Sign In',
    signingIn: 'Signing in…',
    newHere: 'New to Changepreneurship?',
    createAccount: 'Create an account',
  },
  nl: {
    title: 'Welkom terug.',
    intro: 'Log in en bouw stap voor stap verder aan jouw venture.',
    username: 'Gebruikersnaam of e-mailadres',
    usernamePlaceholder: 'Je gebruikersnaam of e-mailadres',
    password: 'Wachtwoord',
    passwordPlaceholder: 'Je wachtwoord',
    usernameRequired: 'Vul je gebruikersnaam of e-mailadres in.',
    passwordRequired: 'Vul je wachtwoord in.',
    failed: 'Inloggen is niet gelukt. Probeer het opnieuw.',
    showPassword: 'Wachtwoord tonen',
    hidePassword: 'Wachtwoord verbergen',
    signIn: 'Inloggen',
    signingIn: 'Bezig met inloggen…',
    newHere: 'Nieuw bij Changepreneurship?',
    createAccount: 'Maak een account aan',
  },
};

const LoginForm = ({ onSwitchToRegister, onClose }) => {
  const { login } = useAuth();
  const { locale } = useI18n();
  const copy = COPY[locale] || COPY.en;
  const [formData, setFormData] = useState({ username: "", password: "" });
  const [errors, setErrors] = useState({});
  const [isLoading, setIsLoading] = useState(false);
  const [showPassword, setShowPassword] = useState(false);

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
    if (!formData.username.trim()) newErrors.username = copy.usernameRequired;
    if (!formData.password) newErrors.password = copy.passwordRequired;
    if (Object.keys(newErrors).length > 0) {
      setErrors(newErrors);
      setIsLoading(false);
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
      <p className="login-motto">Venture-building simplified.</p>
      <h2 id="login-dialog-title" className="login-title">{copy.title}</h2>
      <p id="login-dialog-description" className="login-sub">{copy.intro}</p>

      {errors.general && (
        <div id="modal-login-error" className="login-error" role="alert">{errors.general}</div>
      )}

      <form onSubmit={handleSubmit} className="login-form" noValidate aria-busy={isLoading} aria-describedby={errors.general ? 'modal-login-error' : undefined}>
        <div className="login-field">
          <label htmlFor="username" className="login-label">{copy.username}</label>
          <input
            type="text" id="username" name="username" autoComplete="username"
            autoCapitalize="none" spellCheck={false}
            value={formData.username} onChange={handleChange}
            className="login-input" placeholder={copy.usernamePlaceholder}
            disabled={isLoading} required
            aria-invalid={Boolean(errors.username)}
            aria-describedby={errors.username ? 'modal-login-username-error' : undefined}
          />
          {errors.username && <p id="modal-login-username-error" className="login-field-error" role="alert">{errors.username}</p>}
        </div>

        <div className="login-field">
          <label htmlFor="password" className="login-label">{copy.password}</label>
          <div className="login-pass-wrap">
            <input
              type={showPassword ? 'text' : 'password'} id="password" name="password"
              autoComplete="current-password"
              value={formData.password} onChange={handleChange}
              className="login-input" placeholder={copy.passwordPlaceholder}
              disabled={isLoading} required
              aria-invalid={Boolean(errors.password)}
              aria-describedby={errors.password ? 'modal-login-password-error' : undefined}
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
          {errors.password && <p id="modal-login-password-error" className="login-field-error" role="alert">{errors.password}</p>}
        </div>

        <button type="submit" disabled={isLoading} className="login-btn">
          {isLoading && <Loader2 className="login-spinner" aria-hidden="true" />}
          {isLoading ? copy.signingIn : copy.signIn}
        </button>
      </form>

      <div className="login-footer">
        <p>{copy.newHere}</p>
        <button type="button" onClick={onSwitchToRegister} disabled={isLoading} className="login-btn login-btn-secondary">
          {copy.createAccount}
        </button>
      </div>
    </div>
  );
};

export default LoginForm;
