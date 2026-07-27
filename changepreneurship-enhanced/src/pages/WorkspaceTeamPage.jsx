import React, { useCallback, useEffect, useRef, useState } from 'react'
import { Building2, Loader2, Plus, RefreshCw, Trash2, Users } from 'lucide-react'
import apiService from '../services/api.js'

const ROLE_OPTIONS = {
  owner: ['admin', 'member', 'reviewer'],
  admin: ['member', 'reviewer'],
}

function canManage(role, targetRole) {
  return role === 'owner'
    ? targetRole !== 'owner'
    : role === 'admin' && ['member', 'reviewer'].includes(targetRole)
}

function roleLabel(role) {
  return role ? `${role[0].toUpperCase()}${role.slice(1)}` : 'Member'
}

function WorkspaceCard({ workspace, selected, onSelect }) {
  return (
    <button
      type="button"
      onClick={() => onSelect(workspace.id)}
      aria-pressed={selected}
      className={`w-full rounded-xl border p-4 text-left transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-400 ${
        selected
          ? 'border-indigo-400/50 bg-indigo-500/10'
          : 'border-white/[0.08] bg-white/[0.02] hover:border-white/20 hover:bg-white/[0.04]'
      }`}
    >
      <div className="flex items-start gap-3">
        <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-indigo-500/15 text-indigo-300">
          <Building2 className="h-4 w-4" aria-hidden="true" />
        </span>
        <span className="min-w-0 flex-1">
          <span className="block truncate text-sm font-semibold text-white">{workspace.name}</span>
          <span className="mt-1 block text-xs text-slate-400">{roleLabel(workspace.role)}</span>
        </span>
      </div>
    </button>
  )
}

function MemberRow({ member, actorRole, onRoleChange, onRemove, busy }) {
  const manageable = canManage(actorRole, member.role)
  const roles = ROLE_OPTIONS[actorRole] || []

  return (
    <li className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-white/[0.08] bg-white/[0.02] p-3">
      <div className="min-w-0">
        <p className="truncate text-sm font-medium text-white">{member.username || member.email || 'Team member'}</p>
        {member.email && <p className="truncate text-xs text-slate-500">{member.email}</p>}
      </div>
      <div className="flex items-center gap-2">
        {manageable ? (
          <>
            <label className="sr-only" htmlFor={`member-role-${member.id}`}>Role for {member.email || member.username}</label>
            <select
              id={`member-role-${member.id}`}
              value={member.role}
              disabled={busy}
              onChange={(event) => onRoleChange(member, event.target.value)}
              className="rounded-md border border-white/10 bg-slate-950 px-2 py-1.5 text-xs text-slate-200 focus:outline-none focus:ring-2 focus:ring-indigo-400 disabled:opacity-50"
            >
              {roles.map(role => <option key={role} value={role}>{roleLabel(role)}</option>)}
            </select>
            <button
              type="button"
              onClick={() => onRemove(member)}
              disabled={busy}
              className="rounded-md p-1.5 text-slate-400 hover:bg-red-500/10 hover:text-red-300 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-red-400 disabled:opacity-50"
              aria-label={`Remove ${member.email || member.username || 'member'}`}
            >
              <Trash2 className="h-4 w-4" aria-hidden="true" />
            </button>
          </>
        ) : (
          <span className="rounded-full bg-white/[0.06] px-2 py-1 text-xs font-medium text-slate-300">{roleLabel(member.role)}</span>
        )}
      </div>
    </li>
  )
}

