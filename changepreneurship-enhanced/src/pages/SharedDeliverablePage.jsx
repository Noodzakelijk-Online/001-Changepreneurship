import React, { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router';
import { ArrowUpRight, FileText, Loader2, ShieldCheck } from 'lucide-react';
import apiService from '../services/api';
import { useI18n } from '../contexts/I18nContext.jsx';

export default function SharedDeliverablePage() {
  const { token } = useParams();
  const { locale } = useI18n();
  const isNl = locale === 'nl';

  const [payload, setPayload] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    let active = true;
    setLoading(true);
    apiService
      .get(`/v1/public/shared-deliverables/${encodeURIComponent(token || '')}`)
      .then((res) => {
        if (!active) return;
        if (res.success && res.data?.shared_deliverable) {
          setPayload(res.data.shared_deliverable);
          setError('');
        } else {
          setError(res.error || (isNl ? 'Deellink ongeldig of ingetrokken.' : 'Shared deliverable link is invalid or revoked.'));
        }
      })
      .catch(() => {
        if (active) setError(isNl ? 'Kon document niet laden.' : 'Could not load shared snapshot.');
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => { active = false; };
  }, [token, isNl]);

  const snapshot = payload?.snapshot || {};
  const fields = Array.isArray(snapshot.fields) ? snapshot.fields : [];

  return (
    <div className="min-h-screen bg-[#060b16] px-4 py-12 text-slate-100">
      <div className="mx-auto max-w-3xl space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <Link to="/" className="inline-flex items-center gap-2 text-sm font-semibold text-white">
            <ArrowUpRight className="h-5 w-5 text-cyan-300" aria-hidden="true" />
            Changepreneurship
          </Link>
          <span className="inline-flex items-center gap-1.5 rounded-full border border-cyan-400/25 bg-cyan-400/10 px-3 py-1 text-xs text-cyan-200">
            <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
            {isNl ? 'Alleen-lezen momentopname' : 'Read-only shared snapshot'}
          </span>
        </div>

        <div className="rounded-2xl border border-white/10 bg-[#0b1325] p-6 shadow-2xl">
          {loading ? (
            <div className="flex items-center justify-center py-14 text-sm text-slate-300">
              <Loader2 className="mr-2 h-5 w-5 animate-spin text-cyan-300" aria-hidden="true" />
              {isNl ? 'Snapshot laden…' : 'Loading shared deliverable…'}
            </div>
          ) : error || !payload ? (
            <div className="space-y-4 py-8 text-center">
              <h1 className="text-xl font-bold text-white">
                {isNl ? 'Deellink niet beschikbaar' : 'Shared snapshot unavailable'}
              </h1>
              <p className="text-sm text-slate-300">{error}</p>
              <Link to="/" className="inline-block rounded-lg bg-cyan-400 px-4 py-2 text-sm font-semibold text-slate-950">
                {isNl ? 'Naar Changepreneurship' : 'Go to Changepreneurship'}
              </Link>
            </div>
          ) : (
            <div className="space-y-6">
              <div className="border-b border-white/10 pb-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-cyan-300">
                    <FileText className="h-4 w-4" aria-hidden="true" />
                    {payload.title}
                  </div>
                  <span className="rounded-full border border-white/15 bg-white/5 px-2.5 py-0.5 text-xs font-semibold text-slate-200">
                    {snapshot.status || 'DRAFT'}
                  </span>
                </div>
                <h1 className="mt-2 text-2xl font-bold text-white">{snapshot.venture_name || payload.title}</h1>
                <div className="mt-2 flex flex-wrap gap-4 text-xs text-slate-400">
                  {snapshot.confidence_score != null && (
                    <span>Confidence: <strong className="text-slate-200">{snapshot.confidence_score}%</strong></span>
                  )}
                  {snapshot.evidence_count_at_generation != null && (
                    <span>Evidence items: <strong className="text-slate-200">{snapshot.evidence_count_at_generation}</strong></span>
                  )}
                  {payload.expires_at && (
                    <span>{isNl ? 'Verloopt op' : 'Expires'}: {String(payload.expires_at).slice(0, 10)}</span>
                  )}
                </div>
              </div>

              <div className="space-y-4">
                {fields.map((field) => (
                  <div key={field.label} className="rounded-xl border border-white/10 bg-white/[0.025] p-4">
                    <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                      {field.label}
                    </div>
                    <div className="mt-1.5 text-sm leading-6 text-slate-200 whitespace-pre-wrap break-words">
                      {typeof field.value === 'object' ? JSON.stringify(field.value, null, 2) : String(field.value)}
                    </div>
                  </div>
                ))}
              </div>

              <div className="border-t border-white/10 pt-4 flex flex-wrap items-center justify-between gap-3 text-xs text-slate-400">
                <span>Changepreneurship — Built for evidence-backed startups</span>
                <Link to="/" className="font-semibold text-cyan-300 hover:underline">
                  {isNl ? 'Stresstest je eigen idee →' : 'Stress-test your own venture →'}
                </Link>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
