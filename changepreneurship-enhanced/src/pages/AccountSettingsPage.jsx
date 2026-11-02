/**
 * AccountSettingsPage — Change username and password
 */
import React, { useState } from 'react'
import { useNavigate } from 'react-router'
import { useAuth } from '../contexts/AuthContext'
import { useI18n } from '../contexts/I18nContext.jsx'
import apiService from '../services/api'
import { KeyRound, CheckCircle2, Loader2 } from 'lucide-react'

export default function AccountSettingsPage() {
  const { user, logout } = useAuth()
  const navigate = useNavigate()
  const { locale, setLocale, t } = useI18n()
  const [username, setUsername]     = useState(user?.username || '')
  const [current, setCurrent]       = useState('')
  const [newPw, setNewPw]           = useState('')
  const [confirmPw, setConfirmPw]   = useState('')
  const [saving, setSaving]         = useState(false)
  const [msg, setMsg]               = useState('')
  const [err, setErr]               = useState('')

  async function saveUsername(e) {
    e.preventDefault()
    setSaving(true); setMsg(''); setErr('')
    const res = await apiService.request('/v1/users/me', {
      method: 'PATCH',
      body: JSON.stringify({ username }),
    })
    setSaving(false)
    if (res.success) setMsg(t('settings.usernameUpdated'))
    else setErr(res.data?.error || t('settings.usernameFailed'))
  }

  async function changePassword(e) {
    e.preventDefault()
    if (newPw !== confirmPw) { setErr(t('settings.passwordMismatch')); return }
    if (newPw.length < 12)  { setErr(t('settings.passwordTooShort')); return }
    setSaving(true); setMsg(''); setErr('')
    const res = await apiService.request('/v1/auth/change-password', {
      method: 'POST',
      body: JSON.stringify({ current_password: current, new_password: newPw }),
    })
    setSaving(false)
    if (!res.success) {
      setErr(res.data?.error || t('settings.passwordFailed'))
      return
    }
    setCurrent(''); setNewPw(''); setConfirmPw('')
    if (res.data?.reauthentication_required) {
      const result = await logout()
      if (result?.stale) return
      navigate('/login', {
        replace: true,
        state: { notice: t('settings.passwordChangedReauth') },
      })
      return
    }
    setMsg(t('settings.passwordChanged'))
  }

  return (
    <div className="min-h-screen bg-background text-foreground">
      <div className="max-w-xl mx-auto px-4 py-10 space-y-8">
        <div className="flex items-center gap-3">
          <div className="rounded-xl bg-muted/10 border border-border/20 p-2.5">
            <KeyRound className="h-5 w-5 text-muted-foreground" />
          </div>
          <div>
            <h1 className="text-xl font-bold text-foreground">{t('settings.title')}</h1>
            <p className="text-sm text-muted-foreground">{user?.email}</p>
          </div>
        </div>

        {msg && <div className="flex items-center gap-2 p-3 rounded-xl bg-emerald-500/10 border border-emerald-500/20 text-sm text-emerald-700"><CheckCircle2 className="h-4 w-4" />{msg}</div>}
        {err && <div className="p-3 rounded-xl bg-red-500/10 border border-red-500/20 text-sm text-red-700">{err}</div>}

        <form onSubmit={saveUsername} className="space-y-4 rounded-xl border border-border bg-muted p-5">
          <h2 className="text-sm font-semibold text-foreground">{t('settings.username')}</h2>
          <label htmlFor="account-username" className="text-xs text-muted-foreground">
            {t('settings.username')}
          </label>
          <input
            id="account-username"
            name="username"
            autoComplete="username"
            value={username}
            onChange={e => setUsername(e.target.value)}
            className="w-full bg-muted border border-border rounded-xl text-sm text-foreground px-3 py-2 focus:outline-none focus:border-primary/40"
          />
          <button type="submit" disabled={saving} className="px-4 py-2 rounded-xl bg-primary/25 border border-primary/30 text-sm text-primary hover:bg-primary/40 disabled:opacity-40">
            {saving ? <Loader2 className="h-4 w-4 animate-spin inline" /> : t('settings.saveUsername')}
          </button>
        </form>

        <form onSubmit={changePassword} className="space-y-4 rounded-xl border border-border bg-muted p-5">
          <h2 className="text-sm font-semibold text-foreground">{t('settings.password')}</h2>
          {[
            { id: 'current-password', name: 'current_password', autoComplete: 'current-password', label: t('settings.currentPassword'), val: current, set: setCurrent },
            { id: 'new-password', name: 'new_password', autoComplete: 'new-password', label: t('settings.newPassword'), val: newPw, set: setNewPw },
            { id: 'confirm-password', name: 'confirm_password', autoComplete: 'new-password', label: t('settings.confirmPassword'), val: confirmPw, set: setConfirmPw },
          ].map(({ id, name, autoComplete, label, val, set }) => (
            <div key={id}>
              <label htmlFor={id} className="text-xs text-muted-foreground mb-1 block">{label}</label>
              <input id={id} name={name} autoComplete={autoComplete} type="password" value={val} onChange={e => set(e.target.value)}
                className="w-full bg-muted border border-border rounded-xl text-sm text-foreground px-3 py-2 focus:outline-none focus:border-primary/40" />
            </div>
          ))}
          <button type="submit" disabled={saving} className="px-4 py-2 rounded-xl bg-primary/25 border border-primary/30 text-sm text-primary hover:bg-primary/40 disabled:opacity-40">
            {saving ? <Loader2 className="h-4 w-4 animate-spin inline" /> : t('settings.changePassword')}
          </button>
        </form>

        <section className="space-y-3 rounded-xl border border-border bg-muted p-5">
          <h2 className="text-sm font-semibold text-foreground">{t('settings.language.title')}</h2>
          <div>
            <label htmlFor="display-language" className="mb-1 block text-xs text-muted-foreground">{t('settings.language.label')}</label>
            <select id="display-language" value={locale} onChange={event => setLocale(event.target.value)} className="w-full rounded-xl border border-border bg-muted px-3 py-2 text-sm text-foreground focus:border-primary/40 focus:outline-none">
              <option value="en">{t('language.english')}</option>
              <option value="nl">{t('language.dutch')}</option>
            </select>
          </div>
          <p className="text-xs text-muted-foreground">{t('settings.language.hint')}</p>
        </section>
      </div>
    </div>
  )
}
