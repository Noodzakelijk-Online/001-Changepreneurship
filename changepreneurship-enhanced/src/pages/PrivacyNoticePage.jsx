import { useEffect, useRef } from 'react';
import { Link } from 'react-router';
import { ArrowLeft, ShieldCheck } from 'lucide-react';
import { useI18n } from '../contexts/I18nContext.jsx';

const CONTENT = {
  nl: {
    title: 'Je gegevens, jouw keuzes.', label: 'Privacyinformatie', back: 'Terug naar de website',
    intro: 'Lees vóór het aanmaken van een account welke gegevens de applicatie gebruikt en welke keuzes je hebt.',
    draft: 'Deze informatie beschrijft de huidige software. De definitieve verantwoordelijke, contactgegevens, bewaartermijnen en afspraken met dienstverleners moeten vóór een publieke productielancering worden bevestigd. Dit is nog geen afgeronde privacyverklaring voor productie. Gebruik in een testomgeving alleen fictieve gegevens.',
    sections: [
      ['Account en venture', 'Je gebruikersnaam, e-mailadres en wachtwoord worden gebruikt voor je account. Je wachtwoord wordt gehasht opgeslagen. Antwoorden, venture-componenten, doelen, bewijs en acties worden bij je account bewaard zodat je later verder kunt. Deel alleen informatie die nodig is en upload geen persoonsgegevens van anderen zonder passende bevoegdheid.'],
      ['Optionele AI en koppelingen', 'AI-analyse is een afzonderlijke handeling en vereist de toestemming en gebruiksvoorwaarden die de applicatie op dat moment controleert. Daarvoor kan relevante ingevoerde informatie naar de ingestelde AI-dienst worden gestuurd. Een externe accountkoppeling of verzendactie is geen gevolg van alleen registreren. Controleer toestemming, kosten en inhoud voordat je een optionele actie bevestigt.'],
      ['Samenwerken en bedrijfsdocumenten', 'Toegang tot gedeelde werkruimtes hangt af van je rol. Het interne documentencentrum heeft afzonderlijke toegangsrechten. De deelinstellingen van een gekoppeld document blijven gelden: een bestand dat voor iedereen met de link leesbaar is, wordt niet privé doordat het in dit centrum staat.'],
      ['Browseropslag en betalingen', 'De applicatie gebruikt browsersessieopslag voor je sessie en bewaart bepaalde voorkeuren en werkconcepten in de browser. Gebruik een eigen browserprofiel en log uit op een gedeeld apparaat. Optionele tegoedaankopen lopen via Stripe Checkout wanneer dit is ingesteld; de applicatie vraagt geen kaartnummer in haar eigen formulieren.'],
      ['Inzien, exporteren en verwijderen', 'Na inloggen vind je de bestaande gegevens- en verwijderfuncties bij Privacy en je toestemmingen bij Instellingen. Verwijdering van een account is niet hetzelfde als het terughalen van informatie die al aan een externe ontvanger is verstuurd. Juridische bewaarplichten en de precieze termijnen moeten door de beheerder worden vastgesteld.'],
      ['Geen automatische zekerheid', 'De Brain helpt gegevens en besluiten verbinden. Een score of advies is geen bewezen waarheid, toestemming om te starten of vervanging van passend professioneel advies. Jij beoordeelt wat relevant is en welke acties je wilt uitvoeren.'],
    ], contact: 'Verantwoordelijke en contact', pending: 'Nog niet bevestigd door de beheerder.',
  },
  en: {
    title: 'Your data, your choices.', label: 'Privacy information', back: 'Back to the website',
    intro: 'Before creating an account, read what information the application uses and which choices you have.',
    draft: 'This information describes the current software. The final controller, contact details, retention periods and service-provider arrangements must be confirmed before a public production launch. This is not yet a completed production privacy notice. Use only fictional information in a test environment.',
    sections: [
      ['Account and venture', 'Your username, email address and password are used for your account. Your password is stored as a hash. Answers, venture components, goals, evidence and actions are stored with your account so you can return to your work. Share only necessary information and do not upload other people’s personal information without appropriate authority.'],
      ['Optional AI and connections', 'AI analysis is a separate action subject to the consent and usage conditions checked by the application at that time. Relevant entered information may be sent to the configured AI service. Registering does not itself connect an external account or send a message. Review consent, costs and content before confirming an optional action.'],
      ['Collaboration and company documents', 'Shared-workspace access depends on your role. The internal document centre has separate access controls. Linked documents retain their own sharing settings: a file readable by anyone with its link does not become private by appearing in this centre.'],
      ['Browser storage and payments', 'The application uses browser session storage for your session and keeps certain preferences and drafts in the browser. Use your own browser profile and sign out on shared devices. Optional credit purchases use Stripe Checkout when configured; the application does not ask for a card number in its own forms.'],
      ['Access, export and deletion', 'After signing in, existing data and deletion controls are available under Privacy, and consent controls under Settings. Deleting an account does not recall information already sent to an external recipient. Legal retention obligations and specific periods must be established by the operator.'],
      ['No automatic certainty', 'The Brain helps connect information and decisions. A score or suggestion is not verified truth, permission to launch or a replacement for appropriate professional advice. You assess relevance and choose which actions to take.'],
    ], contact: 'Controller and contact', pending: 'Not yet confirmed by the operator.',
  },
};

