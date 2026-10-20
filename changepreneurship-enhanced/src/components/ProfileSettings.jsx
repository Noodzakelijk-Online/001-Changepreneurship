import React, { useEffect, useState } from "react";
import { useAssessment } from "../contexts/AssessmentContext";
import { useAuth } from "../contexts/AuthContext";
import { Link } from "react-router";
import { useI18n } from "../contexts/I18nContext.jsx";
import { Label } from "@/components/ui/label.jsx";
import { Button } from "@/components/ui/button.jsx";
import {
  Card,
  CardContent,
  CardHeader,
} from "@/components/ui/card.jsx";
import { Upload, Sparkles, FileText } from "lucide-react";
import {
  buildResumeImportFeedback,
  validateResumeFile,
} from './resumeImportRecovery.js';

const RESUME_FEEDBACK_STYLES = {
  success: 'border-emerald-500/20 bg-emerald-500/[0.07] text-emerald-700',
  warning: 'border-amber-500/20 bg-amber-500/[0.07] text-amber-800',
  error: 'border-red-500/20 bg-red-500/[0.07] text-red-700',
};

const ProfileSettingsContent = () => {
  const { userProfile } = useAssessment();
  const { user, apiService } = useAuth();
  const { locale } = useI18n();
  const text = (nl, en) => locale === 'nl' ? nl : en;
  const [resumeFile, setResumeFile] = useState(null);
  const [resumeFeedback, setResumeFeedback] = useState(null);
  const [resumeLoading, setResumeLoading] = useState(false);
  const [resumeAnalysis, setResumeAnalysis] = useState(null);
  const [resumeData, setResumeData] = useState(null);
  const [resumeInputKey, setResumeInputKey] = useState(0);
  const [profileLoadError, setProfileLoadError] = useState('');
  const [profileReload, setProfileReload] = useState(0);
  const sessionNotes = Object.entries(userProfile || {}).filter(([key, value]) => key !== 'email' && value !== '' && value != null);

  useEffect(() => {
    let cancelled = false;
    const loadProfile = async () => {
      const profileSession = apiService.captureSession();
      setProfileLoadError('');
      try {
        const result = await apiService.getProfile();
        if (cancelled || result?.stale || !apiService.isSessionCurrent(profileSession)) return;
        if (!result.success) { setProfileLoadError(result.error || 'Background information is unavailable.'); return; }
        setResumeAnalysis(result.data?.profile?.resume_analysis || null);
        setResumeData(result.data?.profile?.resume_data || null);
      } catch {
        if (!cancelled && apiService.isSessionCurrent(profileSession)) setProfileLoadError('Background information could not be loaded. Please try again.');
      }
    };
    loadProfile();
    return () => { cancelled = true; };
  }, [apiService, profileReload]);

  const handleResumeUpload = async () => {
    const fileValidation = validateResumeFile(resumeFile);
    if (fileValidation) {
      setResumeFeedback(fileValidation);
      return;
    }

    setResumeLoading(true);
    setResumeFeedback(null);
    try {
      const result = await apiService.uploadResume(resumeFile);
      const feedback = buildResumeImportFeedback(result);
      if (!result?.success) {
        setResumeFeedback(feedback);
        if (feedback.clearFile) {
          setResumeFile(null);
          setResumeInputKey((key) => key + 1);
        }
        return;
      }

      setResumeData(result.data?.parsed_data || null);
      setResumeAnalysis(result.data?.analysis || null);

      setResumeFeedback(feedback);
      setResumeFile(null);
      setResumeInputKey((key) => key + 1);
    } catch {
      setResumeFeedback(buildResumeImportFeedback(null));
    } finally {
      setResumeLoading(false);
    }
  };

  const handleResumeFileChange = (event) => {
    if (resumeFeedback?.kind === 'ambiguous_network') {
      setResumeInputKey((key) => key + 1);
      return;
    }
    const file = event.target.files?.[0] || null;
    if (!file) return;
    const fileValidation = validateResumeFile(file);
    if (fileValidation) {
      setResumeFile(null);
      setResumeInputKey((key) => key + 1);
      setResumeFeedback(fileValidation);
      return;
    }
    setResumeFeedback(null);
    setResumeFile(file);
  };

  return (
    <div className="cp-page">
      <header className="cp-page-heading">
        <div><h1>{text('Jouw achtergrond', 'Your background')}</h1><p>{text('Voeg je ervaring toe als extra context. Je antwoorden in de route blijven leidend.', 'Add your experience as optional context. Your journey answers remain the starting point.')}</p></div>
        <Link className="cp-action cp-action-secondary" to="/account-settings">{text('Accountinstellingen', 'Account settings')}</Link>
      </header>
      <div className="grid gap-6 xl:grid-cols-[minmax(230px,0.65fr)_minmax(0,1.35fr)] items-start">
      <section className="cp-panel p-6" aria-labelledby="background-account-heading">
        <h2 id="background-account-heading" className="text-lg font-semibold">{text('Je account', 'Your account')}</h2>
        <dl className="my-5 space-y-4 text-sm">
          <div><dt className="text-muted-foreground">{text('Gebruikersnaam', 'Username')}</dt><dd className="break-words">{user?.username}</dd></div>
          <div><dt className="text-muted-foreground">{text('E-mailadres', 'Email')}</dt><dd className="break-all">{user?.email}</dd></div>
        </dl>
        <p className="text-sm text-muted-foreground">{text('Beheer je gebruikersnaam, wachtwoord en taal via Accountinstellingen.', 'Manage your username, password and language in Account settings.')}</p>
        {sessionNotes.length > 0 && <details className="mt-5 border-t pt-4 text-sm">
          <summary>{text('Eerdere notities uit deze sessie', 'Earlier notes from this session')}</summary>
          <p className="mt-3 text-muted-foreground">{text('Deze oudere notities zijn niet als accountgegevens opgeslagen.', 'These earlier notes were not saved as account details.')}</p>
          <dl className="mt-3 space-y-2">{sessionNotes.map(([key, value]) => <div key={key}><dt className="text-muted-foreground">{key.replace(/([A-Z])/g, ' $1')}</dt><dd className="break-words">{typeof value === 'object' ? JSON.stringify(value) : String(value)}</dd></div>)}</dl>
        </details>}
      </section>

      <Card className="w-full bg-card border-border text-foreground">
        <CardHeader>
          <h2 className="flex items-center gap-2 text-lg font-semibold">
            <Sparkles className="h-5 w-5 text-primary" />
            {text('Ervaring uit je cv', 'Experience from your CV')}
          </h2>
          <p className="text-sm text-muted-foreground">
            Optional CV enrichment. This is additive, not mandatory. If the resume is sparse, the system treats it as a weak signal and still relies on assessment answers.
          </p>
        </CardHeader>
        <CardContent className="space-y-5">
          {profileLoadError && <div role="alert" className="rounded-xl border border-amber-300 bg-amber-50 p-4 text-sm text-amber-900"><p>{profileLoadError}</p><Button type="button" variant="outline" className="mt-3" onClick={() => setProfileReload(value => value + 1)}>{text('Opnieuw proberen', 'Try again')}</Button></div>}
          <div className="rounded-2xl border border-border bg-background p-4">
            <div className="flex items-start justify-between gap-4 mb-4">
              <div>
                <Label htmlFor="resume-upload" className="mb-1 block text-sm font-semibold text-foreground">Upload Resume / CV</Label>
                <p className="text-xs text-muted-foreground">Accepted formats: PDF or TXT, up to 5 MB. Best used to enrich founder-fit, venture-fit, and recommendations.</p>
              </div>
              <FileText aria-hidden="true" className="h-5 w-5 text-primary" />
            </div>
            <input
              id="resume-upload"
              key={resumeInputKey}
              type="file"
              accept=".pdf,.txt"
              onChange={handleResumeFileChange}
              aria-describedby={resumeFeedback ? 'resume-upload-feedback' : undefined}
              className="block w-full text-sm text-muted-foreground file:mr-4 file:rounded-lg file:border-0 file:bg-primary/15 file:px-3 file:py-2 file:text-sm file:font-medium file:text-primary hover:file:bg-primary/20"
            />
            <div className="mt-4 flex items-center gap-3">
              <Button
                type="button"
                onClick={handleResumeUpload}
                disabled={resumeLoading || !resumeFile || resumeFeedback?.kind === 'ambiguous_network'}
                aria-busy={resumeLoading}
                className="bg-primary hover:bg-primary/90 text-primary-foreground"
              >
                <Upload aria-hidden="true" className="h-4 w-4 mr-2" />
                {resumeLoading ? 'Analyzing...' : 'Analyze Resume'}
              </Button>
            </div>
            {resumeFeedback && (
              <div
                id="resume-upload-feedback"
                role={resumeFeedback.tone === 'success' ? 'status' : 'alert'}
                className={`mt-4 space-y-2 rounded-xl border p-3 text-sm ${RESUME_FEEDBACK_STYLES[resumeFeedback.tone]}`}
                data-testid={`resume-import-feedback-${resumeFeedback.kind}`}
              >
                <p className="font-semibold">{resumeFeedback.title}</p>
                <p className="leading-relaxed text-foreground">{resumeFeedback.message}</p>
                <p className="leading-relaxed text-foreground">
                  <span className="font-semibold text-foreground">Next:</span>{' '}
                  {resumeFeedback.nextAction}
                </p>
                {resumeFeedback.kind === 'ambiguous_network' && (
                  <button
                    type="button"
                    onClick={() => globalThis.location?.reload()}
                    className="min-h-11 rounded-md border border-amber-300/25 px-3 py-2 text-xs font-medium text-amber-800 hover:bg-amber-400/10"
                  >
                    {resumeFeedback.actionLabel}
                  </button>
                )}
              </div>
            )}
          </div>

          {resumeData?.inferred_profile && (
            <div className="rounded-2xl border border-border bg-background p-4 space-y-3">
              <div className="text-sm font-semibold text-foreground">Extracted Signals</div>
              <div className="grid md:grid-cols-2 gap-3 text-sm">
                <div className="rounded-xl border border-border bg-card p-3">
                  <div className="text-muted-foreground text-xs mb-1">Current Role</div>
                  <div className="text-foreground">{resumeData.inferred_profile.current_role || 'Not detected'}</div>
                </div>
                <div className="rounded-xl border border-border bg-card p-3">
                  <div className="text-muted-foreground text-xs mb-1">Years Experience</div>
                  <div className="text-foreground">{resumeData.inferred_profile.years_experience ?? 'Not detected'}</div>
                </div>
                <div className="rounded-xl border border-border bg-card p-3 md:col-span-2">
                  <div className="text-muted-foreground text-xs mb-1">Skill Clusters</div>
                  <div className="text-foreground">{(resumeData.inferred_profile.skill_clusters || []).join(', ') || 'No strong clusters detected'}</div>
                </div>
                <div className="rounded-xl border border-border bg-card p-3 md:col-span-2">
                  <div className="text-muted-foreground text-xs mb-1">Industry Signals</div>
                  <div className="text-foreground">{(resumeData.inferred_profile.industries || []).join(', ') || 'No clear domain specialization detected'}</div>
                </div>
              </div>
            </div>
          )}

          {resumeAnalysis && (
            <div className="rounded-2xl border border-primary/20 bg-accent p-4 space-y-4">
              <div>
                <div className="text-xs uppercase tracking-wide text-primary font-semibold mb-2">Analysis Summary</div>
                <p className="text-sm text-foreground leading-relaxed">{resumeAnalysis.summary}</p>
              </div>

              <div>
                <div className="text-sm font-semibold text-foreground mb-2">Founder Strengths</div>
                <ul className="list-disc pl-5 space-y-1 text-sm text-muted-foreground">
                  {(resumeAnalysis.founder_strengths || []).map((item, idx) => <li key={idx}>{item}</li>)}
                </ul>
              </div>

              <div>
                <div className="text-sm font-semibold text-foreground mb-2">Likely Venture Fit</div>
                <ul className="list-disc pl-5 space-y-1 text-sm text-muted-foreground">
                  {(resumeAnalysis.venture_fit?.strongest_matches || []).map((item, idx) => <li key={idx}>{item}</li>)}
                </ul>
              </div>

              <div>
                <div className="text-sm font-semibold text-foreground mb-2">Potential Gaps</div>
                <ul className="list-disc pl-5 space-y-1 text-sm text-muted-foreground">
                  {(resumeAnalysis.possible_gaps || []).map((item, idx) => <li key={idx}>{item}</li>)}
                </ul>
              </div>

              <div>
                <div className="text-sm font-semibold text-foreground mb-2">Recommended Use</div>
                <ul className="list-disc pl-5 space-y-1 text-sm text-muted-foreground">
                  {(resumeAnalysis.recommendations || []).map((item, idx) => <li key={idx}>{item}</li>)}
                </ul>
              </div>
            </div>
          )}
        </CardContent>
      </Card>
      </div>
    </div>
  );
};

// A new owner/session must not inherit already-loaded private resume state or
// selected files. Keys contain only owner ID/generation, never bearer tokens.
const ProfileSettings = () => {
  const { user, apiService } = useAuth();
  const generation = apiService.captureSession().generation;
  return <ProfileSettingsContent key={`${user?.id ?? "anonymous"}:${generation}`} />;
};

export default ProfileSettings;
