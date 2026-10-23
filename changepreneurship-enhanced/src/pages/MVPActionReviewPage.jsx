import React, { useEffect, useState } from 'react';
import { AlertTriangle, CheckCircle, Compass, RefreshCw, ShieldAlert } from 'lucide-react';
import apiService from '../services/api';
import { useAuth } from '../contexts/AuthContext';
import { Link } from 'react-router';
import { useI18n } from '../contexts/I18nContext.jsx';
import { actionReviewPath } from '../lib/actionReview.js';
import { useActionReview } from '../lib/useActionReview.js';
import { Button } from '@/components/ui/button.jsx';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card.jsx';
import { Badge } from '@/components/ui/badge.jsx';

const StatusPill = ({ children, tone = 'cyan' }) => {
  const tones = {
    cyan: 'bg-primary/10 text-primary border-primary/30',
    emerald: 'bg-emerald-500/10 text-emerald-700 border-emerald-500/30',
    amber: 'bg-amber-500/10 text-amber-800 border-amber-500/30',
    red: 'bg-red-500/10 text-red-700 border-red-500/30',
    gray: 'bg-muted/10 text-foreground border-border/30',
  };
  return <span className={`inline-flex rounded-full border px-3 py-1 text-xs ${tones[tone] || tones.cyan}`}>{children}</span>;
};

