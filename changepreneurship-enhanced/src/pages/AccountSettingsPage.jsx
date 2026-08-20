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
      await logout()
      navigate('/login', {
        replace: true,
        state: { notice: t('settings.passwordChangedReauth') },
      })
      return
    }
    setMsg(t('settings.passwordChanged'))
  }

  return (
    <div className="min-h-screen bg-[#0a0a0f] text-white">
      <div className="max-w-xl mx-auto px-4 py-10 space-y-8">
        <div className="flex items-center gap-3">
          <div className="rounded-xl bg-slate-500/10 border border-slate-500/20 p-2.5">
            <KeyRound className="h-5 w-5 text-slate-400" />
          </div>
          <div>
            <h1 className="text-xl font-bold text-white">{t('settings.title')}</h1>
            <p className="text-sm text-slate-500">{user?.email}</p>
          </div>
        </div>

        {msg && <div className="flex items-center gap-2 p-3 rounded-xl bg-emerald-500/10 border border-emerald-500/20 text-sm text-emerald-300"><CheckCircle2 className="h-4 w-4" />{msg}</div>}
        {err && <div className="p-3 rounded-xl bg-red-500/10 border border-red-500/20 text-sm text-red-300">{err}</div>}

        <form onSubmit={saveUsername} className="space-y-4 rounded-xl border border-white/8 bg-white/[0.03] p-5">
          <h2 className="text-sm font-semibold text-white">{t('settings.username')}</h2>
          <label htmlFor="account-username" className="text-xs text-slate-500">
            {t('settings.username')}
          </label>
          <input
            id="account-username"
            name="username"
            autoComplete="username"
            value={username}
            onChange={e => setUsername(e.target.value)}
            className="w-full bg-white/5 border border-white/10 rounded-xl text-sm text-slate-300 px-3 py-2 focus:outline-none focus:border-indigo-500/40"
          />
          <button type="submit" disabled={saving} className="px-4 py-2 rounded-xl bg-indigo-600/25 border border-indigo-500/30 text-sm text-indigo-300 hover:bg-indigo-600/40 disabled:opacity-40">
            {saving ? <Loader2 className="h-4 w-4 animate-spin inline" /> : t('settings.saveUsername')}
          </button>
        </form>

        <form onSubmit={changePassword} className="space-y-4 rounded-xl border border-white/8 bg-white/[0.03] p-5">
          <h2 className="text-sm font-semibold text-white">{t('settings.password')}</h2>
          {[
            { id: 'current-password', name: 'current_password', autoComplete: 'current-password', label: t('settings.currentPassword'), val: current, set: setCurrent },
            { id: 'new-password', name: 'new_password', autoComplete: 'new-password', label: t('settings.newPassword'), val: newPw, set: setNewPw },
            { id: 'confirm-password', name: 'confirm_password', autoComplete: 'new-password', label: t('settings.confirmPassword'), val: confirmPw, set: setConfirmPw },
          ].map(({ id, name, autoComplete, label, val, set }) => (
            <div key={id}>
              <label htmlFor={id} className="text-xs text-slate-500 mb-1 block">{label}</label>
              <input id={id} name={name} autoComplete={autoComplete} type="password" value={val} onChange={e => set(e.target.value)}
                className="w-full bg-white/5 border border-white/10 rounded-xl text-sm text-slate-300 px-3 py-2 focus:outline-none focus:border-indigo-500/40" />
            </div>
          ))}
          <button type="submit" disabled={saving} className="px-4 py-2 rounded-xl bg-indigo-600/25 border border-indigo-500/30 text-sm text-indigo-300 hover:bg-indigo-600/40 disabled:opacity-40">
            {saving ? <Loader2 className="h-4 w-4 animate-spin inline" /> : t('settings.changePassword')}
          </button>
        </form>

        <section className="space-y-3 rounded-xl border border-white/8 bg-white/[0.03] p-5">
          <h2 className="text-sm font-semibold text-white">{t('settings.language.title')}</h2>
          <div>
            <label htmlFor="display-language" className="mb-1 block text-xs text-slate-500">{t('settings.language.label')}</label>
            <select id="display-language" value={locale} onChange={event => setLocale(event.target.value)} className="w-full rounded-xl border border-white/10 bg-white/5 px-3 py-2 text-sm text-slate-300 focus:border-indigo-500/40 focus:outline-none">
              <option value="en">{t('language.english')}</option>
              <option value="nl">{t('language.dutch')}</option>
            </select>
          </div>
          <p className="text-xs text-slate-500">{t('settings.language.hint')}</p>
        </section>
      </div>
    </div>
  )
}
