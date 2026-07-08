import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { CreditCard, Star, AlertTriangle, CheckCircle, ArrowRight } from "lucide-react";
import apiService from "../services/api.js";

const TIER_LABELS = {
  FREE: "Free",
  EXPLORER: "Explorer",
  BUILDER: "Builder",
  PRO: "Pro",
};

const STATUS_STYLES = {
  ACTIVE:    "text-emerald-400 bg-emerald-500/10 border-emerald-500/20",
  TRIALING:  "text-blue-400 bg-blue-500/10 border-blue-500/20",
  CANCELLED: "text-amber-400 bg-amber-500/10 border-amber-500/20",
  EXPIRED:   "text-red-400 bg-red-500/10 border-red-500/20",
};

export default function BillingPage() {
  const [subscription, setSubscription] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    apiService.get("/v1/billing/subscription")
      .then(res => {
        if (res?.success) setSubscription(res.data);
        else setError(res?.error || "Failed to load subscription");
      })
      .catch(() => setError("Unable to load billing information"))
      .finally(() => setLoading(false));
  }, []);

  if (loading) return (
    <div className="min-h-screen bg-slate-950 text-white flex items-center justify-center">
      <p className="text-slate-400 text-sm">Loading billing info…</p>
    </div>
  );

  const tier = subscription?.effective_tier || "FREE";
  const status = subscription?.status || "ACTIVE";
  const periodEnd = subscription?.period_end;

  return (
    <div className="min-h-screen bg-slate-950 text-white">
      <div className="mx-auto max-w-2xl px-4 py-12 sm:px-6">
        <h1 className="text-2xl font-black text-white mb-8">Billing & Subscription</h1>

        {error && (
          <div className="mb-6 rounded-lg border border-amber-500/30 bg-amber-500/10 px-4 py-3 text-sm text-amber-300 flex items-center gap-2">
            <AlertTriangle className="h-4 w-4 shrink-0" />
            {error}
          </div>
        )}

        {/* Current plan */}
        <div className="rounded-2xl border border-slate-700/50 bg-slate-800/30 p-6 space-y-4 mb-6">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-slate-300 uppercase tracking-wide">Current plan</h2>
            <span className={`text-xs font-semibold px-2.5 py-1 rounded-full border ${STATUS_STYLES[status] || STATUS_STYLES.ACTIVE}`}>
              {status}
            </span>
          </div>

          <div className="flex items-center gap-3">
            <CreditCard className="h-8 w-8 text-cyan-400" />
            <div>
              <p className="text-xl font-black text-white">{TIER_LABELS[tier] || tier}</p>
              {periodEnd && (
                <p className="text-xs text-slate-500 mt-0.5">
                  {status === "CANCELLED" ? "Access until" : "Renews"}: {new Date(periodEnd).toLocaleDateString()}
                </p>
              )}
            </div>
          </div>

          {tier === "FREE" && (
            <div className="rounded-lg border border-cyan-500/20 bg-cyan-500/5 px-3 py-2 text-xs text-cyan-300">
              You're on the Free plan. Upgrade to unlock Phase 5 and beyond.
            </div>
          )}
        </div>

        {/* Upgrade CTA */}
        {tier !== "PRO" && (
          <div className="rounded-2xl border border-purple-500/30 bg-purple-500/10 p-6 mb-6">
            <div className="flex items-start gap-3">
              <Star className="h-5 w-5 text-purple-400 shrink-0 mt-0.5" />
              <div className="flex-1">
                <p className="text-sm font-semibold text-white mb-1">Upgrade your plan</p>
                <p className="text-xs text-slate-400 mb-4">
                  Unlock more phases, AI summaries, evidence ledger, and the full post-journey cockpit.
                </p>
                <Link
                  to="/pricing"
                  className="inline-flex items-center gap-2 rounded-lg bg-purple-500 px-4 py-2 text-sm font-semibold text-white hover:bg-purple-400 transition-colors"
                >
                  See all plans
                  <ArrowRight className="h-4 w-4" />
                </Link>
              </div>
            </div>
          </div>
        )}

        {/* Manage subscription note */}
        <div className="text-center text-xs text-slate-600 mt-8">
          To cancel, change plan, or update payment details, contact us at{" "}
          <a href="mailto:billing@changepreneurship.com" className="text-slate-400 hover:text-white underline">
            billing@changepreneurship.com
          </a>
          . Payments processed via Stripe.
        </div>
      </div>
    </div>
  );
}
