import React from "react";
import { ArrowRight, CheckCircle2, Coins, CreditCard, Gift, ReceiptText, Scale } from "lucide-react";
import { Link } from "react-router";
import { useAuth } from "../contexts/AuthContext.jsx";
import { useI18n } from "../contexts/I18nContext.jsx";

export default function PricingPage() {
  const { isAuthenticated } = useAuth();
  const { locale } = useI18n();
  const isNl = locale === "nl";

  const principles = isNl
    ? [
        [Coins, "Betaal alleen voor toerekenbaar verbruik", "Een actie kost alleen credits als er directe provider- of rekenkosten zijn."],
        [Scale, "Werkelijke kosten × 2,5 (€0,10/credit)", "Transparante berekening tegen 2,5× toerekenbare providerkosten. Geen verborgen abonnementen."],
        [ReceiptText, "Directe kassabonnen & terugboekingen", "Elke afschrijving heeft een bon; mislukte AI-uitvoering zonder resultaat wordt teruggestort."],
      ]
    : [
        [Coins, "Pay for attributable usage", "A resource-consuming action is priced only when it has a direct provider cost."],
        [Scale, "Actual cost × 2.5 (€0.10/credit)", "The billed amount uses a clear 2.5× markup. There are no recurring subscription tiers or surprise debt."],
        [ReceiptText, "Receipts and automatic refunds", "Every charge has a ledger receipt; failed paid work is reversed when no value is delivered."],
      ];

  return (
    <div className="min-h-screen bg-background text-foreground">
      <div className="mx-auto max-w-5xl px-4 py-16 sm:px-6">
        <header className="mx-auto max-w-2xl text-center">
          <p className="text-xs font-semibold uppercase tracking-[0.16em] text-primary">
            {isNl ? "Transparant verbruik" : "Usage economics"}
          </p>
          <h1 className="mt-3 text-4xl font-black tracking-tight sm:text-5xl">
            {isNl ? "Heldere prijzen voor echt verbruik." : "Clear pricing for real resource use."}
          </h1>
          <p className="mt-5 text-lg leading-relaxed text-muted-foreground">
            {isNl
              ? "Changepreneurship verkoopt geen toegang via verplichte abonnementen. Kernworkflows en calculators zijn gratis; optionele AI-inzichten werken met vooraf goedgekeurde prepaid credits."
              : "Changepreneurship does not lock core workflows behind subscription tiers. Calculators and validation tools are free; optional AI insights show their estimate before you approve."}
          </p>
        </header>

        <section className="mt-12 grid gap-5 md:grid-cols-3">
          {principles.map(([Icon, title, body]) => (
            <article key={title} className="rounded-2xl border border-border bg-muted p-6">
              {React.createElement(Icon, { className: "h-6 w-6 text-primary", "aria-hidden": "true" })}
              <h2 className="mt-5 text-lg font-bold">{title}</h2>
              <p className="mt-2 text-sm leading-relaxed text-muted-foreground">{body}</p>
            </article>
          ))}
        </section>

        <section className="mt-8 grid gap-5 md:grid-cols-2">
          <div className="rounded-2xl border border-border bg-card p-6">
            <div className="flex items-center gap-2 text-sm font-semibold text-primary">
              <Gift className="h-5 w-5" aria-hidden="true" />
              {isNl ? "15 gratis startercredits" : "15 starter Venture Credits"}
            </div>
            <p className="mt-2 text-sm leading-relaxed text-muted-foreground">
              {isNl
                ? "Na bevestiging van je e-mailadres ontvang je eenmalig 15 startercredits om AI-inzichten uit te proberen — genoeg voor meerdere AI-syntheses naast alle gratis tools."
                : "Verify your email address to unlock 15 starter credits — enough to test multiple AI insight runs alongside unlimited zero-credit venture tools."}
            </p>
          </div>
          <div className="rounded-2xl border border-border bg-card p-6">
            <div className="flex items-center gap-2 text-sm font-semibold text-primary">
              <CreditCard className="h-5 w-5" aria-hidden="true" />
              {isNl ? "Opwaarderen vanaf 100 credits (€10)" : "Top up from 100 credits (€10.00)"}
            </div>
            <p className="mt-2 text-sm leading-relaxed text-muted-foreground">
              {isNl
                ? "Eenmalige aankopen zonder automatische verlenging. Betaal veilig via iDEAL of betaalkaart via Stripe Checkout."
                : "One-time purchases only — never auto-renewed. Pay securely with Card or iDEAL via Stripe Checkout."}
            </p>
          </div>
        </section>

        <section className="mx-auto mt-10 max-w-2xl rounded-2xl border border-primary/25 bg-primary/5 p-7 text-center">
          <CheckCircle2 className="mx-auto h-6 w-6 text-emerald-700" aria-hidden="true" />
          <h2 className="mt-4 text-xl font-bold">
            {isNl ? "Bekijk altijd de schatting vóór je uitgeeft." : "See the full picture before spending."}
          </h2>
          <p className="mt-2 text-sm leading-relaxed text-muted-foreground">
            {isNl
              ? "Je tegoedpagina toont je actuele saldo, de kostenregel en iedere bon. Gecachete of lokale acties kosten 0 credits."
              : "Your usage screen shows your balance, cost rule and every receipt. Cached or zero-cost work is free."}
          </p>
          <div className="mt-6 flex flex-wrap items-center justify-center gap-3">
            {isAuthenticated ? (
              <Link to="/billing" className="inline-flex items-center gap-2 rounded-lg bg-primary px-4 py-2.5 text-sm font-semibold text-primary-foreground transition-colors">
                {isNl ? "Bekijk tegoed & bonnen" : "View usage and receipts"} <ArrowRight className="h-4 w-4" aria-hidden="true" />
              </Link>
            ) : (
              <Link to="/login" className="inline-flex items-center gap-2 rounded-lg bg-primary px-4 py-2.5 text-sm font-semibold text-primary-foreground transition-colors">
                {isNl ? "Start gratis of log in" : "Start free or sign in"} <ArrowRight className="h-4 w-4" aria-hidden="true" />
              </Link>
            )}
            <Link to="/terms" className="inline-flex items-center rounded-lg border border-border px-4 py-2.5 text-sm font-medium text-foreground hover:bg-muted">
              {isNl ? "Gebruiksvoorwaarden" : "Terms of Service"}
            </Link>
          </div>
        </section>
      </div>
    </div>
  );
}
