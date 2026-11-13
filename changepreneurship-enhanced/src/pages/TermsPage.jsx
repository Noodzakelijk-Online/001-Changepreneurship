import React from 'react';
import { Link } from 'react-router';
import { ArrowLeft, FileCheck2 } from 'lucide-react';
import { useI18n } from '../contexts/I18nContext.jsx';

export default function TermsPage() {
  const { locale } = useI18n();
  const isNl = locale === 'nl';

  const sections = isNl
    ? [
        {
          title: '1. Toepassingsgebied en geen professioneel advies',
          body: 'Changepreneurship biedt gestructureerde venture-building hulpmiddelen, rekenmodellen en optionele AI-ondersteunde analyses. Inhoud en berekeningen op het platform vormen ondersteuning bij besluitvorming en zijn uitdrukkelijk geen juridisch, fiscaal, financieel of beleggingsadvies. Raadpleeg een gekwalificeerde adviseur voordat je juridische of financiële verbintenissen aangaat.',
        },
        {
          title: '2. Intellectueel eigendom van oprichters',
          body: 'Jij behoudt het volledige eigendom over alle ideeën, klantnotities, antwoorden, aannames en geüploade gegevens die je in jouw werkruimte invoert, evenals de rapporten die exclusief op basis van jouw invoer worden gegenereerd.',
        },
        {
          title: '3. Prepaid Venture Credits en betalingen',
          body: 'De kernfuncties vereisen geen doorlopend abonnement. Optionele AI-inzichten werken met prepaid credits (EUR 0,10 per credit tegen werkelijke toerekenbare providerkosten × 2,5). Geverifieerde nieuwe accounts ontvangen eenmalig 15 startercredits. Aanvullingen zijn beschikbaar vanaf 100 credits (EUR 10,00) via iDEAL of betaalkaart (Stripe). Mislukte AI-uitvoeringen zonder geleverde waarde worden automatisch teruggeboekt naar het creditsaldo.',
        },
        {
          title: '4. Verantwoord gebruik en beschikbaarheid',
          body: 'Gebruik het platform niet voor geautomatiseerde scraping, beveiligingstests zonder toestemming, misleidende dataverzameling of onrechtmatige verwerking van persoonsgegevens van derden.',
        },
        {
          title: '5. Aansprakelijkheid en toepasselijk recht',
          body: 'Ondernemen brengt risico’s met zich mee; Changepreneurship garandeert geen commercieel succes of financiering. Voor zover wettelijk toegestaan is de aansprakelijkheid beperkt tot het bedrag dat in de voorafgaande 12 maanden aan prepaid credits is afgenomen. Op deze voorwaarden is Nederlands recht van toepassing.',
        },
      ]
    : [
        {
          title: '1. Platform Scope & Non-Advisory Disclaimer',
          body: 'Changepreneurship provides structured venture-building workflows, financial calculators, and optional AI-assisted diagnostics. Outputs are decision-support tools only and do not constitute legal, tax, accounting, financial, or regulated investment advice. Always consult a qualified professional before signing legal agreements or making capital commitments.',
        },
        {
          title: '2. Founder Intellectual Property Ownership',
          body: 'You retain 100% ownership of your venture concepts, assessment inputs, customer notes, evidence records, and outputs generated within your workspace. We do not claim rights to your startup IP or share private founder data publicly without explicit sharing actions initiated by you.',
        },
        {
          title: '3. Prepaid Venture Credits & Billing',
          body: 'Core venture-building workflows are not gated behind a recurring subscription. Optional metered AI workflows use prepaid Venture Credits (€0.10 per credit, billed at 2.5× attributable provider cost with upfront estimates and explicit approval). Verified accounts receive 15 starter credits. Credit top-ups start at 100 credits (€10.00) via Card or iDEAL through Stripe Checkout. Failed executions where no output is delivered are refunded to your credit balance.',
        },
        {
          title: '4. Acceptable Use',
          body: 'You agree not to abuse public validation links or share tokens for spam, phishing, unauthorized security probing, or unlawful processing of third-party personal data.',
        },
        {
          title: '5. Liability & Governing Law',
          body: 'Building a startup carries inherent uncertainty and Changepreneurship makes no guarantee of commercial success or fundraising outcomes. To the maximum extent permitted by law, aggregate liability is capped at prepaid credits consumed in the preceding 12 months. These terms are governed by the laws of the Netherlands and applicable EU consumer/business protections.',
        },
      ];

  return (
    <main className="min-h-screen bg-background px-4 py-12 text-foreground sm:px-6">
      <div className="mx-auto max-w-3xl space-y-8">
        <div>
          <Link to="/" className="inline-flex items-center gap-1.5 text-sm text-primary hover:underline">
            <ArrowLeft className="h-4 w-4" aria-hidden="true" />
            {isNl ? 'Terug naar startpagina' : 'Back to home'}
          </Link>
          <div className="mt-4 flex items-center gap-3">
            <FileCheck2 className="h-6 w-6 text-primary" aria-hidden="true" />
            <h1 className="text-3xl font-bold tracking-tight">
              {isNl ? 'Gebruiksvoorwaarden' : 'Terms of Service'}
            </h1>
          </div>
          <p className="mt-2 text-sm text-muted-foreground">
            {isNl
              ? 'Duidelijke voorwaarden voor het gebruik van Changepreneurship.'
              : 'Clear, founder-friendly terms governing your use of Changepreneurship.'}
          </p>
        </div>

        <div className="space-y-6 rounded-2xl border border-border bg-card p-6 sm:p-8">
          {sections.map((section) => (
            <section key={section.title} className="space-y-2">
              <h2 className="text-lg font-semibold text-foreground">{section.title}</h2>
              <p className="text-sm leading-relaxed text-muted-foreground">{section.body}</p>
            </section>
          ))}
        </div>

        <div className="flex flex-wrap gap-4 text-sm text-muted-foreground">
          <Link to="/privacy-notice" className="text-primary underline underline-offset-4">
            {isNl ? 'Privacyinformatie' : 'Privacy Notice'}
          </Link>
          <Link to="/pricing" className="text-primary underline underline-offset-4">
            {isNl ? 'Prijzen & Credits' : 'Pricing & Credits'}
          </Link>
        </div>
      </div>
    </main>
  );
}
