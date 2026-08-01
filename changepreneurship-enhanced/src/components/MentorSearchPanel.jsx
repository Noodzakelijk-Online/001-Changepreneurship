/**
 * MentorSearchPanel — TASK-11
 * "Find Mentor" panel for the Action Center.
 * CEO §3.4: "Find a mentor before proceeding" is a valid routing action.
 * CEO §12.1: "The system PROPOSES. The user APPROVES. The system SENDS."
 */
import React, { useState } from 'react'
import { Link } from 'react-router'
import {
  Users,
  ChevronDown,
  ChevronRight,
  Loader2,
  CheckCircle2,
  ArrowRight,
  Star,
  MapPin,
} from 'lucide-react'
import { Button } from '@/components/ui/button.jsx'
import apiService from '@/services/api.js'

export default function MentorSearchPanel({ blockers = [], userType: _userType = 'STANDARD', onRefresh }) {
  const [open, setOpen] = useState(false)
  const [requesting, setRequesting] = useState(false)
  const [actionId, setActionId] = useState(null)
  const [expertiseTags, setExpertiseTags] = useState([])
  const [mentors, setMentors] = useState(null)
  const [searching, setSearching] = useState(false)
  const [integrationAvailable, setIntegrationAvailable] = useState(true)
  const [error, setError] = useState(null)

  const handleRequestMatch = async () => {
    setRequesting(true); setError(null)
    try {
      const res = await apiService.post('/v1/actions/mentors/request-match', {})
      if (!res.success) throw new Error(res.error || 'Could not create mentor match request.')
      const data = res.data || {}
      if (data?.action_id) {
        setActionId(data.action_id)
        setExpertiseTags(data.expertise_tags || [])
        onRefresh?.()
      }
    } catch (err) {
      setError(err.message || 'Could not create mentor match request.')
    } finally {
      setRequesting(false)
    }
  }

  const handleSearch = async (tags) => {
    setSearching(true); setError(null)
    try {
      const q = (tags || expertiseTags).join(',')
      const res = await apiService.post('/v1/actions/mentors', { q })
      const data = res.data || {}
      if (!res.success && data?.integration_available === false) {
        setIntegrationAvailable(false)
        setMentors(data?.mentors || [])
        return
      }
      if (!res.success) throw new Error(res.error || 'Could not search for mentors.')
      setIntegrationAvailable(data?.integration_available !== false)
      setMentors(data?.mentors || [])
      onRefresh?.()
    } catch (err) {
      setError(err.message || 'Could not search for mentors.')
    } finally {
      setSearching(false)
    }
  }

  return (
    <div className="bg-gray-900/60 border border-gray-700/50 rounded-xl overflow-hidden">
      {/* Header */}
      <button
        onClick={() => setOpen(v => !v)}
        className="w-full flex items-center justify-between px-4 py-3 hover:bg-white/[0.02] transition-colors group"
      >
        <div className="flex items-center gap-2.5">
          <Users className="h-4 w-4 text-indigo-400" />
          <span className="text-sm font-semibold text-white">Find a Mentor</span>
          <span className="text-[10px] text-gray-500 bg-gray-800/60 border border-gray-700/40 px-1.5 py-0.5 rounded-full">
            CEO §3.4
          </span>
        </div>
        {open
          ? <ChevronDown className="h-4 w-4 text-gray-500 group-hover:text-gray-300" />
          : <ChevronRight className="h-4 w-4 text-gray-500 group-hover:text-gray-300" />}
      </button>

      {open && (
        <div className="border-t border-gray-700/50 px-4 py-4 space-y-4">
          {/* Context */}
          <p className="text-sm text-gray-300 leading-relaxed">
            Mentors can help you navigate blockers, industry-specific challenges, and growth decisions.
            Requesting a match creates a <span className="text-indigo-300 font-medium">PROPOSED</span> action 
            for you to review — no outreach is sent automatically.
          </p>

          {blockers.length > 0 && (
            <div className="bg-amber-500/8 border border-amber-500/20 rounded-lg px-3 py-2">
              <p className="text-xs text-amber-300 font-semibold mb-1">Current blockers that a mentor could help with:</p>
              <ul className="space-y-0.5">
                {blockers.slice(0, 3).map((b, i) => {
                  const msg = typeof b === 'string' ? b : (b?.message || b?.code || JSON.stringify(b))
                  return <li key={i} className="text-xs text-amber-200/80">• {msg}</li>
                })}
              </ul>
            </div>
          )}

          {/* Action — request match */}
          {!actionId && (
            <Button
              onClick={handleRequestMatch}
              disabled={requesting}
              className="bg-indigo-500/15 border border-indigo-500/25 text-indigo-300 hover:bg-indigo-500/25 w-full text-sm"
            >
              {requesting
                ? <><Loader2 className="h-3.5 w-3.5 animate-spin mr-2" /> Creating match request…</>
                : <><Users className="h-3.5 w-3.5 mr-2" /> Request Mentor Match</>}
            </Button>
          )}

          {/* Confirmation */}
          {actionId && (
            <div className="bg-emerald-500/10 border border-emerald-500/25 rounded-lg px-3 py-3 space-y-2">
              <div className="flex items-center gap-2">
                <CheckCircle2 className="h-4 w-4 text-emerald-400 flex-shrink-0" />
                <p className="text-sm text-emerald-300 font-semibold">Match request created</p>
              </div>
              {expertiseTags.length > 0 && (
                <div className="flex flex-wrap gap-1.5 mt-1">
                  {expertiseTags.map(tag => (
                    <span key={tag} className="text-[10px] bg-indigo-500/10 border border-indigo-500/20 text-indigo-300 px-2 py-0.5 rounded-full">
                      {tag}
                    </span>
                  ))}
                </div>
              )}
              <p className="text-xs text-gray-400">
                The action is in your pending list with status <span className="text-yellow-300">PROPOSED</span>. 
                Approve it to proceed.
              </p>

              {/* Optional: search now */}
              {!mentors && (
                <Button
                  onClick={() => handleSearch(expertiseTags)}
                  disabled={searching}
                  size="sm"
                  className="bg-white/5 border border-white/10 text-gray-300 hover:bg-white/10 text-xs mt-1"
                >
                  {searching
                    ? <><Loader2 className="h-3 w-3 animate-spin mr-1.5" /> Searching…</>
                    : <><Star className="h-3 w-3 mr-1.5" /> Preview matching mentors</>}
                </Button>
              )}
            </div>
          )}

          {/* Mentor results */}
          {mentors !== null && (
            <div>
              {!integrationAvailable ? (
                <div className="text-xs text-gray-500 bg-gray-800/40 rounded-lg px-3 py-2">
                  Mentor search is currently unavailable. Mentors will be displayed when the integration is active.
                  Your match request has been saved for when it becomes available.
                </div>
              ) : mentors.length === 0 ? (
                <div className="text-xs text-gray-500 bg-gray-800/40 rounded-lg px-3 py-2">
                  No mentors found for your expertise tags. Try requesting a match with different context.
                </div>
              ) : (
                <div className="space-y-2">
                  <p className="text-xs font-semibold text-gray-500 uppercase tracking-wide">
                    {mentors.length} mentor{mentors.length !== 1 ? 's' : ''} found
                  </p>
                  {mentors.slice(0, 3).map(m => (
                    <div key={m.id} className="bg-gray-800/60 border border-gray-700/40 rounded-lg px-3 py-2.5">
                      <div className="flex items-start justify-between gap-2">
                        <div>
                          <p className="text-sm font-semibold text-white">{m.name}</p>
                          <div className="flex items-center gap-1.5 mt-0.5 flex-wrap">
                            {(m.expertise || []).slice(0, 3).map(e => (
                              <span key={e} className="text-[10px] text-indigo-300 bg-indigo-500/10 border border-indigo-500/15 px-1.5 py-0.5 rounded-full">{e}</span>
                            ))}
                          </div>
                          {m.location && (
                            <div className="flex items-center gap-1 mt-1 text-[11px] text-gray-500">
                              <MapPin className="h-2.5 w-2.5" />{m.location}
                            </div>
                          )}
                          {m.bio && <p className="text-xs text-gray-400 mt-1 line-clamp-2">{m.bio}</p>}
                        </div>
                        {m.match_score && (
                          <span className="text-xs font-bold text-emerald-400 flex-shrink-0">
                            {Math.round((m.match_score || 0) * 100)}%
                          </span>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}

          {error && (
            <p className="text-xs text-red-400">{error}</p>
          )}

          {/* Link to action center */}
          {actionId && (
            <Link to="/action-center" className="flex items-center gap-1.5 text-xs text-indigo-400 hover:text-indigo-300">
              View in Action Center <ArrowRight className="h-3 w-3" />
            </Link>
          )}
        </div>
      )}
    </div>
  )
}
