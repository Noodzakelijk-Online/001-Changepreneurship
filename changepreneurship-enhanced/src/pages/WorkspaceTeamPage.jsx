import React, { useCallback, useEffect, useRef, useState } from 'react'
import { Building2, CheckCircle2, Copy, Loader2, Plus, RefreshCw, Send, Trash2, Users, XCircle } from 'lucide-react'
import { useLocation, useNavigate } from 'react-router'
import apiService from '../services/api.js'
import { useAuth } from '../contexts/AuthContext.jsx'
import { useI18n } from '../contexts/I18nContext.jsx'
import { actionApprovalReview } from '../lib/actionReview.js'
import { useActionReview } from '../lib/useActionReview.js'
import {
  consumeWorkspaceInvitationAccepted,
  hasWorkspaceInvitationAccepted,
} from '../lib/workspaceInvitationState.js'

const ROLE_OPTIONS = {
  owner: ['admin', 'member', 'reviewer'],
  admin: ['member', 'reviewer'],
}
const REVIEWER_ROLES = new Set(['owner', 'admin', 'reviewer'])
const PAGE_SIZE = 20
const EMAIL_EXECUTION_TYPES = new Set([
  'SEND_VALIDATION_OUTREACH',
  'VALIDATION_OUTREACH',
  'SEND_MESSAGE',
  'SEND_OUTREACH',
])

function emailReviewPayload(action) {
  if (!EMAIL_EXECUTION_TYPES.has(action?.action_type)) return null
  const data = action?.action_data && typeof action.action_data === 'object'
    ? action.action_data
    : {}
  const recipient = typeof data.recipient_email === 'string' ? data.recipient_email : ''
  const subject = typeof data.subject === 'string' ? data.subject : ''
  const message = typeof data.message_body === 'string' ? data.message_body : ''
  return {
    recipient,
    subject,
    message,
    contentHash: action?.content_hash || '',
    complete: Boolean(
      recipient.trim()
      && subject.trim()
      && message.trim()
      && action?.content_hash
    ),
  }
}

function isInvitationToken(value) {
  return typeof value === 'string' && /^[A-Za-z0-9_-]{32,256}$/.test(value)
}

function invitationLink(token) {
  const url = new URL('/workspaces/invitations/accept', window.location.origin)
  url.hash = new URLSearchParams({ token }).toString()
  return url.toString()
}

function paginationFrom(value, fallbackPage = 1) {
  return {
    page: Number(value?.page) || fallbackPage,
    total: Number(value?.total) || 0,
    totalPages: Number(value?.total_pages) || 0,
  }
}

function isCurrentWorkspaceResult(requestWorkspaceId, activeWorkspaceId) {
  return requestWorkspaceId != null && requestWorkspaceId === activeWorkspaceId
}

function isCurrentWorkspaceLoad(requestWorkspaceId, activeWorkspaceId, sequence, latestSequence) {
  return isCurrentWorkspaceResult(requestWorkspaceId, activeWorkspaceId) && sequence === latestSequence
}

function pageAfterRemoval(page, visibleItemCount) {
  return visibleItemCount === 1 && page > 1 ? page - 1 : page
}

function workspaceSavingSet(current, workspaceId, isSaving) {
  const next = new Set(current)
  if (isSaving) next.add(workspaceId)
  else next.delete(workspaceId)
  return next
}

function canManage(role, targetRole) {
  return role === 'owner'
    ? targetRole !== 'owner'
    : role === 'admin' && ['member', 'reviewer'].includes(targetRole)
}

function roleLabel(role, t) {
  return t(`workspace.role.${role || 'member'}`)
}

function WorkspaceCard({ workspace, selected, onSelect }) {
  const { t } = useI18n()
  return (
    <button
      type="button"
      onClick={() => onSelect(workspace.id)}
      aria-pressed={selected}
      className={`w-full rounded-xl border p-4 text-left transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary ${
        selected
          ? 'border-primary/50 bg-primary/10'
          : 'border-border bg-muted hover:border-border hover:bg-muted'
      }`}
    >
      <div className="flex items-start gap-3">
        <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-primary/15 text-primary">
          <Building2 className="h-4 w-4" aria-hidden="true" />
        </span>
        <span className="min-w-0 flex-1">
          <span className="block truncate text-sm font-semibold text-foreground">{workspace.name}</span>
          <span className="mt-1 block text-xs text-muted-foreground">{roleLabel(workspace.role, t)}</span>
        </span>
      </div>
    </button>
  )
}