export default function PrivacyNoticePage() {
  const { locale, setLocale } = useI18n();
  const headingRef = useRef(null);
  useEffect(() => {
    // A footer link must open the notice at its beginning, not at the previous
    // page's scroll position. Run only on entry; locale changes keep focus and
    // reading position under the visitor's control.
    headingRef.current?.focus({ preventScroll: true });
    window.scrollTo({ top: 0, left: 0, behavior: 'instant' });
  }, []);
  const copy = CONTENT[locale] || CONTENT.en;
  const operator = import.meta.env.VITE_PRIVACY_OPERATOR?.trim();
  const email = import.meta.env.VITE_PRIVACY_EMAIL?.trim();
  const validEmail = email && /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email);
  return (
    <main className="min-h-screen bg-background px-5 py-10 text-foreground" lang={locale === 'nl' ? 'nl' : 'en'}>
      <div className="mx-auto max-w-3xl">
        <div className="mb-10 flex flex-wrap items-center justify-between gap-4">
          <Link to="/" className="inline-flex min-h-11 items-center gap-2 underline"><ArrowLeft size={18} aria-hidden="true" />{copy.back}</Link>
          <div className="flex gap-2" aria-label="Language / Taal">
            {['nl', 'en'].map(language => <button key={language} type="button" onClick={() => setLocale(language)} aria-pressed={locale === language} className="min-h-11 min-w-11 rounded border px-3 font-semibold">{language.toUpperCase()}</button>)}
          </div>
        </div>
        <p className="mb-3 flex items-center gap-2 text-primary"><ShieldCheck size={20} aria-hidden="true" />{copy.label}</p>
        <h1 ref={headingRef} tabIndex={-1} className="text-4xl font-semibold tracking-tight">{copy.title}</h1>
        <p className="mt-5 text-lg leading-relaxed">{copy.intro}</p>
        <aside className="my-8 rounded-lg border border-amber-300 bg-amber-50 p-5 text-sm leading-relaxed text-amber-950">{copy.draft}</aside>
        {copy.sections.map(([title, body]) => <section key={title} className="border-t py-6">
          <h2 className="text-xl font-semibold">{title}</h2><p className="mt-3 leading-relaxed text-muted-foreground">{body}</p>
        </section>)}
        <section className="border-t py-6"><h2 className="text-xl font-semibold">{copy.contact}</h2>
          <p className="mt-3">{operator || copy.pending}</p>
          <p className="mt-2">{validEmail ? <a className="underline" href={`mailto:${encodeURIComponent(email)}`}>{email}</a> : copy.pending}</p>
        </section>
      </div>
    </main>
  );
}
