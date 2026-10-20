import React, { useEffect, useRef, useState } from 'react'
import { KeyRound, Loader2, ShieldCheck } from 'lucide-react'
import { Link, Navigate, useNavigate } from 'react-router'
import { useAuth } from '../contexts/AuthContext.jsx'
import { useI18n } from '../contexts/I18nContext.jsx'
import {
  consumeWorkspaceInvitationAccepted,
  markWorkspaceInvitationAccepted,
} from '../lib/workspaceInvitationState.js'
import apiService from '../services/api.js'

const INVITATION_ROUTE = '/workspaces/invitations/accept'

function isInvitationToken(value) {
  return typeof value === 'string' && /^[A-Za-z0-9_-]{32,256}$/.test(value)
}

function storeInvitationToken(storageKey, token) {
  try {
    window.sessionStorage.setItem(storageKey, token)
  } catch {
    // Authentication also relies on session storage; the current render can
    // still accept the fragment token for an already-authenticated user.
  }
}

function clearInvitationToken(storageKey) {
  try {
    window.sessionStorage.removeItem(storageKey)
  } catch {
    // Storage can be unavailable in privacy-restricted browser contexts.
  }
}

function readInvitationToken(storageKey) {
  const fragment = new URLSearchParams(window.location.hash.replace(/^#/, ''))
  if (fragment.has('token')) {
    const token = fragment.get('token') || ''
    window.history.replaceState(
      window.history.state,
      '',
      `${window.location.pathname}${window.location.search}`,
    )
    if (isInvitationToken(token)) {
      try {
        window.sessionStorage.removeItem(`${storageKey}:accepted`)
      } catch {
        // A fresh fragment always takes precedence over an old success marker.
      }
      storeInvitationToken(storageKey, token)
      return token
    }
    clearInvitationToken(storageKey)
    return ''
  }

  try {
    const token = window.sessionStorage.getItem(storageKey) || ''
    if (isInvitationToken(token)) return token
  } catch {
    return ''
  }
  clearInvitationToken(storageKey)
  return ''
}

function InvitationCodeForm({ code, disabled, error, onChange, onSubmit, t }) {
  return (
    <form onSubmit={onSubmit} className="mt-5">
      <label htmlFor="workspace-invitation-code" className="block text-sm font-medium text-foreground">
        {t('workspace.invitation.codeLabel')}
      </label>
      <p id="workspace-invitation-code-hint" className="mt-1 text-xs leading-5 text-muted-foreground">
        {t('workspace.invitation.codeHint')}
      </p>
      <div className="mt-2 flex flex-col gap-2 sm:flex-row">
        <input
          id="workspace-invitation-code"
          value={code}
          onChange={event => onChange(event.target.value)}
          aria-describedby={`workspace-invitation-code-hint${error ? ' workspace-invitation-code-error' : ''}`}
          aria-invalid={Boolean(error)}
          autoComplete="off"
          disabled={disabled}
          maxLength={256}
          required
          spellCheck="false"
          className="min-w-0 flex-1 rounded-lg border border-border bg-background px-3 py-2.5 font-mono text-base text-foreground placeholder:text-muted-foreground focus:outline-none focus:ring-2 focus:ring-primary disabled:opacity-50"
          placeholder={t('workspace.invitation.codePlaceholder')}
        />
        <button
          type="submit"
          disabled={disabled}
          className="rounded-lg bg-primary px-4 py-2.5 text-sm font-semibold text-foreground hover:bg-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary disabled:opacity-50"
        >
          {t('workspace.invitation.continue')}
        </button>
      </div>
      {error && <p id="workspace-invitation-code-error" className="mt-2 text-sm text-red-700" role="alert">{error}</p>}
    </form>
  )
}

export default function WorkspaceInvitationPage({ storageKey }) {
  const { isAuthenticated, isLoading, logout } = useAuth()
  const { t } = useI18n()
  const navigate = useNavigate()
  const [token, setToken] = useState(() => readInvitationToken(storageKey))
  const [recentlyAccepted] = useState(
    () => !token && consumeWorkspaceInvitationAccepted(storageKey),
  )
  const [manualCode, setManualCode] = useState('')
  const [codeError, setCodeError] = useState('')
  const [failure, setFailure] = useState('')
  const [accepting, setAccepting] = useState(Boolean(token))
  const [switchingAccount, setSwitchingAccount] = useState(false)
  const [attempt, setAttempt] = useState(0)
  const requestRef = useRef(null)
  const mountedRef = useRef(false)

  useEffect(() => {
    mountedRef.current = true
    return () => { mountedRef.current = false }
  }, [])

  useEffect(() => {
    if (isLoading || !isAuthenticated || !token) return undefined
    setAccepting(true)
    setFailure('')
    const request = requestRef.current || apiService.post(
      '/v1/workspaces/invitations/accept',
      { invitation_token: token },
    )
    requestRef.current = request
    request.then(result => {
      if (!mountedRef.current || requestRef.current !== request) return
      requestRef.current = null
      if (result.success) {
        clearInvitationToken(storageKey)
        markWorkspaceInvitationAccepted(storageKey)
        navigate('/workspaces', {
          replace: true,
          state: { workspaceInvitationAccepted: true },
        })
        return
      }
      const responseError = result.error || ''
      const failureKey = /fetch|network|offline|timeout/i.test(responseError)
        ? 'workspace.invitation.error.network'
        : /invitation is invalid|no longer available/i.test(responseError)
          ? 'workspace.invitation.error.invalid'
          : 'workspace.invitation.error.service'
      setFailure(t(failureKey))
      setAccepting(false)
    })
    return undefined
  }, [attempt, isAuthenticated, isLoading, navigate, storageKey, t, token])

  function useManualCode(event) {
    event.preventDefault()
    const nextToken = manualCode.trim()
    if (!isInvitationToken(nextToken)) {
      setCodeError(t('workspace.invitation.error.codeFormat'))
      return
    }
    storeInvitationToken(storageKey, nextToken)
    requestRef.current = null
    setCodeError('')
    setFailure('')
    setToken(nextToken)
    setManualCode('')
    setAccepting(true)
    setAttempt(current => current + 1)
  }

  function retry() {
    requestRef.current = null
    setAccepting(true)
    setAttempt(current => current + 1)
  }

  async function signInWithAnotherAccount() {
    setSwitchingAccount(true)
    const result = await logout()
    if (result?.stale) { setSwitchingAccount(false); return }
    navigate('/login', { replace: true, state: { from: INVITATION_ROUTE } })
  }

  function checkWorkspaces() {
    clearInvitationToken(storageKey)
    navigate('/workspaces', { replace: true })
  }

  if (isLoading) {
    return <InvitationShell icon={<Loader2 className="h-6 w-6 animate-spin" aria-hidden="true" />} title={t('workspace.invitation.checking')}><p role="status" className="text-sm text-muted-foreground">{t('workspace.invitation.checkingAccount')}</p></InvitationShell>
  }

  if (recentlyAccepted && isAuthenticated) {
    return <Navigate to="/workspaces" replace state={{ workspaceInvitationAccepted: true }} />
  }

  if (token && !isAuthenticated) {
    return <Navigate to="/login" replace state={{ from: INVITATION_ROUTE }} />
  }

  if (!token) {
    return (
      <InvitationShell icon={<KeyRound className="h-6 w-6" aria-hidden="true" />} title={t('workspace.invitation.enterTitle')}>
        <p className="text-sm leading-6 text-muted-foreground">{t('workspace.invitation.enterDescription')}</p>
        <InvitationCodeForm code={manualCode} disabled={false} error={codeError} onChange={value => { setManualCode(value); setCodeError('') }} onSubmit={useManualCode} t={t} />
        <p className="mt-5 text-sm text-muted-foreground">
          <Link to="/login" className="font-medium text-primary hover:text-primary">{t('workspace.invitation.signIn')}</Link>
          {' · '}
          <Link to="/" className="font-medium text-primary hover:text-primary">{t('workspace.invitation.home')}</Link>
        </p>
      </InvitationShell>
    )
  }

  if (accepting) {
    return <InvitationShell icon={<Loader2 className="h-6 w-6 animate-spin" aria-hidden="true" />} title={t('workspace.invitation.accepting')}><p role="status" aria-live="polite" className="text-sm text-muted-foreground">{t('workspace.invitation.acceptingDescription')}</p></InvitationShell>
  }

  return (
    <InvitationShell icon={<ShieldCheck className="h-6 w-6" aria-hidden="true" />} title={t('workspace.invitation.problemTitle')}>
      <p className="text-sm leading-6 text-red-700" role="alert">{failure}</p>
      <p className="mt-2 text-xs leading-5 text-muted-foreground">{t('workspace.invitation.accountHint')}</p>
      <div className="mt-5 flex flex-wrap gap-2">
        <button type="button" onClick={retry} disabled={switchingAccount} className="rounded-lg bg-primary px-3 py-2 text-sm font-semibold text-foreground hover:bg-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary disabled:opacity-50">{t('common.tryAgain')}</button>
        <button type="button" onClick={signInWithAnotherAccount} disabled={switchingAccount} className="rounded-lg border border-border px-3 py-2 text-sm font-medium text-foreground hover:bg-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary disabled:opacity-50">{switchingAccount ? t('common.loading') : t('workspace.invitation.anotherAccount')}</button>
        <button type="button" onClick={checkWorkspaces} disabled={switchingAccount} className="rounded-lg px-3 py-2 text-sm font-medium text-muted-foreground hover:bg-muted hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-border disabled:opacity-50">{t('workspace.invitation.checkWorkspaces')}</button>
      </div>
      <InvitationCodeForm code={manualCode} disabled={switchingAccount} error={codeError} onChange={value => { setManualCode(value); setCodeError('') }} onSubmit={useManualCode} t={t} />
    </InvitationShell>
  )
}

function InvitationShell({ children, icon, title }) {
  return (
    <main className="flex min-h-screen items-center justify-center bg-background px-4 py-10 text-foreground">
      <section aria-labelledby="workspace-invitation-title" className="w-full max-w-lg rounded-2xl border border-border bg-muted p-6 shadow-2xl shadow-black/30 sm:p-8">
        <span className="flex h-12 w-12 items-center justify-center rounded-xl border border-primary/25 bg-primary/10 text-primary">{icon}</span>
        <h1 id="workspace-invitation-title" className="mt-5 text-2xl font-bold tracking-tight">{title}</h1>
        <div className="mt-3">{children}</div>
      </section>
    </main>
  )
}