function MemberRow({ member, actorRole, onRoleChange, onRemove, busy }) {
  const { t } = useI18n()
  const manageable = canManage(actorRole, member.role)
  const roles = ROLE_OPTIONS[actorRole] || []

  return (
    <li className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-border bg-muted p-3">
      <div className="min-w-0">
        <p className="truncate text-sm font-medium text-foreground">{member.username || member.email || t('workspace.teamMember')}</p>
        {member.email && <p className="truncate text-xs text-muted-foreground">{member.email}</p>}
      </div>
      <div className="flex items-center gap-2">
        {manageable ? (
          <>
            <label className="sr-only" htmlFor={`member-role-${member.id}`}>{t('workspace.roleFor', { member: member.email || member.username || t('workspace.teamMember') })}</label>
            <select
              id={`member-role-${member.id}`}
              value={member.role}
              disabled={busy}
              onChange={(event) => onRoleChange(member, event.target.value)}
              className="rounded-md border border-border bg-background px-2 py-1.5 text-xs text-foreground focus:outline-none focus:ring-2 focus:ring-primary disabled:opacity-50"
            >
              {roles.map(role => <option key={role} value={role}>{roleLabel(role, t)}</option>)}
            </select>
            <button
              type="button"
              onClick={() => onRemove(member)}
              disabled={busy}
              className="rounded-md p-1.5 text-muted-foreground hover:bg-red-500/10 hover:text-red-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-red-400 disabled:opacity-50"
              aria-label={t('workspace.removeMemberLabel', { member: member.email || member.username || t('workspace.member') })}
            >
              <Trash2 className="h-4 w-4" aria-hidden="true" />
            </button>
          </>
        ) : (
          <span className="rounded-full bg-muted px-2 py-1 text-xs font-medium text-foreground">{roleLabel(member.role, t)}</span>
        )}
      </div>
    </li>
  )
}

function ReviewActionRow({ action, canDecide, reason, onReasonChange, onDecision, busy }) {
  const { t } = useI18n()
  const reviewEligibility = useActionReview(action, true)
  const emailReview = emailReviewPayload(action)
  const [emailPayloadAcknowledged, setEmailPayloadAcknowledged] = useState(false)

  useEffect(() => {
    setEmailPayloadAcknowledged(false)
  }, [emailReview?.contentHash])

  return (
    <li className="rounded-lg border border-border bg-muted p-3">
      <p className="text-sm font-medium text-foreground">{action.title || action.action_type}</p>
      {action.rationale && <p className="mt-1 text-xs text-muted-foreground">{action.rationale}</p>}
      {!reviewEligibility.canApprove && <p className="mt-2 text-xs text-amber-800" role="status">{t(reviewEligibility.reason)}</p>}
      {emailReview && (
        <section
          className="mt-3 rounded-lg border border-amber-400/30 bg-amber-500/[0.08] p-3"
          aria-labelledby={`workspace-email-review-${action.id}`}
          data-testid="workspace-email-payload-review"
        >
          <h4 id={`workspace-email-review-${action.id}`} className="text-xs font-semibold text-amber-800">
            {t('action.emailReview.title')}
          </h4>
          <p className="mt-1 text-xs leading-relaxed text-amber-800">
            {t('action.emailReview.description')}
          </p>
          <dl className="mt-3 space-y-2 text-xs">
            <div>
              <dt className="font-medium text-muted-foreground">{t('action.emailReview.recipient')}</dt>
              <dd className="mt-0.5 break-all text-foreground">{emailReview.recipient || '—'}</dd>
            </div>
            <div>
              <dt className="font-medium text-muted-foreground">{t('action.draft.subject')}</dt>
              <dd className="mt-0.5 break-words text-foreground">{emailReview.subject || '—'}</dd>
            </div>
            <div>
              <dt className="font-medium text-muted-foreground">{t('action.emailReview.message')}</dt>
              <dd className="mt-1 max-h-40 overflow-y-auto whitespace-pre-wrap break-words rounded-md border border-border bg-background p-2 leading-relaxed text-foreground">
                {emailReview.message || '—'}
              </dd>
            </div>
          </dl>
          {!emailReview.complete ? (
            <p className="mt-3 text-xs font-medium text-red-700" role="alert">
              {t('action.emailReview.incomplete')}
            </p>
          ) : canDecide ? (
            <label className="mt-3 flex cursor-pointer items-start gap-2 text-xs text-amber-800">
              <input
                type="checkbox"
                checked={emailPayloadAcknowledged}
                onChange={event => setEmailPayloadAcknowledged(event.target.checked)}
                className="mt-0.5 h-4 w-4 rounded border-border bg-background accent-amber-400"
              />
              <span>{t('action.emailReview.acknowledge')}</span>
            </label>
          ) : null}
        </section>
      )}
      {canDecide && (
        <div className="mt-3 flex flex-wrap gap-2">
          <label className="sr-only" htmlFor={`review-reason-${action.id}`}>{t('workspace.reviewReason')}</label>
          <input
            id={`review-reason-${action.id}`}
            value={reason}
            onChange={event => onReasonChange(action.id, event.target.value)}
            maxLength={1000}
            required
            placeholder={t('workspace.reviewReasonPlaceholder')}
              className="min-w-0 basis-full flex-1 rounded-md border border-border bg-background px-2.5 py-1.5 text-xs text-foreground placeholder:text-muted-foreground focus:outline-none focus:ring-2 focus:ring-primary sm:basis-auto"
          />
          <button type="button" disabled={busy || !reviewEligibility.canApprove || !reason.trim() || (emailReview && !emailPayloadAcknowledged)} onClick={() => onDecision(action.id, 'approve', emailReview?.contentHash)} className="inline-flex items-center gap-1 rounded-md bg-success px-2.5 py-1.5 text-xs font-semibold text-foreground hover:bg-success focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-emerald-300 disabled:opacity-50"><CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />{t('workspace.approve')}</button>
          <button type="button" disabled={busy || !reason.trim()} onClick={() => onDecision(action.id, 'reject')} className="inline-flex items-center gap-1 rounded-md border border-red-400/30 px-2.5 py-1.5 text-xs font-semibold text-red-700 hover:bg-red-500/10 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-red-300 disabled:opacity-50"><XCircle className="h-3.5 w-3.5" aria-hidden="true" />{t('workspace.reject')}</button>
        </div>
      )}
    </li>
  )
}

