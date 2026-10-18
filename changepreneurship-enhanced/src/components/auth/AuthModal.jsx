import React, { useState, useEffect } from 'react';
import LoginForm from './LoginForm';
import RegisterForm from './RegisterForm';
import { useI18n } from '../../contexts/I18nContext.jsx';

const AuthModal = ({ isOpen, onClose, initialMode = 'login' }) => {
  const { t } = useI18n();
  const [mode, setMode] = useState(initialMode);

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
    if (isOpen) {
      document.body.style.overflow = 'hidden';
    } else {
      document.body.style.overflow = '';
    }
    return () => { document.body.style.overflow = ''; };
  }, [isOpen]);

  if (!isOpen) return null;

  return (
    <div
      className="fixed inset-0 bg-black/80 backdrop-blur-md flex items-center justify-center z-50 p-4"
      onClick={(e) => { if (e.target === e.currentTarget) onClose(); }}
    >
      <div
        className="relative w-full max-w-md bg-gray-950 border border-gray-800 rounded-2xl p-8 shadow-2xl shadow-black"
        role="dialog"
        aria-modal="true"
        aria-labelledby={`${mode}-dialog-title`}
      >
        {/* Subtle gradient border glow */}
        <div className="absolute -inset-px rounded-2xl bg-gradient-to-br from-cyan-500/10 via-transparent to-purple-500/10 pointer-events-none"></div>

        {/* Close button */}
        <button
          type="button"
          onClick={onClose}
          aria-label={t('auth.dialog.close')}
          className="absolute top-4 right-4 text-gray-600 hover:text-white transition-colors p-1.5 rounded-lg hover:bg-white/5"
        >
          <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
          </svg>
        </button>

        <div className="relative">
          {mode === 'login' ? (
            <LoginForm onSwitchToRegister={() => setMode('register')} onClose={onClose} />
          ) : (
            <RegisterForm onSwitchToLogin={() => setMode('login')} onClose={onClose} />
          )}
        </div>
      </div>
    </div>
  );
};

export default AuthModal;