export default function WorkspaceTeamPage() {
  const [workspaces, setWorkspaces] = useState([])
  const [selectedWorkspaceId, setSelectedWorkspaceId] = useState(null)
  const [members, setMembers] = useState([])
  const [workspaceName, setWorkspaceName] = useState('')
  const [inviteEmail, setInviteEmail] = useState('')
  const [inviteRole, setInviteRole] = useState('member')
  const [loading, setLoading] = useState(true)
  const [membersLoading, setMembersLoading] = useState(false)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const memberLoadSequence = useRef(0)

  const loadWorkspaces = useCallback(async () => {
    setLoading(true)
    setError('')
    const result = await apiService.get('/v1/workspaces')
    if (!result.success) {
      setWorkspaces([])
      setError(result.error || 'Workspaces could not be loaded.')
    } else {
      const nextWorkspaces = Array.isArray(result.data?.workspaces) ? result.data.workspaces : []
      setWorkspaces(nextWorkspaces)
      setSelectedWorkspaceId(current => nextWorkspaces.some(workspace => workspace.id === current) ? current : nextWorkspaces[0]?.id || null)
    }
    setLoading(false)
  }, [])

  const loadMembers = useCallback(async (workspaceId) => {
    const sequence = ++memberLoadSequence.current
    if (!workspaceId) {
      setMembers([])
      setMembersLoading(false)
      return
    }
    setMembersLoading(true)
    const result = await apiService.get(`/v1/workspaces/${workspaceId}/members`)
    if (sequence !== memberLoadSequence.current) return
    if (!result.success) {
      setMembers([])
      setError(result.error || 'Team members could not be loaded.')
    } else {
      setMembers(Array.isArray(result.data?.members) ? result.data.members : [])
    }
    if (sequence === memberLoadSequence.current) setMembersLoading(false)
  }, [])

  useEffect(() => { loadWorkspaces() }, [loadWorkspaces])
  useEffect(() => { loadMembers(selectedWorkspaceId) }, [loadMembers, selectedWorkspaceId])

  const selectedWorkspace = workspaces.find(workspace => workspace.id === selectedWorkspaceId)
  const actorRole = selectedWorkspace?.role
  const canManageMembers = Boolean(ROLE_OPTIONS[actorRole])
  const ownedWorkspaces = workspaces.filter(workspace => workspace.role === 'owner')
  const memberWorkspaces = workspaces.filter(workspace => workspace.role !== 'owner')

  async function createWorkspace(event) {
    event.preventDefault()
    const name = workspaceName.trim()
    if (!name) return
    setSaving(true)
    setError('')
    setNotice('')
    const result = await apiService.post('/v1/workspaces', { name })
    if (!result.success) {
      setError(result.error || 'Workspace could not be created.')
    } else {
      const workspace = result.data?.workspace
      setWorkspaceName('')
      setNotice('Workspace created.')
      if (workspace) {
        setWorkspaces(current => [workspace, ...current])
        setSelectedWorkspaceId(workspace.id)
      } else {
        loadWorkspaces()
      }
    }
    setSaving(false)
  }

  async function inviteMember(event) {
    event.preventDefault()
    const email = inviteEmail.trim()
    if (!email || !selectedWorkspace) return
    setSaving(true)
    setError('')
    setNotice('')
    const result = await apiService.post(`/v1/workspaces/${selectedWorkspace.id}/members`, { email, role: inviteRole })
    if (!result.success) {
      setError(result.error || 'Member could not be added.')
    } else {
      setInviteEmail('')
      setInviteRole('member')
      setNotice('Invitation request accepted. If the account is eligible, it can access this workspace.')
    }
    setSaving(false)
  }

  async function updateMemberRole(member, role) {
    if (!selectedWorkspace || role === member.role) return
    setSaving(true)
    setError('')
    const result = await apiService.patch(`/v1/workspaces/${selectedWorkspace.id}/members/${member.id}`, { role })
    if (!result.success) {
      setError(result.error || 'Member role could not be changed.')
    } else {
      setMembers(current => current.map(item => item.id === member.id ? { ...item, role } : item))
      setNotice('Member role updated.')
    }
    setSaving(false)
  }

  async function removeMember(member) {
    if (!selectedWorkspace) return
    if (!window.confirm(`Remove ${member.username || member.email || 'this member'} from ${selectedWorkspace.name}?`)) return
    setSaving(true)
    setError('')
    const result = await apiService.delete(`/v1/workspaces/${selectedWorkspace.id}/members/${member.id}`)
    if (!result.success) {
      setError(result.error || 'Member could not be removed.')
    } else {
      setMembers(current => current.filter(item => item.id !== member.id))
      setNotice('Member removed.')
    }
    setSaving(false)
  }

  return (
    <div className="min-h-screen bg-[#0a0a0f] text-white">
      <div className="mx-auto max-w-6xl px-4 pb-8 pt-16 sm:px-6 md:py-8">
        <header className="mb-8 flex flex-wrap items-start justify-between gap-4">
          <div className="flex items-start gap-3">
            <span className="flex h-10 w-10 items-center justify-center rounded-xl border border-indigo-400/20 bg-indigo-500/10 text-indigo-300">
              <Users className="h-5 w-5" aria-hidden="true" />
            </span>
            <div>
              <h1 className="text-xl font-bold tracking-tight">Workspace &amp; Team</h1>
              <p className="mt-1 text-sm text-slate-400">Create a workspace and keep the right people involved.</p>
            </div>
          </div>
          <button
            type="button"
            onClick={loadWorkspaces}
            disabled={loading}
            className="inline-flex items-center gap-2 rounded-lg border border-white/10 px-3 py-2 text-sm text-slate-300 hover:bg-white/[0.05] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-400 disabled:opacity-50"
          >
            <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} aria-hidden="true" />
            Refresh
          </button>
        </header>

        <div aria-live="polite" className="mb-5 space-y-2">
          {error && <p className="rounded-lg border border-red-500/30 bg-red-500/10 px-3 py-2 text-sm text-red-200">{error}</p>}
          {notice && <p className="rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-3 py-2 text-sm text-emerald-200">{notice}</p>}
        </div>

        <div className="grid gap-6 lg:grid-cols-[minmax(0,0.9fr)_minmax(0,1.35fr)]">
          <section aria-labelledby="workspaces-heading" className="space-y-5">
            <form onSubmit={createWorkspace} className="rounded-xl border border-white/[0.08] bg-white/[0.02] p-4">
              <h2 className="text-sm font-semibold text-white">Create a workspace</h2>
              <label htmlFor="workspace-name" className="mt-3 block text-xs font-medium text-slate-300">Workspace name</label>
              <div className="mt-2 flex gap-2">
                <input
                  id="workspace-name"
                  value={workspaceName}
                  onChange={event => setWorkspaceName(event.target.value)}
                  maxLength={120}
                  required
                  placeholder="e.g. Northstar Ventures"
                  className="min-w-0 flex-1 rounded-lg border border-white/10 bg-slate-950 px-3 py-2 text-sm text-white placeholder:text-slate-600 focus:outline-none focus:ring-2 focus:ring-indigo-400"
                />
                <button type="submit" disabled={saving} className="inline-flex shrink-0 items-center gap-1.5 rounded-lg bg-indigo-600 px-3 py-2 text-sm font-semibold text-white hover:bg-indigo-500 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-300 disabled:opacity-50">
                  {saving ? <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" /> : <Plus className="h-4 w-4" aria-hidden="true" />}
                  Create
                </button>
              </div>
            </form>

            <div>
              <h2 id="workspaces-heading" className="text-sm font-semibold text-slate-200">Your workspaces</h2>
              {loading ? (
                <div className="flex items-center gap-2 py-6 text-sm text-slate-400" role="status"><Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" /> Loading workspaces</div>
              ) : workspaces.length === 0 ? (
                <div className="mt-3 rounded-xl border border-dashed border-white/10 p-6 text-center">
                  <Building2 className="mx-auto h-7 w-7 text-slate-600" aria-hidden="true" />
                  <p className="mt-2 text-sm font-medium text-slate-300">No workspaces yet</p>
                  <p className="mt-1 text-xs text-slate-500">Create one to start collaborating with your team.</p>
                </div>
              ) : (
                <div className="mt-3 space-y-4">
                  {ownedWorkspaces.length > 0 && <WorkspaceGroup label="Owned by you" workspaces={ownedWorkspaces} selectedWorkspaceId={selectedWorkspaceId} onSelect={setSelectedWorkspaceId} />}
                  {memberWorkspaces.length > 0 && <WorkspaceGroup label="Shared with you" workspaces={memberWorkspaces} selectedWorkspaceId={selectedWorkspaceId} onSelect={setSelectedWorkspaceId} />}
                </div>
              )}
            </div>
          </section>

          <section aria-labelledby="team-heading" className="rounded-xl border border-white/[0.08] bg-white/[0.02] p-5">
            <h2 id="team-heading" className="text-base font-semibold text-white">{selectedWorkspace ? `${selectedWorkspace.name} team` : 'Team'}</h2>
            {!selectedWorkspace ? (
              <p className="mt-3 text-sm text-slate-500">Choose a workspace to see its members.</p>
            ) : (
              <>
                <p className="mt-1 text-sm text-slate-400">Your role: <span className="font-medium text-slate-200">{roleLabel(actorRole)}</span></p>
                {canManageMembers && (
                  <form onSubmit={inviteMember} className="mt-5 rounded-lg border border-indigo-400/20 bg-indigo-500/[0.06] p-4">
                    <h3 className="text-sm font-semibold text-indigo-100">Add a team member</h3>
                    <div className="mt-3 grid gap-2 sm:grid-cols-[minmax(0,1fr)_auto_auto]">
                      <label className="sr-only" htmlFor="invite-email">Email address</label>
                      <input id="invite-email" type="email" value={inviteEmail} onChange={event => setInviteEmail(event.target.value)} required placeholder="founder@example.com" className="min-w-0 rounded-lg border border-white/10 bg-slate-950 px-3 py-2 text-sm text-white placeholder:text-slate-600 focus:outline-none focus:ring-2 focus:ring-indigo-400" />
                      <label className="sr-only" htmlFor="invite-role">Role</label>
                      <select id="invite-role" value={inviteRole} onChange={event => setInviteRole(event.target.value)} className="rounded-lg border border-white/10 bg-slate-950 px-3 py-2 text-sm text-slate-200 focus:outline-none focus:ring-2 focus:ring-indigo-400">
                        {(ROLE_OPTIONS[actorRole] || []).map(role => <option key={role} value={role}>{roleLabel(role)}</option>)}
                      </select>
                      <button type="submit" disabled={saving} className="rounded-lg bg-indigo-600 px-3 py-2 text-sm font-semibold text-white hover:bg-indigo-500 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-300 disabled:opacity-50">Add member</button>
                    </div>
                  </form>
                )}

                <div className="mt-5" aria-busy={membersLoading}>
                  {membersLoading ? (
                    <div className="flex items-center gap-2 py-6 text-sm text-slate-400" role="status"><Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" /> Loading team</div>
                  ) : members.length === 0 ? (
                    <p className="rounded-lg border border-dashed border-white/10 p-5 text-center text-sm text-slate-500">No active team members.</p>
                  ) : (
                    <ul aria-label="Workspace members" className="space-y-2">
                      {members.map(member => <MemberRow key={member.id} member={member} actorRole={actorRole} onRoleChange={updateMemberRole} onRemove={removeMember} busy={saving} />)}
                    </ul>
                  )}
                </div>
              </>
            )}
          </section>
        </div>
      </div>
    </div>
  )
}

function WorkspaceGroup({ label, workspaces, selectedWorkspaceId, onSelect }) {
  return (
    <div>
      <h3 className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-500">{label}</h3>
      <div className="space-y-2">
        {workspaces.map(workspace => <WorkspaceCard key={workspace.id} workspace={workspace} selected={workspace.id === selectedWorkspaceId} onSelect={onSelect} />)}
      </div>
    </div>
  )
}
