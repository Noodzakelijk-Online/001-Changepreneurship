import React, { useState } from "react";
import { Link } from "react-router-dom";
import { CheckCircle, ArrowRight, Zap, Star, Building2, Rocket } from "lucide-react";
import { useAuth } from "../contexts/AuthContext.jsx";

const TIERS = [
  {
    id: "FREE",
    name: "Free",
    price: "$0",
    period: "forever",
    icon: Zap,
    accent: "cyan",
    description: "Validate your readiness before you build anything.",
    features: [
      "Phase 1–4 access",
      "Founder readiness assessment",
      "Venture record",
      "Market research",
      "Business pillars",
      "Basic action center",
      "Safety warnings",
    ],
    cta: "Get started free",
    ctaHref: "/register",
    highlighted: false,
  },
  {
    id: "EXPLORER",
    name: "Explorer",
    price: "$29",
    period: "per month",
    icon: Star,
    accent: "blue",
    description: "For founders actively testing and validating their concept.",
    features: [
      "Everything in Free",
      "Phase 5 — Concept testing",
      "AI phase summaries",
      "Evidence ledger",
      "Routing decision engine",
      "Version history",
      "Professional referral routing",
    ],
    cta: "Start exploring",
    ctaHref: "/register?tier=EXPLORER",
    highlighted: false,
  },
  {
    id: "BUILDER",
    name: "Builder",
    price: "$79",
    period: "per month",
    icon: Building2,
    accent: "purple",
    description: "For founders ready to build and launch their venture.",
    features: [
      "Everything in Explorer",
      "Phase 6 — Business development",
      "VOS (Venture Operating System)",
      "Full export package",
      "Contradiction detection",
      "Assumption tracker",
      "Mind map + value zone",
    ],
    cta: "Start building",
    ctaHref: "/register?tier=BUILDER",
    highlighted: true,
  },
  {
    id: "PRO",
    name: "Pro",
    price: "$149",
    period: "per month",
    icon: Rocket,
    accent: "rose",
    description: "For serious founders completing the full journey.",
    features: [
      "Everything in Builder",
      "Phase 7 — Business prototype testing",
      "Post-Journey Cockpit",
      "Closure & pivot planning",
      "Investor-ready narrative",
      "Priority support",
      "Unlimited history",
    ],
    cta: "Go Pro",
    ctaHref: "/register?tier=PRO",
    highlighted: false,
  },
];

const ACCENT_MAP = {
  cyan: {
    border: "border-cyan-500/30",
    bg: "bg-cyan-500/10",
    badge: "bg-cyan-500/20 text-cyan-300",
    btn: "bg-cyan-500 text-slate-950 hover:bg-cyan-400",
    check: "text-cyan-400",
    ring: "ring-cyan-500/30",
  },
  blue: {
    border: "border-blue-500/30",
    bg: "bg-blue-500/10",
    badge: "bg-blue-500/20 text-blue-300",
    btn: "bg-blue-500 text-white hover:bg-blue-400",
    check: "text-blue-400",
    ring: "ring-blue-500/30",
  },
  purple: {
    border: "border-purple-500/40",
    bg: "bg-purple-500/10",
    badge: "bg-purple-500/20 text-purple-300",
    btn: "bg-purple-500 text-white hover:bg-purple-400",
    check: "text-purple-400",
    ring: "ring-purple-500/40",
  },
  rose: {
    border: "border-rose-500/30",
    bg: "bg-rose-500/10",
    badge: "bg-rose-500/20 text-rose-300",
    btn: "bg-rose-500 text-white hover:bg-rose-400",
    check: "text-rose-400",
    ring: "ring-rose-500/30",
  },
};

export default function PricingPage() {
  return (
    <div className="min-h-screen bg-slate-950 text-white">
      <div className="mx-auto max-w-7xl px-4 py-16 sm:px-6 lg:px-8">
        {/* Header */}
        <div className="text-center mb-14">
          <h1 className="text-4xl font-black tracking-tight text-white sm:text-5xl">
            Honest pricing for{" "}
            <span className="bg-gradient-to-r from-cyan-400 to-purple-400 bg-clip-text text-transparent">
              serious founders
            </span>
          </h1>
          <p className="mt-4 text-lg text-slate-400 max-w-2xl mx-auto">
            Start free. Upgrade when you're ready to go further. Unlike other tools, we'll tell you to pause if your idea isn't ready yet.
          </p>
        </div>

        {/* Tier cards */}
        <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-4">
          {TIERS.map((tier) => {
            const a = ACCENT_MAP[tier.accent];
            const Icon = tier.icon;
            return (
              <div
                key={tier.id}
                className={`relative rounded-2xl border ${a.border} ${a.bg} p-6 flex flex-col gap-5 ${
                  tier.highlighted ? `ring-2 ${a.ring}` : ""
                }`}
                data-testid={`pricing-tier-${tier.id.toLowerCase()}`}
              >
                {tier.highlighted && (
                  <span className="absolute -top-3 left-1/2 -translate-x-1/2 text-[11px] font-bold uppercase tracking-widest px-3 py-1 rounded-full bg-purple-500 text-white">
                    Most popular
                  </span>
                )}
                <div className={`inline-flex items-center gap-2 text-xs font-semibold px-2.5 py-1 rounded-full w-fit ${a.badge}`}>
                  <Icon className="h-3.5 w-3.5" />
                  {tier.name}
                </div>

                <div>
                  <p className="text-3xl font-black text-white">{tier.price}</p>
                  <p className="text-xs text-slate-500 mt-0.5">{tier.period}</p>
                </div>

                <p className="text-sm text-slate-400 leading-relaxed">{tier.description}</p>

                <ul className="space-y-2 flex-1">
                  {tier.features.map((f) => (
                    <li key={f} className="flex items-start gap-2 text-xs text-slate-300">
                      <CheckCircle className={`h-3.5 w-3.5 shrink-0 mt-0.5 ${a.check}`} />
                      {f}
                    </li>
                  ))}
                </ul>

                <Link
                  to={tier.ctaHref}
                  className={`inline-flex items-center justify-center gap-2 rounded-lg px-4 py-2.5 text-sm font-semibold transition-colors ${a.btn}`}
                >
                  {tier.cta}
                  <ArrowRight className="h-4 w-4" />
                </Link>
              </div>
            );
          })}
        </div>

        {/* Footer note */}
        <p className="mt-10 text-center text-xs text-slate-600">
          All prices in USD. Cancel anytime. Existing in-progress users are not blocked retroactively.{" "}
          <Link to="/billing" className="text-slate-400 hover:text-white underline">Manage billing →</Link>
        </p>
      </div>
    </div>
  );
}
