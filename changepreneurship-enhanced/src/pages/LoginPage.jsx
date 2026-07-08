/**
 * LoginPage — Dark-themed login page matching site design system.
 * Redirects to the page the user was trying to access, or /dashboard.
 */
import React, { useState, useEffect } from "react";
import { useNavigate, useLocation, Link } from "react-router-dom";
import { Loader2, Eye, EyeOff, Brain } from "lucide-react";
import { useAuth } from "@/contexts/AuthContext.jsx";
import { isOnboardingDone, markOnboardingDone } from "@/pages/OnboardingPage.jsx";
import apiService from "@/services/api";
import "./LoginPage.css";

const LoginPage = () => {
  const navigate   = useNavigate();
  const location   = useLocation();
  const { login, isAuthenticated, isLoading: authLoading } = useAuth();

  const from = location.state?.from || "/dashboard";

  const [credentials, setCredentials] = useState({ username: "", password: "" });
  const [showPass,    setShowPass]    = useState(false);
  const [loading,     setLoading]     = useState(false);
  const [error,       setError]       = useState(null);

  // If already authenticated, redirect immediately
  useEffect(() => {
    if (!authLoading && isAuthenticated) {
      navigate(from, { replace: true });
    }
  }, [isAuthenticated, authLoading, from, navigate]);

  const handleChange = (e) => {
    setError(null);
    setCredentials((prev) => ({ ...prev, [e.target.name]: e.target.value }));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!credentials.username.trim() || !credentials.password) {
      setError("Please enter your username and password.");
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const result = await login(credentials);
      if (result.success) {
        // P1-1: Check backend canonical onboarding state first (not localStorage bypass).
        // GET /api/v1/onboarding/state is the source of truth for whether onboarding is done.
        let onboardingDone = false;
        try {
          const onbRes = await apiService.request('/v1/onboarding/state');
          onboardingDone = onbRes.data?.completed === true;
          if (onboardingDone) markOnboardingDone(); // sync localStorage cache
        } catch (_) {
          // P0-3: Backend check failed — safe default is to go to onboarding.
          // Do NOT fall back to localStorage: stale cache must not skip onboarding.
          onboardingDone = false;
        }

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
        // Check backend: returning user who has any phase progress skips onboarding
        // Single source of truth: /v1/venture/state (VSA — Area 1)
        let hasExistingProgress = false;
        try {
          const stateRes = await apiService.request('/v1/venture/state');
          const gates = stateRes.data?.phase_gates || {};
          hasExistingProgress = Object.values(gates).some(
            g => g.status && g.status !== 'NOT_STARTED'
          );
          if (hasExistingProgress) markOnboardingDone(); // cache decision
        } catch (_) {
          // ignore — fall through to onboarding for safety
        }
        const dest = hasExistingProgress || (from !== '/dashboard' && from !== '/')
          ? from
          : '/onboarding';
        navigate(dest, { replace: true });
      } else {
        const msg = result.error || result.data?.message || "Invalid username or password.";
        setError(msg.includes("401") || msg.includes("unauthorized") ? "Invalid username or password." : msg);
      }
    } catch (err) {
      setError(err.message || "An unexpected error occurred.");
    } finally {
      setLoading(false);
    }
  };

  if (authLoading) {
    return (
      <div className="login-page">
        <div className="login-bg" />
        <div style={{ display: "flex", alignItems: "center", justifyContent: "center", height: "100vh" }}>
          <Loader2 className="animate-spin" style={{ width: 32, height: 32, color: "#a855f7" }} />
        </div>
      </div>
    );
  }

  return (
    <div className="login-page">
      <div className="login-bg" />
      <div className="login-center">

        {/* Brand */}
        <div className="login-brand">
          <div className="login-logo">
            <Brain style={{ width: 28, height: 28, color: "#f97316" }} />
          </div>
          <span className="login-brand-name">Changepreneurship</span>
        </div>

        <div className="login-card">
          <h1 className="login-title">Welcome back</h1>
          <p className="login-sub">Sign in to continue your entrepreneur journey</p>

          <form onSubmit={handleSubmit} className="login-form" noValidate>
            <div className="login-field">
              <label htmlFor="login-username" className="login-label">Username or Email</label>
              <input
                id="login-username"
                className={`login-input ${error ? "login-input-err" : ""}`}
                type="text"
                name="username"
                autoComplete="username"
                placeholder="Enter your username"
                value={credentials.username}
                onChange={handleChange}
                disabled={loading}
              />
            </div>

            <div className="login-field">
              <label htmlFor="login-password" className="login-label">Password</label>
              <div className="login-pass-wrap">
                <input
                  id="login-password"
                  className={`login-input ${error ? "login-input-err" : ""}`}
                  type={showPass ? "text" : "password"}
                  name="password"
                  autoComplete="current-password"
                  placeholder="Enter your password"
                  value={credentials.password}
                  onChange={handleChange}
                  disabled={loading}
                />
                <button
                  type="button"
                  className="login-eye"
                  onClick={() => setShowPass((p) => !p)}
                  tabIndex={-1}
                >
                  {showPass ? <EyeOff style={{ width: 16, height: 16 }} /> : <Eye style={{ width: 16, height: 16 }} />}
                </button>
              </div>
            </div>

            {error && (
              <div className="login-error">{error}</div>
            )}

            <button
              type="submit"
              className="login-btn"
              disabled={loading}
            >
              {loading
                ? <><Loader2 className="animate-spin" style={{ width: 16, height: 16 }} /> Signing in…</>
                : "Sign In"}
            </button>
          </form>

          <div className="login-footer">
            Don't have an account?{" "}
            <Link to="/" className="login-link">Get started on the landing page</Link>
          </div>
        </div>

        {from !== "/dashboard" && (
          <p className="login-redirect-note">
            You'll be returned to <span style={{ color: "#a855f7" }}>{from}</span> after signing in.
          </p>
        )}
      </div>
    </div>
  );
};

export default LoginPage;
