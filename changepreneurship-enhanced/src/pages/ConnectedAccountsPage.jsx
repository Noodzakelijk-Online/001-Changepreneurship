/**
 * ConnectedAccountsPage — External platform connections
 * Shows EMAIL + MICROMENTOR connections, LINKEDIN + CALENDAR coming soon.
 */
import React, { useState, useEffect } from 'react'
import apiService from '../services/api'
import { Link2, Mail, Users, Loader2, CheckCircle2, XCircle, ExternalLink } from 'lucide-react'

const PLATFORM_META = {
  EMAIL:       { label: 'Email',       icon: Mail,  desc: 'Send and receive emails through the platform' },
  MICROMENTOR: { label: 'MicroMentor', icon: Users, desc: 'Connect with mentors via MicroMentor.org' },
}

export default function ConnectedAccountsPage() {
  const [connections, setConnections] = useState([])
  const [loading, setLoading]         = useState(true)

  useEffect(() => {
    apiService.request('/v1/connections').then(res => {
      if (res.success) setConnections(res.data?.connections || [])
    }).catch(() => {}).finally(() => setLoading(false))
  }, [])

  async function revoke(id) {
    await apiService.request(`/v1/connections/${id}/revoke`, { method: 'POST' })
    setConnections(prev => prev.filter(c => c.id !== id))
  }

  return (
    <div className="min-h-screen bg-[#0a0a0f] text-white">
      <div className="max-w-2xl mx-auto px-4 py-10">
        <div className="flex items-center gap-3 mb-8">
          <div className="rounded-xl bg-indigo-500/10 border border-indigo-500/20 p-2.5">
            <Link2 className="h-5 w-5 text-indigo-400" />
          </div>
          <div>
            <h1 className="text-xl font-bold text-white">Connected Accounts</h1>
            <p className="text-sm text-slate-500">External platform integrations</p>
          </div>
        </div>

        {loading ? (
          <div className="flex items-center gap-2 text-slate-600"><Loader2 className="h-5 w-5 animate-spin" /> Loading...</div>
        ) : (
          <div className="space-y-3">
            {connections.length === 0 ? (
              <div className="rounded-xl border border-white/8 bg-white/[0.03] p-6 text-center">
                <Link2 className="h-8 w-8 text-slate-700 mx-auto mb-2" />
                <p className="text-sm text-slate-500">No connected accounts yet.</p>
                <p className="text-xs text-slate-600 mt-1">Use the Action Center to search for mentors — that will trigger the MicroMentor connection.</p>
              </div>
            ) : (
              connections.map(conn => {
                const meta = PLATFORM_META[conn.platform] || { label: conn.platform, icon: Link2 }
                const IconComp = meta.icon
                return (
                  <div key={conn.id} className="flex items-center gap-3 rounded-xl border border-white/8 bg-white/[0.03] p-4">
                    <div className="rounded-lg bg-white/5 p-2 shrink-0">
                      <IconComp className="h-4 w-4 text-slate-400" />
                    </div>
                    <div className="flex-1 min-w-0">
                      <p className="text-sm font-medium text-white">{meta.label}</p>
                      <p className="text-xs text-slate-500">{conn.account_identifier}</p>
                    </div>
                    <div className="flex items-center gap-2">
                      {conn.is_active
                        ? <CheckCircle2 className="h-4 w-4 text-emerald-500" />
                        : <XCircle className="h-4 w-4 text-red-500" />}
                      <button onClick={() => revoke(conn.id)}
                        className="text-xs text-red-400 hover:text-red-300 underline underline-offset-2">
                        Revoke
                      </button>
                    </div>
                  </div>
                )
              })
            )}

            {/* Coming soon stubs */}
            {['LINKEDIN', 'CALENDAR'].map(p => (
              <div key={p} className="flex items-center gap-3 rounded-xl border border-white/5 bg-transparent p-4 opacity-40">
                <div className="rounded-lg bg-white/5 p-2 shrink-0">
                  <Link2 className="h-4 w-4 text-slate-600" />
                </div>
                <div className="flex-1">
                  <p className="text-sm text-slate-500">{p}</p>
                  <p className="text-xs text-slate-600">Coming soon</p>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  )
}