const MVPActionReviewPage = () => {
  const { isAuthenticated } = useAuth();
  const { t } = useI18n();
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [journeyState, setJourneyState] = useState(null);
  const [actions, setActions] = useState([]);
  const [legacyActions, setLegacyActions] = useState([]);
  const ventureActions = journeyState?.venture?.id
    ? actions.filter((action) => action.action_data?.mvp_venture_id === journeyState.venture.id)
    : [];
  const currentAction = journeyState?.current_action || ventureActions[0] || null;
  const reviewEligibility = useActionReview(currentAction);
  const nextStep = journeyState?.next_step_card;

  const run = async (fn) => {
    setLoading(true);
    setError(null);
    try {
      await fn();
    } catch (err) {
      setError(err.message || String(err));
    } finally {
      setLoading(false);
    }
  };

  const refreshActions = async () => {
    const [canonicalResult, legacyResult] = await Promise.all([
      apiService.request('/v1/actions/history?per_page=20'),
      apiService.request('/mvp/actions?per_page=20'),
    ]);
    if (!canonicalResult.success) throw new Error(canonicalResult.error || 'Failed to load actions');
    setActions(canonicalResult.data?.history || []);
    setLegacyActions(legacyResult.success ? legacyResult.data?.legacy_history?.actions || [] : []);
  };

  const loadJourneyState = async ({ createAction = false } = {}) => {
    const result = await apiService.request('/mvp/journey-state', {
      method: 'POST',
      body: JSON.stringify({ create_action: createAction }),
    });
    if (!result.success) throw new Error(result.error || 'Failed to load journey state');
    setJourneyState(result.data?.journey_state);
    await refreshActions();
  };

  useEffect(() => {
    if (isAuthenticated) {
      run(() => loadJourneyState({ createAction: false }));
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [isAuthenticated]);

  const createNextAction = () => run(async () => {
    await loadJourneyState({ createAction: true });
  });

  if (!isAuthenticated) {
    return (
      <div className="min-h-screen bg-background p-8 text-foreground">
        <Card className="mx-auto max-w-2xl border-border bg-background text-foreground">
          <CardHeader>
            <CardTitle>Your venture journey</CardTitle>
            <CardDescription className="text-gray-400">Please log in to view your venture journey.</CardDescription>
          </CardHeader>
        </Card>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-background p-6 text-foreground">
      <div className="mx-auto max-w-6xl space-y-6">
        <div>
          <Badge className="mb-3 bg-cyan-500/10 text-cyan-300 border border-cyan-500/30">Your venture journey</Badge>
          <h1 className="text-3xl font-bold">A clear next step for your venture</h1>
          <p className="mt-2 max-w-4xl text-gray-400">
            {journeyState?.party_explanation || 'Build your venture step by step, with guidance that keeps the next move clear and proportionate.'}
          </p>
        </div>

        {error && (
          <div className="rounded-xl border border-red-500/30 bg-red-500/10 p-4 text-red-700">{error}</div>
        )}

        <Card className="border-border bg-background text-foreground">
          <CardHeader>
            <CardTitle className="flex items-center gap-2"><Compass className="h-5 w-5 text-cyan-400" /> Where you are now</CardTitle>
            <CardDescription className="text-gray-400">A simple view of your current direction and the action that can move your venture forward.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="flex flex-wrap gap-2">
              <StatusPill tone={nextStep?.blocked ? 'amber' : 'cyan'}>{journeyState?.mvp_status?.label || 'Getting your journey ready'}</StatusPill>
              {journeyState?.venture?.name && <StatusPill tone="gray">{journeyState.venture.name}</StatusPill>}
              <StatusPill tone={nextStep?.blocked ? 'amber' : 'emerald'}>
                {nextStep?.blocked ? 'A check is needed before moving on' : 'You can take a next step'}
              </StatusPill>
            </div>

            <div className="flex flex-wrap gap-3">
              <Button onClick={() => run(() => loadJourneyState({ createAction: false }))} disabled={loading} className="bg-cyan-600 hover:bg-cyan-500">
                <RefreshCw className="mr-2 h-4 w-4" /> Refresh journey
              </Button>
            </div>
          </CardContent>
        </Card>

        <div className="grid gap-6 lg:grid-cols-2">
          <Card className="border-border bg-background text-foreground">
            <CardHeader>
              <CardTitle className="flex items-center gap-2"><ShieldAlert className="h-5 w-5 text-amber-800" /> Next safe step</CardTitle>
              <CardDescription className="text-muted-foreground">The practical action the platform recommends right now.</CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              <div>
                <h2 className="text-xl font-semibold">{nextStep?.title || 'No next step loaded yet'}</h2>
                <p className="mt-2 text-sm text-muted-foreground">{nextStep?.why_this_now}</p>
              </div>

              {nextStep?.blocked && (
                <div className="rounded-xl border border-red-500/30 bg-red-500/10 p-4 text-sm text-red-700">
                  <div className="mb-1 flex items-center gap-2 font-semibold"><AlertTriangle className="h-4 w-4" /> Action blocked</div>
                  <p>{nextStep.unlock_condition || 'Resolve the blocker before continuing.'}</p>
                </div>
              )}

              <div className="flex flex-wrap gap-2">
                {!currentAction && <Button onClick={createNextAction} disabled={loading} className="bg-cyan-600 hover:bg-cyan-500">Create proposed action</Button>}
                {currentAction && (
                  <Button asChild className="bg-emerald-600 hover:bg-emerald-500"><Link to={actionReviewPath(currentAction)}>{t(currentAction.workspace_id != null ? 'action.review.openWorkspace' : 'action.review.open')}</Link></Button>
                )}
              </div>

              {currentAction && (
                <div className="rounded-xl border border-gray-800 bg-black/40 p-4">
                  <p className="font-medium text-white">{currentAction.title || 'Your proposed next action'}</p>
                  <p className="mt-1 text-sm text-gray-400">
                    {['PROPOSED', 'REVIEWED'].includes(currentAction.approval_status) && !reviewEligibility.canApprove
                      ? t(reviewEligibility.reason)
                      : 'Review the complete action and its current status before taking a next step.'}
                  </p>
                </div>
              )}
            </CardContent>
          </Card>

        </div>

        <Card className="border-border bg-background text-foreground">
          <CardHeader>
            <CardTitle className="flex items-center gap-2"><CheckCircle className="h-5 w-5 text-emerald-400" /> What we know so far</CardTitle>
            <CardDescription className="text-gray-400">A concise view of what is supported and what still needs checking.</CardDescription>
          </CardHeader>
          <CardContent className="grid gap-4 lg:grid-cols-3">
            <div className="rounded-xl border border-border bg-background p-4">
              <h3 className="font-semibold">Evidence</h3>
              <p className="mt-2 text-sm text-gray-400">{journeyState?.evidence_summary?.message}</p>
            </div>
            <div className="rounded-xl border border-border bg-background p-4">
              <h3 className="font-semibold">Assumptions</h3>
              <p className="mt-2 text-sm text-gray-400">{journeyState?.assumption_summary?.message}</p>
            </div>
            <div className="rounded-xl border border-border bg-background p-4">
              <h3 className="font-semibold">Risk</h3>
              <p className="mt-2 text-sm text-gray-400">
                {journeyState?.risk_summary?.is_hard_blocked
                  ? 'We need to resolve an important concern before recommending a more demanding step.'
                  : 'Your next step is chosen with care for what is known about your situation.'}
              </p>
            </div>
          </CardContent>
        </Card>

        {legacyActions.length > 0 && (
          <Card className="border-gray-800 bg-gray-950 text-white">
            <CardHeader>
              <CardTitle>Archived action history</CardTitle>
              <CardDescription className="text-gray-400">Older records are shown for context only. They are not editable or executable from this screen.</CardDescription>
            </CardHeader>
            <CardContent className="space-y-3">
              {legacyActions.map((action) => (
                <div key={action.id} className="rounded-xl border border-gray-800 bg-black/40 p-4">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <p className="font-medium">{action.title || action.action_type || `Action ${action.id}`}</p>
                    <StatusPill tone="gray">Archived · {action.status || 'historical'}</StatusPill>
                  </div>
                  {action.description && <p className="mt-2 text-sm text-gray-400">{action.description}</p>}
                  {action.created_at && <p className="mt-2 text-xs text-gray-500">Created {new Date(action.created_at).toLocaleDateString()}</p>}
                </div>
              ))}
            </CardContent>
          </Card>
        )}
      </div>
    </div>
  );
};

export default MVPActionReviewPage;
