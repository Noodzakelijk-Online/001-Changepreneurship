/**
 * AccountSettingsPage — Change username and password
 */
import React, { useState } from 'react'
import { useAuth } from '../contexts/AuthContext'
import apiService from '../services/api'
import { KeyRound, CheckCircle2, Loader2 } from 'lucide-react'

export default function AccountSettingsPage() {
  const { user } = useAuth()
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
    if (res.success) setMsg('Username updated.')
    else setErr(res.data?.error || 'Failed to update username.')
  }

  async function changePassword(e) {
    e.preventDefault()
    if (newPw !== confirmPw) { setErr('Passwords do not match.'); return }
    if (newPw.length < 8)   { setErr('Password must be at least 8 characters.'); return }
    setSaving(true); setMsg(''); setErr('')
    const res = await apiService.request('/v1/auth/change-password', {
      method: 'POST',
      body: JSON.stringify({ current_password: current, new_password: newPw }),
    })
    setSaving(false)
    if (res.success) { setMsg('Password changed.'); setCurrent(''); setNewPw(''); setConfirmPw('') }
    else setErr(res.data?.error || 'Failed to change password.')
  }

  return (
    <div className="min-h-screen bg-[#0a0a0f] text-white">
      <div className="max-w-xl mx-auto px-4 py-10 space-y-8">
        <div className="flex items-center gap-3">
          <div className="rounded-xl bg-slate-500/10 border border-slate-500/20 p-2.5">
            <KeyRound className="h-5 w-5 text-slate-400" />
          </div>
          <div>
            <h1 className="text-xl font-bold text-white">Account Settings</h1>
            <p className="text-sm text-slate-500">{user?.email}</p>
          </div>
        </div>

        {msg && <div className="flex items-center gap-2 p-3 rounded-xl bg-emerald-500/10 border border-emerald-500/20 text-sm text-emerald-300"><CheckCircle2 className="h-4 w-4" />{msg}</div>}
        {err && <div className="p-3 rounded-xl bg-red-500/10 border border-red-500/20 text-sm text-red-300">{err}</div>}

        <form onSubmit={saveUsername} className="space-y-4 rounded-xl border border-white/8 bg-white/[0.03] p-5">
          <h2 className="text-sm font-semibold text-white">Username</h2>
          <input
            value={username}
            onChange={e => setUsername(e.target.value)}
            className="w-full bg-white/5 border border-white/10 rounded-xl text-sm text-slate-300 px-3 py-2 focus:outline-none focus:border-indigo-500/40"
          />
          <button type="submit" disabled={saving} className="px-4 py-2 rounded-xl bg-indigo-600/25 border border-indigo-500/30 text-sm text-indigo-300 hover:bg-indigo-600/40 disabled:opacity-40">
            {saving ? <Loader2 className="h-4 w-4 animate-spin inline" /> : 'Save Username'}
          </button>
        </form>

        <form onSubmit={changePassword} className="space-y-4 rounded-xl border border-white/8 bg-white/[0.03] p-5">
          <h2 className="text-sm font-semibold text-white">Change Password</h2>
          {[
            { label: 'Current Password', val: current, set: setCurrent },
            { label: 'New Password', val: newPw, set: setNewPw },
            { label: 'Confirm New Password', val: confirmPw, set: setConfirmPw },
          ].map(({ label, val, set }) => (
            <div key={label}>
              <label className="text-xs text-slate-500 mb-1 block">{label}</label>
              <input type="password" value={val} onChange={e => set(e.target.value)}
                className="w-full bg-white/5 border border-white/10 rounded-xl text-sm text-slate-300 px-3 py-2 focus:outline-none focus:border-indigo-500/40" />
            </div>
          ))}
          <button type="submit" disabled={saving} className="px-4 py-2 rounded-xl bg-indigo-600/25 border border-indigo-500/30 text-sm text-indigo-300 hover:bg-indigo-600/40 disabled:opacity-40">
            {saving ? <Loader2 className="h-4 w-4 animate-spin inline" /> : 'Change Password'}
          </button>
        </form>
      </div>
    </div>
  )
}
