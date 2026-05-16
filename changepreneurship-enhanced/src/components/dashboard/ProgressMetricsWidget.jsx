/**
 * ProgressMetricsWidget — TASK-12
 * Personal progress metrics widget for the dashboard.
 * Shows readiness delta, 30-day action approval rate.
 */
import React, { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { TrendingUp, TrendingDown, Minus, Zap, ArrowRight } from 'lucide-react'
import apiService from '@/services/api.js'

export default function ProgressMetricsWidget() {
  const [data, setData] = useState(null)

  useEffect(() => {
    apiService.get('/v1/metrics/user-progress')
      .then(r => r.json?.())
      .then(d => { if (d && !d.error) setData(d) })
      .catch(() => {})
  }, [])

  if (!data) return null

  const delta = data.readiness_delta_vs_prev
  const DeltaIcon = delta > 0 ? TrendingUp : delta < 0 ? TrendingDown : Minus
  const deltaColor = delta > 0 ? 'text-emerald-400' : delta < 0 ? 'text-red-400' : 'text-gray-500'
  const approvalRate = data.approval_rate != null ? Math.round(data.approval_rate * 100) : null

  return (
    <div className="bg-gray-900/50 border border-gray-700/40 rounded-xl px-4 py-3 flex items-center gap-5 flex-wrap">
      {/* Readiness */}
      {data.current_readiness_score != null && (
        <div className="flex items-center gap-2">
          <span className="text-xs text-gray-500">Readiness</span>
          <span className="text-sm font-bold text-white">{data.current_readiness_score}/100</span>
          {delta != null && (
            <span className={`flex items-center gap-0.5 text-xs font-semibold ${deltaColor}`}>
              <DeltaIcon className="h-3 w-3" />
              {delta > 0 ? '+' : ''}{delta}
            </span>
          )}
        </div>
      )}

      {/* Actions */}
      {data.actions_proposed_30d != null && (
        <div className="flex items-center gap-2">
          <Zap className="h-3.5 w-3.5 text-yellow-400" />
          <span className="text-xs text-gray-400">
            <span className="text-white font-semibold">{data.actions_approved_30d}</span>
            /{data.actions_proposed_30d} actions approved
            {approvalRate != null && <span className="text-gray-600 ml-1">({approvalRate}%)</span>}
          </span>
        </div>
      )}

      <Link to="/action-center"
        className="ml-auto flex items-center gap-1 text-xs text-indigo-400 hover:text-indigo-300 transition-colors">
        Action Center <ArrowRight className="h-3 w-3" />
      </Link>
    </div>
  )
}