export default function WorkspaceTeamPage() {
  const { user } = useAuth()
  const { t, formatDate } = useI18n()
  const location = useLocation()
  const navigate = useNavigate()
  const [workspaces, setWorkspaces] = useState([])
  const [selectedWorkspaceId, setSelectedWorkspaceId] = useState(null)
  const [workspacePage, setWorkspacePage] = useState(1)
  const [workspacePagination, setWorkspacePagination] = useState(() => paginationFrom(null))
  const [members, setMembers] = useState([])
  const [memberPage, setMemberPage] = useState(1)
  const [memberPagination, setMemberPagination] = useState(() => paginationFrom(null))
  const [reviewActions, setReviewActions] = useState([])
  const [reviewPage, setReviewPage] = useState(1)
  const [reviewPagination, setReviewPagination] = useState(() => paginationFrom(null))
  const [pendingActions, setPendingActions] = useState([])
  const [reviewReasons, setReviewReasons] = useState({})
  const [workspaceName, setWorkspaceName] = useState('')
  const [inviteEmail, setInviteEmail] = useState('')
  const [inviteRole, setInviteRole] = useState('member')
  const [loading, setLoading] = useState(true)
  const [membersLoading, setMembersLoading] = useState(false)
  const [reviewsLoading, setReviewsLoading] = useState(false)
  const [creatingWorkspace, setCreatingWorkspace] = useState(false)
  const [savingWorkspaceIds, setSavingWorkspaceIds] = useState(() => new Set())
  const [error, setError] = useState('')
  const [workspaceError, setWorkspaceError] = useState('')
  const [membersError, setMembersError] = useState('')
  const [reviewsError, setReviewsError] = useState('')
  const [notice, setNotice] = useState('')
  const [invitation, setInvitation] = useState(null)
  const [copyStatus, setCopyStatus] = useState('')
  const workspaceLoadSequence = useRef(0)
  const memberLoadSequence = useRef(0)
  const reviewLoadSequence = useRef(0)
  const activeWorkspaceIdRef = useRef(null)
  const saving = creatingWorkspace
    || (selectedWorkspaceId != null && savingWorkspaceIds.has(selectedWorkspaceId))

  function setWorkspaceSaving(workspaceId, isSaving) {
    setSavingWorkspaceIds(current => workspaceSavingSet(current, workspaceId, isSaving))
  }

  const selectWorkspace = useCallback((workspaceId) => {
    if (workspaceId === activeWorkspaceIdRef.current) return
    activeWorkspaceIdRef.current = workspaceId
    memberLoadSequence.current += 1
    reviewLoadSequence.current += 1
    setSelectedWorkspaceId(workspaceId)
    setMembers([])
    setMemberPage(1)
    setMemberPagination(paginationFrom(null))
    setMembersError('')
    setMembersLoading(false)
    setReviewActions([])
    setReviewPage(1)
    setReviewPagination(paginationFrom(null))
    setPendingActions([])
    setReviewReasons({})
    setReviewsError('')
    setReviewsLoading(false)
    setInvitation(null)
    setCopyStatus('')
  }, [])

  const handleWorkspaceSelect = useCallback((workspaceId) => {
    setError('')
    setNotice('')
    selectWorkspace(workspaceId)
  }, [selectWorkspace])

  const loadWorkspaces = useCallback(async (page = 1) => {
    const sequence = ++workspaceLoadSequence.current
    setLoading(true)
    setWorkspaceError('')
    const result = await apiService.get(`/v1/workspaces?page=${page}&per_page=${PAGE_SIZE}`)
    if (sequence !== workspaceLoadSequence.current) return
    if (!result.success) {
      setWorkspaceError(result.error || t('workspace.error.loadWorkspaces'))
    } else {
      const nextWorkspaces = Array.isArray(result.data?.workspaces) ? result.data.workspaces : []
      setWorkspaces(nextWorkspaces)
      const pagination = paginationFrom(result.data?.pagination, page)
      setWorkspacePage(pagination.page)
      setWorkspacePagination(pagination)
      const activeWorkspaceId = activeWorkspaceIdRef.current
      selectWorkspace(nextWorkspaces.some(workspace => workspace.id === activeWorkspaceId)
        ? activeWorkspaceId
        : nextWorkspaces[0]?.id || null)
    }
    if (sequence === workspaceLoadSequence.current) setLoading(false)
  }, [selectWorkspace, t])

  const loadMembers = useCallback(async (workspaceId, page = 1) => {
    const sequence = ++memberLoadSequence.current
    setMemberPage(page)
    setMembers([])
    setMembersError('')
    setMemberPagination(paginationFrom(null, page))
    if (!workspaceId) {
      setMembersLoading(false)
      return
    }
    setMembersLoading(true)
    const result = await apiService.get(`/v1/workspaces/${workspaceId}/members?page=${page}&per_page=${PAGE_SIZE}`)
    if (!isCurrentWorkspaceLoad(
      workspaceId,
      activeWorkspaceIdRef.current,
      sequence,
      memberLoadSequence.current,
    )) return
    if (!result.success) {
      setMembersError(result.error || t('workspace.error.loadMembers'))
    } else {
      setMembers(Array.isArray(result.data?.members) ? result.data.members : [])
      const pagination = paginationFrom(result.data?.pagination, page)
      setMemberPage(pagination.page)
      setMemberPagination(pagination)
    }
    setMembersLoading(false)
  }, [t])

  const loadReviewActions = useCallback(async (workspace, page = 1) => {
    const sequence = ++reviewLoadSequence.current
    const workspaceId = workspace?.id
    setReviewPage(page)
    setReviewActions([])
    setReviewPagination(paginationFrom(null, page))
    setPendingActions([])
    setReviewsError('')
    if (!workspace) {
      setReviewsLoading(false)
      return
    }
    setReviewsLoading(true)
    const requests = [apiService.get('/v1/actions/pending')]
    if (REVIEWER_ROLES.has(workspace.role)) {
      requests.push(apiService.get(`/v1/workspaces/${workspaceId}/review-actions?page=${page}&limit=${PAGE_SIZE}`))
    }
    const [pendingResult, queueResult] = await Promise.all(requests)
    if (!isCurrentWorkspaceLoad(
      workspaceId,
      activeWorkspaceIdRef.current,
      sequence,
      reviewLoadSequence.current,
    )) return
    if (pendingResult.success) {
      setPendingActions((pendingResult.data?.pending || []).filter(action => action.requires_approval && !action.workspace_id))
    } else {
      setReviewsError(pendingResult.error || t('workspace.error.loadReviews'))
    }
    if (queueResult?.success) {
      setReviewActions(Array.isArray(queueResult.data?.actions) ? queueResult.data.actions : [])
      const pagination = paginationFrom(queueResult.data?.pagination, page)
      setReviewPage(pagination.page)
      setReviewPagination(pagination)
    } else if (queueResult) {
      setReviewsError(queueResult.error || t('workspace.error.loadReviews'))
    }
    setReviewsLoading(false)
  }, [t])

  useEffect(() => { loadWorkspaces(1) }, [loadWorkspaces])
  useEffect(() => {
    if (location.state?.workspaceInvitationAccepted) {
      setNotice(t('workspace.invitation.accepted'))
      // Clear router state only when the durable marker is available. React
      // Router may remount this route during replace; the next render consumes
      // the marker and restores the one-time notice instead of losing it.
      if (hasWorkspaceInvitationAccepted()) {
        navigate(location.pathname, { replace: true, state: null })
      }
      return
    }
    if (consumeWorkspaceInvitationAccepted()) {
      setNotice(t('workspace.invitation.accepted'))
    }
  }, [location.pathname, location.state, navigate, t])
  useEffect(() => {
    setMemberPage(1)
    setInvitation(null)
    setCopyStatus('')
    loadMembers(selectedWorkspaceId, 1)
  }, [loadMembers, selectedWorkspaceId])

  const selectedWorkspace = workspaces.find(workspace => workspace.id === selectedWorkspaceId)
  const actorRole = selectedWorkspace?.role
  const canManageMembers = Boolean(ROLE_OPTIONS[actorRole])
  const ownedWorkspaces = workspaces.filter(workspace => workspace.role === 'owner')
  const memberWorkspaces = workspaces.filter(workspace => workspace.role !== 'owner')
  const invitationExpiry = invitation?.expiresAt
    ? formatDate(invitation.expiresAt, { dateStyle: 'medium', timeStyle: 'short' })
    : ''
  useEffect(() => { loadReviewActions(selectedWorkspace, 1) }, [loadReviewActions, selectedWorkspace])

  async function createWorkspace(event) {
    event.preventDefault()
    const name = workspaceName.trim()
    if (!name) return
    setCreatingWorkspace(true)
    setError('')
    setNotice('')
    const result = await apiService.post('/v1/workspaces', { name })
    if (!result.success) {
      setError(result.error || t('workspace.error.create'))
    } else {
      const workspace = result.data?.workspace
      setWorkspaceName('')
      if (workspace) {
        setWorkspaces(current => [workspace, ...current])
        selectWorkspace(workspace.id)
      } else {
        loadWorkspaces()
      }
      setNotice(t('workspace.notice.created'))
    }
    setCreatingWorkspace(false)
  }

  async function inviteMember(event) {
    event.preventDefault()
    const email = inviteEmail.trim()
    if (!email || !selectedWorkspace) return
    const workspaceId = selectedWorkspace.id
    setWorkspaceSaving(workspaceId, true)
    setError('')
    setNotice('')
    setInvitation(null)
    setCopyStatus('')
    const result = await apiService.post(`/v1/workspaces/${workspaceId}/members`, { email, role: inviteRole })
    if (!isCurrentWorkspaceResult(workspaceId, activeWorkspaceIdRef.current)) {
      setWorkspaceSaving(workspaceId, false)
      return
    }
    if (!result.success) {
      setError(result.error || t('workspace.error.invite'))
    } else {
      const token = result.data?.invitation_token
      if (!isInvitationToken(token)) {
        setError(t('workspace.error.invitationTokenMissing'))
      } else {
        setInvitation({
          code: token,
          email,
          emailSent: Boolean(result.data?.email_sent),
          expiresAt: result.data?.expires_at,
          link: invitationLink(token),
          workspaceId,
        })
        setInviteEmail('')
        setInviteRole('member')
        setNotice(t('workspace.notice.invited'))
      }
    }
    setWorkspaceSaving(workspaceId, false)
  }

  async function copyInvitation(value, label, workspaceId) {
    try {
      if (!navigator.clipboard?.writeText) throw new Error('Clipboard unavailable')
      await navigator.clipboard.writeText(value)
      if (!isCurrentWorkspaceResult(workspaceId, activeWorkspaceIdRef.current)) return
      setCopyStatus(t('workspace.invitation.copied', { item: label }))
    } catch {
      if (!isCurrentWorkspaceResult(workspaceId, activeWorkspaceIdRef.current)) return
      setCopyStatus(t('workspace.invitation.copyFailed'))
    }
  }

  async function updateMemberRole(member, role) {
    if (!selectedWorkspace || role === member.role) return
    const workspaceId = selectedWorkspace.id
    setWorkspaceSaving(workspaceId, true)
    setError('')
    const result = await apiService.patch(`/v1/workspaces/${workspaceId}/members/${member.id}`, { role })
    if (!isCurrentWorkspaceResult(workspaceId, activeWorkspaceIdRef.current)) {
      setWorkspaceSaving(workspaceId, false)
      return
    }
    if (!result.success) {
      setError(result.error || t('workspace.error.role'))
    } else {
      setMembers(current => current.map(item => item.id === member.id ? { ...item, role } : item))
      setNotice(t('workspace.notice.roleUpdated'))
    }
    setWorkspaceSaving(workspaceId, false)
  }

  async function removeMember(member) {
    if (!selectedWorkspace) return
    if (!window.confirm(t('workspace.confirmRemove', {
      member: member.username || member.email || t('workspace.thisMember'),
      workspace: selectedWorkspace.name,
    }))) return
    const workspaceId = selectedWorkspace.id
    const nextPage = pageAfterRemoval(memberPage, members.length)
    setWorkspaceSaving(workspaceId, true)
    setError('')
    const result = await apiService.delete(`/v1/workspaces/${workspaceId}/members/${member.id}`)
    if (!isCurrentWorkspaceResult(workspaceId, activeWorkspaceIdRef.current)) {
      setWorkspaceSaving(workspaceId, false)
      return
    }
    if (!result.success) {
      setError(result.error || t('workspace.error.remove'))
    } else {
      setNotice(t('workspace.notice.removed'))
      if (nextPage !== memberPage) {
        loadMembers(workspaceId, nextPage)
      } else {
        setMembers(current => current.filter(item => item.id !== member.id))
        setMemberPagination(current => {
          const total = Math.max(0, current.total - 1)
          return { ...current, total, totalPages: Math.ceil(total / PAGE_SIZE) }
        })
      }
    }
    setWorkspaceSaving(workspaceId, false)
  }

  async function submitForReview(actionId) {
    if (!selectedWorkspace) return
    const workspaceId = selectedWorkspace.id
    setWorkspaceSaving(workspaceId, true)
    setError('')
    const result = await apiService.post(`/v1/workspaces/${workspaceId}/review-actions/${actionId}/submit`, {})
    if (!isCurrentWorkspaceResult(workspaceId, activeWorkspaceIdRef.current)) {
      setWorkspaceSaving(workspaceId, false)
      return
    }
    if (!result.success) {
      setError(result.error || t('workspace.error.submitReview'))
    } else {
      setNotice(t('workspace.notice.submittedReview'))
      loadReviewActions(selectedWorkspace, reviewPage)
    }
    setWorkspaceSaving(workspaceId, false)
  }

  async function decideReview(actionId, decision, acknowledgedContentHash) {
    if (!selectedWorkspace) return
    if (decision === 'approve') {
      const reviewAction = reviewActions.find(action => action.id === actionId)
      if (!reviewAction || reviewAction.workspace_id !== selectedWorkspace.id) {
        setError(t('action.review.scopeUnavailable'))
        return
      }
      const review = actionApprovalReview(reviewAction, { workspaceReview: true })
      if (!review.canApprove) {
        setError(t(review.reason))
        return
      }
    }
    const reason = reviewReasons[actionId]?.trim()
    if (!reason) return
    const workspaceId = selectedWorkspace.id
    const nextPage = pageAfterRemoval(reviewPage, reviewActions.length)
    setWorkspaceSaving(workspaceId, true)
    setError('')
    const result = await apiService.post(`/v1/workspaces/${workspaceId}/review-actions/${actionId}/decision`, {
      decision,
      reason,
      ...(decision === 'approve' && acknowledgedContentHash
        ? { acknowledged_content_hash: acknowledgedContentHash }
        : {}),
    })
    if (!isCurrentWorkspaceResult(workspaceId, activeWorkspaceIdRef.current)) {
      setWorkspaceSaving(workspaceId, false)
      return
    }
    if (!result.success) {
      setError(result.error || t('workspace.error.reviewDecision'))
    } else {
      setReviewReasons(current => ({ ...current, [actionId]: '' }))
      setNotice(t(decision === 'approve' ? 'workspace.notice.approved' : 'workspace.notice.rejected'))
      loadReviewActions(selectedWorkspace, nextPage)
    }
    setWorkspaceSaving(workspaceId, false)
  }

  return (
    <div className="min-h-screen bg-background text-foreground">
      <div className="mx-auto max-w-6xl px-4 pb-8 pt-16 sm:px-6 md:py-8">
        <header className="mb-8 flex flex-wrap items-start justify-between gap-4">
          <div className="flex items-start gap-3">
            <span className="flex h-10 w-10 items-center justify-center rounded-xl border border-primary/20 bg-primary/10 text-primary">
              <Users className="h-5 w-5" aria-hidden="true" />
            </span>
            <div>
              <h1 className="text-xl font-bold tracking-tight">{t('workspace.title')}</h1>
              <p className="mt-1 text-sm text-muted-foreground">{t('workspace.subtitle')}</p>
            </div>
          </div>
          <button
            type="button"
            onClick={() => loadWorkspaces(workspacePage)}
            disabled={loading}
            className="inline-flex items-center gap-2 rounded-lg border border-border px-3 py-2 text-sm text-foreground hover:bg-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary disabled:opacity-50"
          >
            <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} aria-hidden="true" />
            {t('common.refresh')}
          </button>
        </header>

        <div aria-live="polite" className="mb-5 space-y-2">
          {error && <p className="rounded-lg border border-red-500/30 bg-red-500/10 px-3 py-2 text-sm text-red-700">{error}</p>}
          {notice && <p className="rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-3 py-2 text-sm text-emerald-700">{notice}</p>}
        </div>

        <div className="grid gap-6 lg:grid-cols-[minmax(0,0.9fr)_minmax(0,1.35fr)]">
          <section aria-labelledby="workspaces-heading" className="space-y-5">
            <form onSubmit={createWorkspace} className="rounded-xl border border-border bg-muted p-4">
              <h2 className="text-sm font-semibold text-foreground">{t('workspace.createTitle')}</h2>
              <label htmlFor="workspace-name" className="mt-3 block text-xs font-medium text-foreground">{t('workspace.name')}</label>
              <div className="mt-2 flex gap-2">
                <input
                  id="workspace-name"
                  value={workspaceName}
                  onChange={event => setWorkspaceName(event.target.value)}
                  maxLength={120}
                  required
                  placeholder={t('workspace.namePlaceholder')}
                  className="min-w-0 flex-1 rounded-lg border border-border bg-background px-3 py-2 text-sm text-foreground placeholder:text-muted-foreground focus:outline-none focus:ring-2 focus:ring-primary"
                />
                <button type="submit" disabled={saving} className="inline-flex shrink-0 items-center gap-1.5 rounded-lg bg-primary px-3 py-2 text-sm font-semibold text-foreground hover:bg-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary disabled:opacity-50">
                  {saving ? <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" /> : <Plus className="h-4 w-4" aria-hidden="true" />}
                  {t('common.create')}
                </button>
              </div>
            </form>

            <div>
              <h2 id="workspaces-heading" className="text-sm font-semibold text-foreground">{t('workspace.yours')}</h2>
              {loading ? (
                <div className="flex items-center gap-2 py-6 text-sm text-muted-foreground" role="status"><Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" /> {t('workspace.loadingWorkspaces')}</div>
              ) : workspaceError && workspaces.length === 0 ? (
                <LoadError message={workspaceError} onRetry={() => loadWorkspaces(workspacePage)} />
              ) : workspaces.length === 0 ? (
                <div className="mt-3 rounded-xl border border-dashed border-border p-6 text-center">
                  <Building2 className="mx-auto h-7 w-7 text-muted-foreground" aria-hidden="true" />
                  <p className="mt-2 text-sm font-medium text-foreground">{t('workspace.empty.title')}</p>
                  <p className="mt-1 text-xs text-muted-foreground">{t('workspace.empty.description')}</p>
                </div>
              ) : (
                <div className="mt-3 space-y-4">
                  {workspaceError && <LoadError message={workspaceError} onRetry={() => loadWorkspaces(workspacePage)} compact />}
                  {ownedWorkspaces.length > 0 && <WorkspaceGroup label={t('workspace.owned')} workspaces={ownedWorkspaces} selectedWorkspaceId={selectedWorkspaceId} onSelect={handleWorkspaceSelect} />}
                  {memberWorkspaces.length > 0 && <WorkspaceGroup label={t('workspace.shared')} workspaces={memberWorkspaces} selectedWorkspaceId={selectedWorkspaceId} onSelect={handleWorkspaceSelect} />}
                  <PaginationControls page={workspacePage} totalPages={workspacePagination.totalPages} onPage={loadWorkspaces} />
                </div>
              )}
            </div>
          </section>

          <section aria-labelledby="team-heading" className="rounded-xl border border-border bg-muted p-5">
            <h2 id="team-heading" className="text-base font-semibold text-foreground">{selectedWorkspace ? t('workspace.teamHeading', { workspace: selectedWorkspace.name }) : t('workspace.team')}</h2>
            {!selectedWorkspace ? (
              <p className="mt-3 text-sm text-muted-foreground">{t('workspace.choose')}</p>
            ) : (
              <>
                <p className="mt-1 text-sm text-muted-foreground">{t('workspace.yourRole')}: <span className="font-medium text-foreground">{roleLabel(actorRole, t)}</span></p>
                {canManageMembers && (
                  <form onSubmit={inviteMember} className="mt-5 rounded-lg border border-primary/20 bg-primary/[0.06] p-4">
                    <h3 className="text-sm font-semibold text-primary">{t('workspace.addMemberTitle')}</h3>
                    <p id="invite-delivery-hint" className="mt-1 text-xs leading-5 text-primary">{t('workspace.invitation.deliveryHint')}</p>
                    <div className="mt-3 grid gap-2 sm:grid-cols-[minmax(0,1fr)_auto_auto]">
                      <label className="sr-only" htmlFor="invite-email">{t('workspace.email')}</label>
                      <input id="invite-email" type="email" value={inviteEmail} onChange={event => setInviteEmail(event.target.value)} required maxLength={254} autoComplete="email" aria-describedby="invite-delivery-hint" disabled={saving} placeholder="founder@example.com" className="min-w-0 rounded-lg border border-border bg-background px-3 py-2 text-base text-foreground placeholder:text-muted-foreground focus:outline-none focus:ring-2 focus:ring-primary disabled:opacity-50 sm:text-sm" />
                      <label className="sr-only" htmlFor="invite-role">{t('workspace.role')}</label>
                      <select id="invite-role" value={inviteRole} onChange={event => setInviteRole(event.target.value)} disabled={saving} className="rounded-lg border border-border bg-background px-3 py-2 text-base text-foreground focus:outline-none focus:ring-2 focus:ring-primary disabled:opacity-50 sm:text-sm">
                        {(ROLE_OPTIONS[actorRole] || []).map(role => <option key={role} value={role}>{roleLabel(role, t)}</option>)}
                      </select>
                      <button type="submit" disabled={saving} className="rounded-lg bg-primary px-3 py-2 text-sm font-semibold text-foreground hover:bg-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary disabled:opacity-50">{saving ? t('common.saving') : t('workspace.addMember')}</button>
                    </div>
                    {invitation?.workspaceId === selectedWorkspace.id && (
                      <div className="mt-4 space-y-3 rounded-lg border border-emerald-400/25 bg-emerald-500/[0.07] p-3" role="status">
                        <div>
                          <p className="text-sm font-semibold text-emerald-700">{t('workspace.invitation.ready')}</p>
                          <p className="mt-1 break-words text-xs leading-5 text-emerald-700">
                            {invitation.emailSent
                              ? t('workspace.invitation.emailSent', { email: invitation.email })
                              : t('workspace.invitation.noEmail', { email: invitation.email })}
                          </p>
                        </div>
                        <div>
                          <label htmlFor="invitation-link" className="text-xs font-medium text-foreground">{t('workspace.invitation.linkLabel')}</label>
                          <div className="mt-1 flex min-w-0 gap-2">
                            <input id="invitation-link" readOnly value={invitation.link} spellCheck="false" className="min-w-0 flex-1 rounded-md border border-border bg-background px-2.5 py-2 text-xs text-foreground focus:outline-none focus:ring-2 focus:ring-primary" />
                            <button type="button" onClick={() => copyInvitation(invitation.link, t('workspace.invitation.link'), invitation.workspaceId)} className="inline-flex shrink-0 items-center gap-1.5 rounded-md border border-border px-2.5 py-2 text-xs font-medium text-foreground hover:bg-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary">
                              <Copy className="h-3.5 w-3.5" aria-hidden="true" />
                              {t('workspace.invitation.copyLink')}
                            </button>
                          </div>
                        </div>
                        <div>
                          <label htmlFor="invitation-code" className="text-xs font-medium text-foreground">{t('workspace.invitation.codeLabel')}</label>
                          <div className="mt-1 flex min-w-0 gap-2">
                            <input id="invitation-code" readOnly value={invitation.code} spellCheck="false" className="min-w-0 flex-1 rounded-md border border-border bg-background px-2.5 py-2 font-mono text-xs text-foreground focus:outline-none focus:ring-2 focus:ring-primary" />
                            <button type="button" onClick={() => copyInvitation(invitation.code, t('workspace.invitation.code'), invitation.workspaceId)} className="inline-flex shrink-0 items-center gap-1.5 rounded-md border border-border px-2.5 py-2 text-xs font-medium text-foreground hover:bg-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary">
                              <Copy className="h-3.5 w-3.5" aria-hidden="true" />
                              {t('workspace.invitation.copyCode')}
                            </button>
                          </div>
                        </div>
                        {invitationExpiry && <p className="text-xs text-muted-foreground">{t('workspace.invitation.expires', { date: invitationExpiry })}</p>}
                        <p className="text-xs leading-5 text-amber-800">{t('workspace.invitation.keepPrivate')}</p>
                        <p className="min-h-5 text-xs text-emerald-700" aria-live="polite">{copyStatus}</p>
                      </div>
                    )}
                  </form>
                )}

                <div className="mt-5" aria-busy={membersLoading}>
                  {membersLoading ? (
                    <div className="flex items-center gap-2 py-6 text-sm text-muted-foreground" role="status"><Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" /> {t('workspace.loadingTeam')}</div>
                  ) : membersError ? (
                    <LoadError message={membersError} onRetry={() => loadMembers(selectedWorkspace.id, memberPage)} />
                  ) : members.length === 0 ? (
                    <p className="rounded-lg border border-dashed border-border p-5 text-center text-sm text-muted-foreground">{t('workspace.noMembers')}</p>
                  ) : (
                    <>
                      <ul aria-label={t('workspace.membersLabel')} className="space-y-2">
                        {members.map(member => <MemberRow key={member.id} member={member} actorRole={actorRole} onRoleChange={updateMemberRole} onRemove={removeMember} busy={saving} />)}
                      </ul>
                      <PaginationControls page={memberPage} totalPages={memberPagination.totalPages} onPage={page => loadMembers(selectedWorkspace.id, page)} disabled={saving} />
                    </>
                  )}
                </div>

                <section aria-labelledby="review-queue-heading" className="mt-6 border-t border-border pt-5">
                  <h3 id="review-queue-heading" className="text-sm font-semibold text-foreground">{t('workspace.peerReview')}</h3>
                  <p className="mt-1 text-xs text-muted-foreground">{t('workspace.peerReviewDescription')}</p>
                  {reviewsError && <LoadError message={reviewsError} onRetry={() => loadReviewActions(selectedWorkspace)} compact />}
                  {pendingActions.length > 0 && (
                    <div className="mt-4">
                      <h4 className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">{t('workspace.actionsReady')}</h4>
                      <ul className="mt-2 space-y-2">
                        {pendingActions.map(action => <li key={action.id} className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-border bg-muted p-3"><span className="min-w-0 text-sm text-foreground">{action.title || action.action_type}</span><button type="button" disabled={saving} onClick={() => submitForReview(action.id)} className="inline-flex items-center gap-1 rounded-md border border-primary/30 px-2.5 py-1.5 text-xs font-semibold text-primary hover:bg-primary/10 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary disabled:opacity-50"><Send className="h-3.5 w-3.5" aria-hidden="true" />{t('workspace.submit')}</button></li>)}
                      </ul>
                    </div>
                  )}
                  {REVIEWER_ROLES.has(actorRole) && (
                    <div className="mt-4" aria-busy={reviewsLoading}>
                      <h4 className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">{t('workspace.awaitingReview')}</h4>
                      {reviewsLoading ? <div className="mt-2 flex items-center gap-2 text-xs text-muted-foreground" role="status"><Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />{t('workspace.loadingReviews')}</div> : reviewsError ? null : reviewActions.length === 0 ? <p className="mt-2 text-xs text-muted-foreground">{t('workspace.noReviews')}</p> : (
                        <>
                          <ul className="mt-2 space-y-2">{reviewActions.map(action => <ReviewActionRow key={action.id} action={action} canDecide={action.user_id !== user?.id} reason={reviewReasons[action.id] || ''} onReasonChange={(id, reason) => setReviewReasons(current => ({ ...current, [id]: reason }))} onDecision={decideReview} busy={saving} />)}</ul>
                          <PaginationControls page={reviewPage} totalPages={reviewPagination.totalPages} onPage={page => loadReviewActions(selectedWorkspace, page)} disabled={saving} />
                        </>
                      )}
                    </div>
                  )}
                </section>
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
      <h3 className="mb-2 text-xs font-semibold uppercase tracking-wider text-muted-foreground">{label}</h3>
      <div className="space-y-2">
        {workspaces.map(workspace => <WorkspaceCard key={workspace.id} workspace={workspace} selected={workspace.id === selectedWorkspaceId} onSelect={onSelect} />)}
      </div>
    </div>
  )
}

function PaginationControls({ page, totalPages, onPage, disabled = false }) {
  const { t } = useI18n()
  if (totalPages <= 1) return null
  return (
    <nav aria-label={t('common.pagination')} className="mt-3 flex items-center justify-between gap-3 text-xs">
      <button type="button" disabled={disabled || page <= 1} onClick={() => onPage(page - 1)} className="rounded-md border border-border px-2.5 py-1.5 text-foreground hover:bg-muted disabled:opacity-40">
        {t('common.previous')}
      </button>
      <span className="text-muted-foreground">{t('common.pageOf', { page, totalPages })}</span>
      <button type="button" disabled={disabled || page >= totalPages} onClick={() => onPage(page + 1)} className="rounded-md border border-border px-2.5 py-1.5 text-foreground hover:bg-muted disabled:opacity-40">
        {t('common.next')}
      </button>
    </nav>
  )
}

function LoadError({ message, onRetry, compact = false }) {
  const { t } = useI18n()
  return (
    <div role="alert" className={`${compact ? 'mt-3' : 'mt-3 p-4'} flex flex-wrap items-center justify-between gap-2 rounded-lg border border-red-500/25 bg-red-500/10 px-3 py-2 text-xs text-red-700`}>
      <span>{message}</span>
      <button type="button" onClick={onRetry} className="rounded-md border border-red-300/30 px-2 py-1 font-medium hover:bg-red-500/10">{t('common.tryAgain')}</button>
    </div>
  )
}
