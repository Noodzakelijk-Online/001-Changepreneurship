/**
 * ChangeImpactModal — shows downstream propagation when an answer changes.
 *
 * CEO doc Section 3.2: changes in early phases cascade downstream. This
 * modal makes that explicit so the user understands consequences.
 *
 * Props:
 *   isOpen       : boolean
 *   onClose      : () => void
 *   impactResult : { severity_level, affected_outputs, recommendation, summary }
 */
import { X, AlertTriangle, ArrowRight, CheckCircle2, ChevronRight } from 'lucide-react';
import { useNavigate } from 'react-router-dom';

const SEVERITY_CONFIG = {
  1: { label: 'Low impact',      color: 'text-green-400',  ring: 'ring-green-500/20', bg: 'bg-green-500/10' },
  2: { label: 'Moderate impact', color: 'text-yellow-400', ring: 'ring-yellow-500/20', bg: 'bg-yellow-500/10' },
  3: { label: 'High impact',     color: 'text-orange-400', ring: 'ring-orange-500/20', bg: 'bg-orange-500/10' },
  4: { label: 'Critical impact', color: 'text-red-400',    ring: 'ring-red-500/20',   bg: 'bg-red-500/10'   },
  5: { label: 'Hard stop',       color: 'text-red-300',    ring: 'ring-red-500/30',   bg: 'bg-red-900/30'   },
};

const PHASE_LABELS = {
  self_discovery:          'Self Discovery',
  idea_discovery:          'Idea Discovery',
  market_research:         'Market Research',
  business_pillars:        'Business Pillars',
  product_concept_testing: 'Product Concept Testing',
  business_development:    'Business Development',
  business_prototype:      'Business Prototype Testing',
};

const PHASE_SLUGS = {
  self_discovery:          'self-discovery-assessment',
  idea_discovery:          'idea-discovery',
  market_research:         'market-research',
  business_pillars:        'business-pillars-planning',
  product_concept_testing: 'product-concept-testing',
  business_development:    'business-development',
  business_prototype:      'business-prototype-testing',
};

export default function ChangeImpactModal({ isOpen, onClose, impactResult }) {
  const navigate = useNavigate();

  if (!isOpen || !impactResult) return null;

  const {
    severity_level = 1,
    affected_outputs = [],
    recommendation = '',
    summary = '',
  } = impactResult;

  const config = SEVERITY_CONFIG[Math.min(severity_level, 5)] || SEVERITY_CONFIG[1];

  return (
    <>
      {/* Backdrop */}
      <div
        className="fixed inset-0 bg-black/70 backdrop-blur-sm z-50"
        onClick={onClose}
      />

      {/* Modal */}
      <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
        <div className="relative w-full max-w-lg rounded-xl bg-[#111118] border border-white/10 shadow-2xl overflow-hidden">

          {/* Header */}
          <div className={`px-6 py-4 border-b border-white/10 flex items-start gap-3 ${config.bg}`}>
            <AlertTriangle className={`h-5 w-5 mt-0.5 shrink-0 ${config.color}`} />
            <div className="flex-1 min-w-0">
              <h3 className="text-sm font-semibold text-white">Your change affects downstream phases</h3>
              <p className={`text-xs mt-0.5 ${config.color}`}>{config.label}</p>
            </div>
            <button
              onClick={onClose}
              className="text-slate-500 hover:text-slate-300 transition-colors shrink-0"
            >
              <X className="h-4 w-4" />
            </button>
          </div>

          {/* Body */}
          <div className="px-6 py-4 space-y-4">

            {/* Summary */}
            {summary && (
              <p className="text-xs text-slate-400 leading-relaxed">{summary}</p>
            )}

            {/* Affected outputs */}
            {affected_outputs.length > 0 && (
              <div className="space-y-2">
                <p className="text-[11px] font-medium text-slate-500 uppercase tracking-wide">
                  Affected phases / outputs
                </p>
                <ul className="space-y-1.5">
                  {affected_outputs.map((item, i) => {
                    const phaseId = typeof item === 'string' ? item : item.phase_id || item.id;
                    const label   = PHASE_LABELS[phaseId] || phaseId;
                    const slug    = PHASE_SLUGS[phaseId];
                    const needsAction = item.action_required !== false;
                    return (
                      <li key={i} className="flex items-center gap-2 text-xs">
                        {needsAction
                          ? <ArrowRight className="h-3.5 w-3.5 text-orange-400 shrink-0" />
                          : <CheckCircle2 className="h-3.5 w-3.5 text-slate-600 shrink-0" />
                        }
                        <span className={needsAction ? 'text-slate-200' : 'text-slate-500'}>{label}</span>
                        {item.note && <span className="text-slate-600">— {item.note}</span>}
                        {needsAction && slug && (
                          <button
                            onClick={() => { navigate(`/assessment/${slug}`); onClose(); }}
                            className="ml-auto text-indigo-400 hover:text-indigo-300 flex items-center gap-0.5 transition-colors"
                          >
                            Go <ChevronRight className="h-3 w-3" />
                          </button>
                        )}
                      </li>
                    );
                  })}
                </ul>
              </div>
            )}

            {/* Recommendation */}
            {recommendation && (
              <div className="rounded-lg border border-white/5 bg-white/[0.02] px-4 py-3">
                <p className="text-[11px] font-medium text-slate-500 uppercase tracking-wide mb-1">
                  Recommendation
                </p>
                <p className="text-xs text-slate-300 leading-relaxed">{recommendation}</p>
              </div>
            )}
          </div>

          {/* Footer */}
          <div className="px-6 py-3 border-t border-white/10 flex justify-end gap-3">
            <button
              onClick={onClose}
              className="px-4 py-1.5 rounded-lg text-xs text-slate-400 hover:text-white border border-white/10 hover:border-white/20 transition-colors"
            >
              Got it — I'll review these
            </button>
          </div>
        </div>
      </div>
    </>
  );
}
