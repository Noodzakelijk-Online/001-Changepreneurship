import React, { createContext, useCallback, useContext, useState, useEffect, useRef } from "react";
import apiService, { SESSION_INVALIDATED_EVENT } from "../services/api";
import { rotateDeletionSessionGeneration } from "../lib/accountDeletionState.js";
import { resolveSessionVerification } from "./authSessionState.js";

const AuthContext = createContext();

export const useAuth = () => {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error("useAuth must be used within an AuthProvider");
  }
  return context;
};

export const AuthProvider = ({ children }) => {
  const [user, setUser] = useState(null);
  const [isAuthenticated, setIsAuthenticated] = useState(false);
  const [isLoading, setIsLoading] = useState(true);
  const [sessionVerificationError, setSessionVerificationError] = useState(false);
  const verificationSequence = useRef(0);

  const verifyStoredSession = useCallback(async () => {
    const requestSequence = ++verificationSequence.current;
    setIsLoading(true);
    setSessionVerificationError(false);
    if (!apiService.isAuthenticated()) {
      setUser(null);
      setIsAuthenticated(false);
      setIsLoading(false);
      return;
    }

    const cached = apiService.getUserData();
    const verificationSession = apiService.captureSession();
    if (cached?.id) {
      setUser(cached);
      setIsAuthenticated(true);
    }

    let result;
    try {
      result = await apiService.verifySession();
    } catch {
      result = { success: false };
    }
    if (requestSequence !== verificationSequence.current) return;
    if (
      result?.stale
      || !apiService.isSessionCurrent(verificationSession)
    ) {
      setIsLoading(false);
      return;
    }
    const resolved = resolveSessionVerification(result);
    if (resolved.status === 'authenticated') {
      setUser(resolved.user);
      setIsAuthenticated(true);
    } else if (resolved.status === 'invalid') {
      apiService.clearSession();
      setUser(null);
      setIsAuthenticated(false);
    } else {
      // Cached profile data is display-only. Keep it available for a later
      // successful retry, but never treat it as proof that the session is
      // valid while the verification authority is unavailable.
      setUser(cached?.id ? cached : null);
      setIsAuthenticated(false);
      setSessionVerificationError(true);
    }
    setIsLoading(false);
  }, []);

  useEffect(() => {
    if (typeof window === 'undefined') return undefined;
    const handleSessionInvalidated = () => {
      verificationSequence.current += 1;
      setSessionVerificationError(false);
      setUser(null);
      setIsAuthenticated(false);
      setIsLoading(false);
    };
    window.addEventListener(SESSION_INVALIDATED_EVENT, handleSessionInvalidated);
    return () => {
      window.removeEventListener(SESSION_INVALIDATED_EVENT, handleSessionInvalidated);
    };
  }, []);

  // Initialize authentication state.
  useEffect(() => {
    verifyStoredSession();
    // Ignore the old effect's continuation after unmount or Strict Mode replay.
    return () => { verificationSequence.current += 1; };
  }, [verifyStoredSession]);

  const register = async (userData) => {
    try {
      const result = await apiService.register(userData);
      if (result.success && result.data?.user) {
        if (!apiService.isSessionCurrent(result.authSession)) return { success: false, stale: true };
        verificationSequence.current += 1;
        rotateDeletionSessionGeneration();
        setSessionVerificationError(false);
        setUser(result.data.user);
        setIsAuthenticated(true);
        setIsLoading(false);
      }
      return result;
    } catch (error) {
      console.error("Registration error:", error.message);
      return { success: false, error: error.message };
    }
  };

  const login = async (credentials) => {
    try {
      const result = await apiService.login(credentials);

      if (result.success && result.data?.user) {
        if (!apiService.isSessionCurrent(result.authSession)) return { success: false, stale: true };
        verificationSequence.current += 1;
        rotateDeletionSessionGeneration();
        setSessionVerificationError(false);
        setUser(result.data.user);
        setIsAuthenticated(true);
        setIsLoading(false);
      }
      return result;
    } catch (error) {
      console.error("Login error:", error.message);
      return { success: false, error: error.message };
    }
  };

  const logout = async () => {
    const logoutSession = apiService.captureSession();
    let stale = false;
    try {
      await apiService.logout();
    } catch (error) {
      console.error("Logout error:", error.message);
    } finally {
      // The API may have finished logging out the old session after a new
      // sign-in. Clear the UI only if no session remains or we still own it.
      stale = Boolean(apiService.getSessionToken()) && !apiService.isSessionCurrent(logoutSession);
      if (!stale) {
        verificationSequence.current += 1;
        setSessionVerificationError(false);
        setUser(null);
        setIsAuthenticated(false);
        setIsLoading(false);
      }
    }
    return { stale };
  };

  const getProfile = async () => {
    if (!apiService.isAuthenticated()) {
      return { success: false, error: "Not authenticated" };
    }

    const profileSession = apiService.captureSession();
    try {
      const result = await apiService.getProfile();
      if (!apiService.isSessionCurrent(profileSession)) return { success: false, stale: true };
      if (result.success && result.data?.user) {
        setUser(result.data.user);
      }
      return result;
    } catch (error) {
      if (!apiService.isSessionCurrent(profileSession)) return { success: false, stale: true };
      console.error("Profile fetch error:", error.message);
      return { success: false, error: error.message };
    }
  };

  const apiCall = async (endpoint, options = {}) => {
    if (!apiService.isAuthenticated()) {
      throw new Error("Not authenticated");
    }

    const requestSession = apiService.captureSession();
    const config = {
      headers: apiService.getHeaders(requestSession),
      ...options,
    };

    const response = await fetch(
      `${apiService.getApiBaseUrl()}${endpoint}`,
      config
    );

    const result = await apiService.handleResponse(response, requestSession, config.method);
    if (result.status === 401) throw new Error("Session expired");
    return result;
  };

  const value = {
    user,
    isAuthenticated,
    isLoading,
    sessionVerificationError,
    retrySessionVerification: verifyStoredSession,
    sessionToken: apiService.getSessionToken(),
    register,
    login,
    logout,
    getProfile,
    apiCall,
    apiService, // Expose apiService for direct access
  };

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
};
