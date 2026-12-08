"""Canonical 10-Step / 6-Part / 19-Chapter Online Business Launch Blueprint.

Synthesizes and modernizes all 19 chapters across Parts I-VI of
"Starting an Online Business For Dummies" (4th Ed.) into Changepreneurship's
deterministic, evidence-backed sequential launch workflow:

  Part I   (Ch. 1-4)  : Strategies, 10-Step Sequence, Archetypes, Web Hosting & Digital Levers
  Part II  (Ch. 5-8)  : Information Architecture, 20-Second Clarity UX, Security & Pre-Launch QA
  Part III (Ch. 9-10) : Multi-Channel Storefronts & Marketplace / Auction Systems
  Part IV  (Ch. 11-15): Shopping UX, SaaS/ASP SLAs, Payments/Fraud, Service, SEO & Global Trade
  Part V   (Ch. 16-17): Trademarks, Copyright, Zoning, Entity Choice & Audit-Proof Accounting
  Part VI  (Ch. 18-19): Ten Must-Have Site Features & Ten Online Monetization Archetypes

All playbooks are distilled into original, vendor-neutral modern patterns without
copying copyrighted prose verbatim.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Set, Tuple


ONLINE_BLUEPRINT_SOURCE: Dict[str, str] = {
    "id": "online_business_blueprint_19ch",
    "title": "Online Business Launch Blueprint (19 Chapters, Modernized)",
    "scope": (
        "Complete 6-part, 19-chapter (408 pp.) encyclopedia + 10-step sequential launch blueprint (81 gates, "
        "12 archetypes, 28 decision matrices, 4 field-level accounting schemas, and 14 online guardrails): "
        "3Cs/4Cs niche validation, 41-unit Pro/POD economics, 6-entity legal matrix, $150k copyright/DMCA rules, "
        "4-layer theft/16-min patching/SaaS SLAs, 14-TLD & 9-step media pipeline, CNP/AVS/authorized capture, "
        "5-min/day delegation & VIP codes, SEO/content hubs, <=30 KB newsletters, and cross-border Incoterms/escrow."
    ),
}


SITE_GOAL_MODELS: Tuple[Dict[str, Any], ...] = (
    {
        "id": "sales",
        "title_nl": "Directe Verkoop & E-commerce / Sponsors",
        "title_en": "Direct Sales, E-Commerce & Sponsorships",
        "purpose_nl": "Direct producten, diensten of abonnementen verkopen én eventueel advertentieruimte/sponsors monetiseren.",
        "purpose_en": "Sell products, digital downloads, or subscriptions directly and/or monetize traffic via paying advertisers.",
        "primary_metric_en": "Checkout conversion, repeat purchases & ad/sponsor yield",
        "primary_metric_nl": "Checkout-conversie, herhaalaankopen & sponsoromzet",
    },
    {
        "id": "marketing",
        "title_nl": "Autoriteit, Portfolio & Leadgeneratie",
        "title_en": "Credibility, Portfolio & Lead Generation",
        "purpose_nl": "Vertrouwen opbouwen, referenties tonen en gekwalificeerde advies- of offerteaanvragen binnenhalen.",
        "purpose_en": "Establish credibility, showcase client proof, and capture qualified consultations or RFPs.",
        "primary_metric_en": "Qualified inquiry conversion rate",
        "primary_metric_nl": "Conversie naar gekwalificeerde aanvragen",
    },
    {
        "id": "personal",
        "title_nl": "Persoonlijk Merk & Freelance Hub",
        "title_en": "Personal Brand & Freelance Hub",
        "purpose_nl": "Eén heldere expertpagina voor opdrachten, sprekersvragen en directe 1-op-1 klantrelaties.",
        "purpose_en": "Focused one-hub expertise presence driving freelance retainers, speaking, and direct clients.",
        "primary_metric_en": "Booked client engagements & hourly realization",
        "primary_metric_nl": "Geboekte opdrachten & uurtarief-realisatie",
    },
    {
        "id": "hobby_community",
        "title_nl": "Niche Community & Content Monetisatie",
        "title_en": "Niche Community & Content Hub",
        "purpose_nl": "Eerst een loyale nichegroep en gratis kennisbank opbouwen, daarna monetiseren via sponsors, affiliate of lidmaatschap.",
        "purpose_en": "Build loyal niche readership and discussion first, then monetize via memberships, sponsors, or products.",
        "primary_metric_en": "Active returning subscribers & community engagement",
        "primary_metric_nl": "Terugkerende abonnees & community-betrokkenheid",
    },
)


ONLINE_BUSINESS_ARCHETYPES: Tuple[Dict[str, Any], ...] = (
    {
        "id": "consumer_products",
        "title_nl": "Consumentenproducten & Niche Retail (Own Site + Storefront)",
        "title_en": "Consumer Products & Niche Retail",
        "summary_nl": "Kwalitatieve, handgemaakte, gepersonaliseerde of lokaal schaarse producten via eigen shop + marktplaatsen.",
        "summary_en": "High-quality, customized, or locally scarce goods sold via your own store plus curated marketplaces.",
        "chapters": [1, 2, 4, 8, 9],
        "monetization_examples": ["Direct DTC catalog", "Print-on-demand (zero inventory)", "Subscription replenishment"],
    },
    {
        "id": "professional_services",
        "title_nl": "Professionele Dienstverlening & Advies",
        "title_en": "Professional Services & Consulting",
        "summary_nl": "Consultancy, coaching, financieel/juridisch of B2B-vakmanschap ondersteund door heldere case studies en intake.",
        "summary_en": "Advisory, legal/health/technical consulting, and B2B services backed by credentials and structured intake.",
        "chapters": [2, 6, 13, 19],
        "monetization_examples": ["Discovery calls -> Retainers", "Productized audit packages", "Reverse-auction freelance bids"],
    },
    {
        "id": "expertise_information_hub",
        "title_nl": "Kennisbank, Gidsen & Expertisemonetisatie",
        "title_en": "Curated Expertise & Information Storehouses",
        "summary_nl": "Diepgaande referentiegidsen, betaalde adviezen, nieuwsbrieven en partner-links rond één specialistisch thema.",
        "summary_en": "Definitive niche reference hubs, paid guides, sponsor newsletters, and vetted affiliate directories.",
        "chapters": [2, 4, 15, 19],
        "monetization_examples": ["Paid digital playbooks", "Newsletter sponsorships", "Targeted affiliate recommendations"],
    },
    {
        "id": "digital_tools_saas",
        "title_nl": "Digitale Tools, Software & SaaS",
        "title_en": "Digital Tools, Apps & SaaS",
        "summary_nl": "Schaalbare software, templates, micro-utilities of SaaS-abonnementen met freemium try-before-you-buy.",
        "summary_en": "Scalable web apps, SaaS workflows, templates, and software sold via free trials or recurring plans.",
        "chapters": [2, 4, 11, 12],
        "monetization_examples": ["Freemium -> Pro tier", "Usage/seat SaaS", "Bundled micro-licenses (>card fee floor)"],
    },
    {
        "id": "creative_media_publishing",
        "title_nl": "Creatieve Media, Blogging & Uitgeverij",
        "title_en": "Creative Media, Blogging & Publishing",
        "summary_nl": "Niche-editorial, podcasts, kunst, muziek of boeken die lezerspubliek omzetten in merch, patronaat en licenties.",
        "summary_en": "Consistent niche publishing, audio/visual media, or creative work monetized via patronage, licensing, and merch.",
        "chapters": [2, 4, 15, 19],
        "monetization_examples": ["Reader patronage / memberships", "Syndication & sponsorships", "Signed merch & books"],
    },
    {
        "id": "marketplace_auction_reseller",
        "title_nl": "Marktplaats- & Veilinggedreven Verkoop",
        "title_en": "Marketplace, Auction & Evergreen Catalog Seller",
        "summary_nl": "Direct meeliften op bestaand kopersverkeer (bijv. Amazon/eBay/Bol) met vaste winkelvoorraad en >=98% feedback.",
        "summary_en": "Leverage established marketplace buyer intent with fixed-price storefronts, keyword titles, and >=98% seller ratings.",
        "chapters": [9, 10, 12],
        "monetization_examples": ["Hybrid auction + Buy-It-Now", "Evergreen 30-90d Store listings", "Cross-linked proprietary domain"],
    },
    {
        "id": "community_ugc_platform",
        "title_nl": "Community- & Gebruikersgedreven Platform (UGC)",
        "title_en": "Community & User-Contributed Platform",
        "summary_nl": "Hoge-vertrouwensnetwerk gedreven door vriendschap, heldere moderatie, anti-spamdiscipline en nichebelang.",
        "summary_en": "High-trust peer network powered by user contributions, zero bloat, strict anti-spam moderation, and shared utility.",
        "chapters": [4, 6, 13, 19],
        "monetization_examples": ["Verified listings / job boards", "Paid member tiers", "Trusted vendor sponsorships"],
    },
    {
        "id": "clicks_and_bricks_expansion",
        "title_nl": "Clicks & Bricks: Bestaande Zaak Online Uitbreiden (4-Delige Lokale MVP)",
        "title_en": "Clicks & Bricks (Offline Business Expanding Online)",
        "summary_nl": "Fysieke winkel, praktijk of kantoor koppelen aan web-only coupons, tarieventabel, openingstijden, routekaart + parkeerinfo, reviews en catalogus.",
        "summary_en": "Bridge physical footfall and online reach via fee charts, hours, map + parking instructions, references, receipts with URLs, and e-commerce.",
        "chapters": [4, 13, 19],
        "monetization_examples": ["4-element local MVP (fees/hours/parking/reviews)", "Web-exclusive vouchers", "Click & collect"],
    },
    {
        "id": "creator_tip_jar_patronage",
        "title_nl": "Vrijwillige Lezerssteun, Tip Jar & Paid Q&A",
        "title_en": "Creator Tip Jar, Patronage & Paid Q&A Advice",
        "summary_nl": "Start met $0-setup donatie-/tipknop of betaalde expert-antwoorden onder hoogwaardige gratis gidsen, scripts en tutorials.",
        "summary_en": "Add $0-setup reader tip jars or paid specialized troubleshooting/Q&A alongside rich free tutorials and technical archives.",
        "chapters": [9, 19],
        "monetization_examples": ["Voluntary Tip Jar / Patronage button", "Paid technical Q&A slots", "Tutorial archives with reader tips"],
    },
    {
        "id": "viral_media_productization",
        "title_nl": "Virale Inspiratie & Content -> Productlijn (Boek, Merch, Spreken)",
        "title_en": "Viral Content -> Productized Media Brand",
        "summary_nl": "Oprechte emotionele of inspirerende webcontent die organisch piekt en snel doorvertaald wordt naar boeken, lezingen en merch.",
        "summary_en": "Heartfelt digital stories or presentations sparking organic viral traffic, rapidly productized into books, speaking, and merchandise.",
        "chapters": [4, 15, 19],
        "monetization_examples": ["Print/digital books", "Keynote speaking bookings", "Curated gift merchandise"],
    },
    {
        "id": "transparent_reader_crowdfunding",
        "title_nl": "Transparante Directe Lezersfinanciering ('Just Ask')",
        "title_en": "Transparent Reader Crowdfunding ('Just Ask')",
        "summary_nl": "Directe financiële steun vragen vanuit aantoonbare authenticiteit of eerder opgebouwd lezersvertrouwen (geen kale bedelsite).",
        "summary_en": "Candid audience-funded support anchored by genuine storytelling or pre-earned readership trust (avoiding generic 'panhandling').",
        "chapters": [19],
        "monetization_examples": ["Earned-trust subscriber support", "Candid journey-backed funding -> book/media deals"],
    },
    {
        "id": "pet_passion_vertical_services",
        "title_nl": "Passie-Verticaal: Huisdier-Economie (4 Submodellen)",
        "title_en": "Passion Vertical: Pet Economy (4 Sub-Models)",
        "summary_nl": "Vier bewezen routes rond hoge emotionele betalingsbereidheid: directe fokker/aanbieder, handgemaakte spullen, fotografie of niche-webdesign.",
        "summary_en": "Four replicable models tapping universal pet passion: direct seller/breeder, handmade gear/toys, specialized photography, and niche web services.",
        "chapters": [2, 19],
        "monetization_examples": ["Handmade pet gear/toys", "Pet portrait/action photography", "Dedicated web design/care hubs"],
    },
)
ONLINE_ARCHETYPE_IDS: Set[str] = {item["id"] for item in ONLINE_BUSINESS_ARCHETYPES}


TEN_MUST_HAVE_SITE_FEATURES: Tuple[Dict[str, Any], ...] = (
    {
        "number": 1,
        "id": "mhf_01_short_url",
        "title_nl": "Korte, onthoudbare URL (4-10 tekens) zonder koppeltekens",
        "title_en": "Short, Memorable Hyphen-Free Domain (4-10 Chars + Typo Variants)",
        "detail_nl": "Bedenk 5-6 namen van 4-10 tekens zonder streepjes, leg .com meerjarig vast en registreer .net/.org + spelfouten als doorverwijzing.",
        "detail_en": "Shortlist 5-6 names at 4-10 characters without hyphens, lock .com multi-year, and redirect .net/.org and common typos.",
    },
    {
        "number": 2,
        "id": "mhf_02_payment_options",
        "title_nl": "Frictieloze betaalmethoden (<1 min express checkout)",
        "title_en": "Convenient Multi-Option Payments (<1-Minute Express Checkout)",
        "detail_nl": "Combineer opgeslagen express wallets (<1 min afrekenen) met directe kaartinvoer, bank/iDEAL of factuur zodat niemand afhaakt.",
        "detail_en": "Pair sub-minute stored express wallets with standard card entry and backup rails so ready buyers never abandon.",
    },
    {
        "number": 3,
        "id": "mhf_03_trust_security",
        "title_nl": "Zichtbare beveiliging, gehandhaafde privacy & dieper-dan-print info",
        "title_en": "Visible Security, Honored Privacy & Deeper-Than-Print Trust",
        "detail_nl": "Site-breed TLS/HTTPS, een keihard nageleefde privacy-/retourbelofte, keurmerken en diepere productuitleg dan enige papieren gids.",
        "detail_en": "Site-wide TLS/HTTPS, a strictly honored privacy & 30-day return policy, trust seals, and product copy deeper than print catalogs.",
    },
    {
        "number": 4,
        "id": "mhf_04_wanted_goods",
        "title_nl": "Bewezen kopersvraag (4 tactieken + zat/zon marktplaatsaudit)",
        "title_en": "Demand-Validated Goods (Post-Purchase Surveys & Weekend Comps)",
        "detail_nl": "Vraag kopers direct na checkout wat ze nog missen, mine fora, plaats een verzoekknop en check elk weekend afgelopen verkopen.",
        "detail_en": "Poll buyers right after checkout, place an item-request box, mine forums, and audit completed Sat/Sun sales weekly.",
    },
    {
        "number": 5,
        "id": "mhf_05_fresh_influx",
        "title_nl": "Constante aanwas van nieuw aanbod (6-stappen merchandising-loop)",
        "title_en": "Regular Influx of Fresh Offers (Minutes-to-Update Edge)",
        "detail_nl": "Gebruik je digitale wendbaarheid om voorraad in minuten te verversen op live data en kondig nieuwe items via opt-in mail aan.",
        "detail_en": "Leverage near-zero digital update cost to add fresh SKUs steadily and announce drops via an opt-in newsletter.",
    },
    {
        "number": 6,
        "id": "mhf_06_upkeep",
        "title_nl": "Doorlopend onderhoud (5-min/dag delegatie-protocol)",
        "title_en": "Consistent Site Upkeep (5-Minute/Day Delegation System)",
        "detail_nl": "Werk prijzen, voorraad en datums wekelijks bij; huur bij drukte een assistent/student voor 5 min dagelijkse briefing.",
        "detail_en": "Keep prices, inventory, and dates fresh continuously; delegate daily publishing to an assistant via 5-minute briefings.",
    },
    {
        "number": 7,
        "id": "mhf_07_personal_service",
        "title_nl": "Hoffelijk 3-delig antwoord (<24u SLA · $1-$2 heuristiek)",
        "title_en": "Prompt 3-Part Courtesy Script (<24h SLA · $1-$2 Value Rule)",
        "detail_nl": "Open met dank voor interesse -> geef volledig eerlijk antwoord -> nodig uit tot vervolgvraag (<24u); elk antwoord is $1-$2 waard.",
        "detail_en": "Thank inquiry -> give thorough tailored answer -> invite follow-up questions within 24h (treat each courteous reply as $1-$2+ EV).",
    },
    {
        "number": 8,
        "id": "mhf_08_multi_channel_promo",
        "title_nl": "Gerichte promotie & authentieke multi-site kruislinks",
        "title_en": "Targeted Multi-Channel Promo (No Blind Banners)",
        "detail_nl": "Prioriteer SEO in zichtbare koppen, blog/creator word-of-mouth en partnerlinkruil over effectarme standaard banners.",
        "detail_en": "Prioritize visible keyword SEO, creator word-of-mouth, and complementary multi-site partner links over blind display banners.",
    },
    {
        "number": 9,
        "id": "mhf_09_founder_story",
        "title_nl": "Authentiek oprichtersverhaal (Wal-Mart 99% contrast)",
        "title_en": "Authentic Founder Story (Overcoming the New-Site Trust Gap)",
        "detail_nl": "Beantwoord op 'Over Ons' bewust 'Wie zijn deze mensen?' en onbewust 'Waarom zou ik ze vertrouwen?' — geen anonyme façade.",
        "detail_en": "Answer 'Who are these people?' and 'Why trust them?' transparently with credentials and real identity (unlike giant retailers).",
    },
    {
        "number": 10,
        "id": "mhf_10_clean_navigation",
        "title_nl": "Strakke structuur, broodkruimels & 0-bounce cross-browser QA",
        "title_en": "Clean 2-3 Tier Nav, Breadcrumbs & Zero-Bounce Browser QA",
        "detail_nl": "Voeg HTML-sitemap en broodkruimels (Cat > Sub > Item) toe bij grotere sites, voorkom 404's en test zelf alle mails op 0 bounces.",
        "detail_en": "Add HTML sitemap and Category > Sub > Item breadcrumbs at scale, eliminate 404s, and test forms/email across 2-3+ browsers.",
    },
)


def _chk(check_id: str, title_nl: str, title_en: str, guidance_nl: str, guidance_en: str) -> Dict[str, str]:
    return {
        "id": check_id,
        "title_nl": title_nl,
        "title_en": title_en,
        "guidance_nl": guidance_nl,
        "guidance_en": guidance_en,
    }


def _step(
    *,
    step_id: str,
    step_number: int,
    part_ref: str,
    book_chapters: Tuple[int, ...],
    title_nl: str,
    title_en: str,
    goal_nl: str,
    goal_en: str,
    inputs_from_steps: Tuple[str, ...],
    outputs_to_steps: Tuple[str, ...],
    linked_tree_nodes: Tuple[str, ...],
    linked_phases: Tuple[str, ...],
    linked_components: Tuple[str, ...],
    primary_route: str,
    frameworks_nl: Tuple[str, ...],
    frameworks_en: Tuple[str, ...],
    pitfalls_nl: Tuple[str, ...],
    pitfalls_en: Tuple[str, ...],
    checklist: Tuple[Dict[str, str], ...],
) -> Dict[str, Any]:
    return {
        "id": step_id,
        "step_number": step_number,
        "part_ref": part_ref,
        "book_chapters": list(book_chapters),
        "title_nl": title_nl,
        "title_en": title_en,
        "goal_nl": goal_nl,
        "goal_en": goal_en,
        "inputs_from_steps": list(inputs_from_steps),
        "outputs_to_steps": list(outputs_to_steps),
        "linked_tree_nodes": list(linked_tree_nodes),
        "linked_phases": list(linked_phases),
        "linked_components": list(linked_components),
        "primary_route": primary_route,
        "frameworks_nl": list(frameworks_nl),
        "frameworks_en": list(frameworks_en),
        "pitfalls_nl": list(pitfalls_nl),
        "pitfalls_en": list(pitfalls_en),
        "checklist": list(checklist),
    }


ONLINE_LAUNCH_STEPS: Tuple[Dict[str, Any], ...] = (
    _step(
        step_id="OB-01",
        step_number=1,
        part_ref="Part I",
        book_chapters=(1, 2, 4, 19),
        title_nl="Stap 1 — Behoefte & Niche Valideren (De 3 C's + 4 C's)",
        title_en="Step 1 — Identify a Need & Niche (3 Cs + 4 Cs)",
        goal_nl=(
            "Vind een smal, bereikbaar marktsegment waar grote spelers tekortschieten en toets of "
            "jouw aanbod scoort op de 4 online koopprikkels (Goedkoper/Waarde, Maatwerk/Schaars, Gemak, Kennisrijk)."
        ),
        goal_en=(
            "Uncover a narrow niche underserved by giants and verify how your offer wins on the Four Cs "
            "(Cheap/Value, Customized/Hard-to-Find, Convenient, Content-Rich) after researching Competitors, Customers & Culture."
        ),
        inputs_from_steps=(),
        outputs_to_steps=("OB-02", "OB-03"),
        linked_tree_nodes=("B1.1", "B1.4", "B2.1", "B2.2"),
        linked_phases=("idea_discovery", "market_research"),
        linked_components=("problem_opportunity", "customer_system", "market_demand", "competition_ecosystem"),
        primary_route="/assessment?phase=2",
        frameworks_nl=(
            "De 3 C's van marktverkenning: Competitors (concurrenten), Customers (klanten), Culture (doelgroepcultuur & jargon).",
            "De 4 C's die online best verkopen: Cheap (scherpe waarde), Customized/Hard-to-find (uniek/lokaal schaars), Convenient (24/7 gemak), Content-rich (diepe productinfo).",
            "Niche-regel: kleine, licht verzendbare of wereldwijd bruikbare specialiteiten met hoge passie winnen online van brede warenhuizen.",
        ),
        frameworks_en=(
            "Research the 3 Cs first: Competitors, Customers, and Culture (learn community rules and buyer vocabulary before pitching).",
            "Anchor value on the 4 Cs that sell best online: Cheap/Value, Customized/Hard-to-find, Convenient, Content-rich.",
            "Global niche filter: favor lightweight/shippable or digitally delivered specialties where depth beats big-box breadth.",
        ),
        pitfalls_nl=(
            "Direct promoten in forums of communities zonder eerst de FAQ te lezen en mee te luisteren ('lurken') leidt tot directe afwijzing.",
            "Alles aan iedereen willen verkopen in plaats van één scherp probleem voor één specifieke groep oplossen.",
        ),
        pitfalls_en=(
            "Spamming niche communities before lurking or learning unspoken rules destroys trust on Day 1.",
            "Trying to sell everything to everyone instead of dominating one underserved niche.",
        ),
        checklist=(
            _chk(
                "ob01_three_cs_research",
                "Onderzoek de 3 C's: Concurrenten, Klanten & Community-cultuur",
                "Complete 3 Cs audit: Competitors, Customers & Culture",
                "Breng top-5 concurrenten in kaart en noteer echte klachten en taalgebruik van doelgroepklanten.",
                "Document top 5 direct/indirect competitors, unmet buyer complaints, and exact community vocabulary.",
            ),
            _chk(
                "ob01_four_cs_offer_fit",
                "Score jouw niche op de 4 online koop-C's",
                "Verify fit against the 4 Cs that sell best online",
                "Bepaal op welke 2+ van de 4 C's (Waarde, Uniek/Maatwerk, Gemak, Content-rijk) jij aantoonbaar beter scoort.",
                "Confirm at least two clear advantages across Cost/Value, Custom/Scarce, Convenience, or Content depth.",
            ),
            _chk(
                "ob01_community_lurk_vocab",
                "Lees mee in niche-communities zonder te spammen ('Lurk First')",
                "Lurk in target forums/groups and capture buying signals",
                "Observeer 10+ echte klantvragen en herhaalde pijnpunten voordat je één aanbod formuleert.",
                "Study 10+ real community threads, FAQs, and objections before pitching anything.",
            ),
            _chk(
                "ob01_competitor_teardown",
                "Voer 3-punts concurrentie-teardown uit (Verkoop, Structuur, Diepgang)",
                "Run 3-pillar competitor teardown (Selling, Nav, Depth)",
                "Analyseer per concurrent hun upsells, navigatiesnelheid/klikdiepte en informatiekwaliteit.",
                "Evaluate rival sites on Conversion/Upsells, Navigation Organization, and Educational Stickiness.",
            ),
            _chk(
                "ob01_direct_buyer_validation",
                "Log direct klantbewijs voor het kernprobleem",
                "Log direct customer proof confirming problem urgency",
                "Toets met echte kopers (interviews of vooraf uitgevoerde aankopen) dat men hier nu al geld of tijd aan besteedt.",
                "Verify buyers already spend time or money solving this pain via direct interviews or completed market comps.",
            ),
            _chk(
                "ob01_emulate_vs_improve_table",
                "Maak 2-koloms concurrentie-overzicht (Overnemen vs. Verbeteren) + 30-min swipe file",
                "Build 2-column Rival Matrix (Emulate vs Improve) via 30-min swipe files",
                "Bestudeer peer-sites 30 min per blok en noteer exact welke winnende UX-elementen en welke klanthiaten jij oplost.",
                "Spend 30-min research sprints logging peer logos, layouts & copy into Features to Emulate vs. Gaps to Beat.",
            ),
            _chk(
                "ob01_q4_seasonality_and_whitespace",
                "Toets Q4-seizoenspiek (~33% jaaromzet) & white-space / first-mover kans",
                "Map Q4 seasonal demand (~33% annual surge) & white-space positioning",
                "Check of zoekopdrachten zonder directe rivaal wijzen op een echte first-mover voorsprong en plan cadeaus/Q4 ruim vooraf.",
                "Plan stock/promos around Q4 (~1/3 annual spend) and recognize zero direct rivals as potential white-space upside.",
            ),
            _chk(
                "ob01_cold_start_endorsements",
                "Regel 1-2 proefreviews/quotes vóór lancering & maak kennis-transparant",
                "Secure 1-2 honest early peer/trial quotes & expose technical craft",
                "Geef 1-2 geschikte proefpersonen gratis toegang in ruil voor eerlijke kritiek plus publiceerbaar citaat van 1-2 zinnen.",
                "Offer 1-2 qualified testers free trials/samples in exchange for honest critique plus a quotable 1-2 sentence testimonial.",
            ),
        ),
    ),
    _step(
        step_id="OB-02",
        step_number=2,
        part_ref="Part I & III",
        book_chapters=(1, 2, 4, 8, 9, 10, 19),
        title_nl="Stap 2 — Aanbod, Model & Sourcing Vastleggen",
        title_en="Step 2 — Define Your Offer, Archetype & Sourcing",
        goal_nl=(
            "Kies één glashelder kernaanbod ('do one thing well'), jouw primaire sitedoel en "
            "online business-archetype, en beslis maken vs. inkopen op basis van geteste samples en kanaalkosten."
        ),
        goal_en=(
            "Commit to one sharp flagship offer ('do one thing well'), select your site goal and online archetype, "
            "and finalize make vs. source/POD economics using tested samples and channel break-even math."
        ),
        inputs_from_steps=("OB-01",),
        outputs_to_steps=("OB-03", "OB-04", "OB-06"),
        linked_tree_nodes=("B3.1", "B4.1", "B5.1", "B9.3"),
        linked_phases=("business_pillars", "product_concept_testing"),
        linked_components=("value_proposition", "offering_portfolio", "business_model", "supply_chain"),
        primary_route="/venture-builder",
        frameworks_nl=(
            "4 Sitedoel-modellen: Directe Verkoop, Marketing/Geloofwaardigheid, Persoonlijke Freelance Hub, Hobby/Community.",
            "Kanaalkosten break-even: vergelijk vast maandabonnement (bijv. $39,99/mnd) vs. per-item fee ($0,99/sale) of Print-on-Demand zonder voorraadrisico.",
            "Waarde-haak: kleine gratis proef/tool, internet-exclusieve coupon of massa-maatwerk ('bouw-je-eigen') verhoogt conversie sterk.",
        ),
        frameworks_en=(
            "Choose explicit primary site goal: Direct Sales, Credibility Marketing, Personal Lead Hub, or Community-First.",
            "Marketplace fee break-even: compute monthly Pro plan vs. per-listing commissions or zero-inventory Print-on-Demand.",
            "Differentiation levers: free sample/tool hook, web-only coupons, or mass customization workflows.",
        ),
        pitfalls_nl=(
            "Blinde grote MOQ-orders ($1.000+ of 10.000 stuks) plaatsen zonder eerst fysieke samples en leveranciersreferenties te testen.",
            "Micro-producten onder €1-€2 los afrekenen terwijl kaarttransactiekosten (~2,9% + €0,30) de hele marge opeten.",
        ),
        pitfalls_en=(
            "Committing to steep minimum order quantities (MOQs) before inspecting physical samples and checking supplier references.",
            "Selling sub-$2 standalone items via cards without bundling, letting 2.9% + $0.30 payment floors wipe out profit.",
        ),
        checklist=(
            _chk(
                "ob02_single_focused_offer",
                "Scherp één hoofdproduct of -dienst aan ('Do One Thing Well')",
                "Narrow down to one unmistakable core offer ('Do One Thing Well')",
                "Beschrijf exact wat je wél en niet aanbiedt zodat eerste bezoekers direct snappen wat je verkoopt.",
                "Specify exact product/service scope and cut distractions so initial buyers grasp the core value fast.",
            ),
            _chk(
                "ob02_site_goal_archetype",
                "Kies jouw Online Business Archetype & primaire sitedoel",
                "Select Online Business Archetype & primary Site Goal model",
                "Leg vast of je primaire site draait op directe verkoop, lead-acquisitie, persoonlijk werk of community-opbouw.",
                "Match your venture to one of the 8 archetypes and 4 site goal models with matching revenue streams.",
            ),
            _chk(
                "ob02_make_vs_source_samples",
                "Toets maken vs. inkopen/POD & test zelf voorraadsamples",
                "Decide make vs. source/POD and inspect physical samples personally",
                "Vraag referenties en test kwaliteit + levertijd op kleine schaal voordat je voorraad of productie vastlegt.",
                "Vet wholesale/POD partners, check references & price stability, and test samples hands-on before bulk MOQs.",
            ),
            _chk(
                "ob02_channel_fee_breakeven",
                "Bereken kanaalcommissies & microbetalingsdrempel",
                "Calculate marketplace fee breakeven & card-fee price floor",
                "Reken door hoeveel verkopen/mnd vaste store-abonnementen voordeliger maken dan losse commissies en bundel laaggeprijsde items.",
                "Compare flat monthly platform plans vs. per-item fees and ensure order size stays safely above fixed card fees.",
            ),
            _chk(
                "ob02_free_hook_or_customization",
                "Ontwerp een gratis waarde-haak, bundel of maatwerkoptie",
                "Design a try-before-you-buy sample, coupon, or customization hook",
                "Geef bezoekers iets kleins en waardevols (gids, rekentool, sample, keuzeoptie) om vertrouwen vooraf te bewijzen.",
                "Create a low-cost trial, sample, configurator, or web-only offer that lets skeptical visitors experience quality first.",
            ),
            _chk(
                "ob02_physical_filter_and_lightweight",
                "Toets 3 fysieke productfilters & kleine/lichte verzendsnelheid",
                "Verify 3 consumer-product filters & favor small lightweight SKUs",
                "Verkoop fysieke producten bij voorkeur bij superieure kwaliteit, handwerk of lokale schaarste — liefst compact/verbruiksgericht (zoals cartridges vs. printers).",
                "Ensure physical goods have superior quality, craft, or regional uniqueness, prioritizing compact/fast-shipped consumables.",
            ),
            _chk(
                "ob02_micropayment_and_41unit_math",
                "Reken exacte 41-stuks Pro-drempel ($39,99/$0,99) & microbetaling-aggregatie door",
                "Compute exact 41-unit Pro threshold & micropayment batching math",
                "Stap pas over op vaste store-abonnementen boven ~41 orders/mnd; bundel sub-$2 digitale items of gebruik wallet-batching tegen hoge kaartfees.",
                "Switch from per-item ($0.99) to fixed Pro plan ($39.99) above 41 sales/mo; batch sub-$2 digital items or avoid card-fee wipeouts.",
            ),
            _chk(
                "ob02_auction_vs_evergreen_formats",
                "Kies juiste verkoopformat (Standaard/Reserve/Dutch/BIN) + ken hybride verdwijnregel",
                "Select marketplace formats (Auction/BIN/Store) & account for BIN trigger",
                "Combineer vaste evergreen Store-listings (+25-60% omzethefboom) met veilingen en voorkom fouten bij de BIN-verdwijnregel na bod #1.",
                "Pair evergreen fixed-price Store inventory (+25-60% lift) with auctions and note BIN disappears upon bid #1 on standard listings.",
            ),
        ),
    ),
    _step(
        step_id="OB-03",
        step_number=3,
        part_ref="Part I & V",
        book_chapters=(1, 2, 3, 16),
        title_nl="Stap 3 — Cyberbusiness Plan, Bestemmingsplan, Merken & Rechtsvorm",
        title_en="Step 3 — Cyberbusiness Plan, Zoning, Trademarks & Entity",
        goal_nl=(
            "Beantwoord de 4 oprichtersvragen op papier, controleer merk- en domeinrechten vóór "
            "merkuitgaven, check thuiswerkvergunningen/bestemmingsplan en kies een juridisch houdbare entiteit."
        ),
        goal_en=(
            "Write a lean Cyberbusiness Plan anchored on 4 core questions, clear trademarks/domains BEFORE branding, "
            "verify home-office zoning & local licenses, and lock in written entity/partner/contractor agreements."
        ),
        inputs_from_steps=("OB-01", "OB-02"),
        outputs_to_steps=("OB-04", "OB-05", "OB-07"),
        linked_tree_nodes=("F1.1", "B0.1", "B0.2", "B6.1", "B6.4"),
        linked_phases=("self_discovery", "business_pillars"),
        linked_components=("venture_identity", "legal_compliance", "ip_innovation"),
        primary_route="/assessment?phase=4",
        frameworks_nl=(
            "4 Ankervragen: (1) Waarom starten? (2) Waarom online? (3) Wat koop jijzelf online? (4) Wat trekt jou als koper over de streep?",
            "4-Fasen Bouwcyclus: Idea Phase -> Decision Phase -> Assembly Phase -> Test-Drive Phase.",
            "Juridische basis: 'Get it in writing!' (getekende contracten, niet slechts losse e-mails) + wereldwijde merken-/domeintoets vóór lancering.",
        ),
        frameworks_en=(
            "Four Plan Anchors: Why start? Why online? What do YOU buy online? What makes you trust & buy it?",
            "Four-Stage Build Cycle: Idea Phase -> Decision Phase -> Assembly Phase -> Test-Drive Phase.",
            "Legal foundation: global trademark & WIPO/UDRP conflict screening BEFORE branding, plus 'Get it in writing!' for all deals.",
        ),
        pitfalls_nl=(
            "Duizenden euro's investeren in logo, voorraad en domein zonder merkonderzoek (risico op gedwongen naamswijziging / WIPO-claim).",
            "Samenwerken in een VOF/partnership zonder schriftelijk contract: zonder contract geldt automatisch 50/50 aansprakelijkheid en verdeling.",
        ),
        pitfalls_en=(
            "Spending on branding, domains, or inventory before checking global trademark conflicts (costly forced rebrands / UDRP disputes).",
            "Operating a partnership without a written Partnership Agreement (default law splits liabilities/assets 50/50 regardless of effort).",
        ),
        checklist=(
            _chk(
                "ob03_four_anchor_questions",
                "Werk de 4 Cyberbusiness-vragen & 4-fasen bouwplan uit",
                "Answer the 4 Cyberbusiness anchors & document 4-stage plan",
                "Leg missie, doelgroepsegment, marketingroute, opstartbudget en je eigen online koopmotieven schriftelijk vast.",
                "Document mission, target segment, marketing plan, startup budget, and personal answers to all 4 anchor questions.",
            ),
            _chk(
                "ob03_home_zoning_dba_check",
                "Check thuiswerk-bestemmingsplan, handelsnaam (KvK/DBA) & vergunningen",
                "Verify residential zoning, DBA/trade registration & local licenses",
                "Controleer of voorraadopslag, afhaalverkeer, gevelreclame of sectorvergunningen op jouw adres zijn toegestaan.",
                "Confirm municipal home-office zoning (client visits/storage/signage), trade name registration, and equipment tax rules.",
            ),
            _chk(
                "ob03_trademark_domain_clearance",
                "Check internationale merkenregisters & domeinconflicten vooraf",
                "Run trademark, brand & UDRP domain clearance before buying",
                "Doorzoek merkdatabases (BOIP/EUIPO/USPTO) en zoekmachines — ook internationaal, want internet kent geen grenzen.",
                "Search national/EU/USPTO trademark registries and web collisions before finalizing brand names or purchasing domains.",
            ),
            _chk(
                "ob03_entity_and_written_agreements",
                "Kies rechtsvorm & leg partner-/leveranciersafspraken schriftelijk vast",
                "Select legal entity & sign written partner/supplier agreements",
                "Weeg eenmanszaak vs. VOF (verplicht contract) vs. BV/LLC en teken alle voorwaarden expliciet op papier.",
                "Compare Sole Prop, written Partnership Agreement, or LLC/Corp and formalize key partner/vendor terms in signed writing.",
            ),
            _chk(
                "ob03_scope_and_budget_plan",
                "Stel scope-grens & niet-overschrijdbaar startbudget vast",
                "Set hard scope boundaries & bounded startup budget cap",
                "Voorkom eindeloos uitdijen door exact te markeren wat in versie 1.0 wél en bewust NIET zit.",
                "Lock V1 feature/SKU boundaries and an explicit capital ceiling before committing to tools or inventory.",
            ),
            _chk(
                "ob03_three_tier_trademark_6entity_audit",
                "Doorloop 3-laags merkenonderzoek (™ vs ® / Intent-to-Use) & 6-entiteiten toets",
                "Complete 3-tier trademark clearance (™ vs ®) & 6-entity liability audit",
                "Toets registers + bureau (common-law) vóór merkuitgaven, check Intent-to-Use/B&W specimen, en kies bewust uit Sole Prop/VOF/S-Corp/C-Corp/LLC/LLP.",
                "Run registry/common-law trademark search before branding, understand ™ vs ® & Office Actions, and weigh all 6 entity types.",
            ),
            _chk(
                "ob03_mlm_profanity_dual_aup_check",
                "Borg bindende Privacy Policy, schrap aanstootfilters & toets Host + ISP AUP",
                "Honor binding Privacy/Terms policies, screen filters & check dual-layer AUP",
                "Weet dat geposte voorwaarden juridisch binden, vermijd MLM-loterijrisico en scheldwoorden die filters triggeren, en check zowel Host als ISP AUP.",
                "Obey every published policy strictly, verify dual Host + ISP/email AUP rules, avoid pyramid/lottery traps, and check filter-safe copy.",
            ),
        ),
    ),
    _step(
        step_id="OB-04",
        step_number=4,
        part_ref="Part I, II & IV",
        book_chapters=(1, 2, 3, 7, 11),
        title_nl="Stap 4 — Werkplek, Hosting, Cybersecurity & SaaS SLA-Controle",
        title_en="Step 4 — Workstation, Hosting, Security & SaaS SLA Setup",
        goal_nl=(
            "Richt een schaalbare, veilige infrastructuur in zonder onomkeerbare meerjarige hosting- "
            "of SaaS-lock-ins, mét geautomatiseerde off-site back-ups en gescheiden zakelijke omgeving."
        ),
        goal_en=(
            "Assemble lean digital infrastructure and isolated business equipment with automated off-site backups, "
            "verified hosting/SaaS SLAs (no multi-year lock-in), and baseline cybersecurity from Day 1."
        ),
        inputs_from_steps=("OB-02", "OB-03"),
        outputs_to_steps=("OB-06", "OB-07"),
        linked_tree_nodes=("F5.3", "F5.4", "B6.5", "B9.4"),
        linked_phases=("business_development",),
        linked_components=("technology_architecture", "security_privacy_resilience", "risk_control_audit"),
        primary_route="/venture-builder",
        frameworks_nl=(
            "Build vs. Hosted Storefront vs. Marketplace: kies op snelheid-tot-markt vs. volledige domein-/data-eigendom.",
            "Webhost-check: voorkom 2-3 jaar vooruitbetalen; eis schriftelijke uptime/SLA, SSL/TLS, bandbreedte-grenzen en dagelijkse off-site backups.",
            "SaaS / ASP Contractcheck ('Stop, Look, Adjust'): controleer per-seat vs. per-usage kosten, setup- en verborgen maatwerkkosten en aanbiederssolvabiliteit.",
        ),
        frameworks_en=(
            "Compare Build/CMS vs. Hosted SaaS Store vs. Marketplace against speed-to-market, domain control, and migration ease.",
            "Hosting & SaaS 'Stop, Look, Adjust' rule: avoid multi-year lock-ins early; verify uptime SLAs, backup fees, and vendor stability in writing.",
            "Disaster & Security baseline: 2 in 5 businesses suffering severe data/disaster loss without recovery plans fail within 5 years.",
        ),
        pitfalls_nl=(
            "2-3 jaar hosting vooruitbetalen nog voordat een eerste betalende klant bestaat.",
            "Zakelijke data en klantgegevens mengen met gezinscomputers of zonder off-site back-ups, UPS of zakelijke inventarisverzekering werken.",
        ),
        pitfalls_en=(
            "Locking into 2-3 year hosting or 12-50 month SaaS contracts before proving traffic and revenue.",
            "Mixing family devices/accounts with business data, lacking automated off-site backups, or relying on excluded homeowner insurance.",
        ),
        checklist=(
            _chk(
                "ob04_host_no_multiyear_lockin",
                "Kies host/platform op maand- of max 1-jaarcontract (geen 2-3j lock-in)",
                "Select host/store platform on flexible <=1yr terms with written SLA",
                "Toets schijfruimte, database-ondersteuning, datalimieten, snelheid, zakelijke e-mailadressen en 24/7 support.",
                "Verify bandwidth/DB headroom, TLS, branded email, analytics, and human support without multi-year prepayment traps.",
            ),
            _chk(
                "ob04_automated_offsite_backups",
                "Stel automatische off-site back-ups & hersteltest in",
                "Configure automated off-site backups & recovery verification",
                "Zorg dat website, klantlijst, e-mailabonnees en boekhouding automatisch buiten kantoor/thuis worden veiliggesteld.",
                "Automate off-site backups for site files, subscriber lists, and financial records, plus test a restore.",
            ),
            _chk(
                "ob04_workstation_separation_ups",
                "Scheid zakelijke hardware/profielen, voeg UPS & inventarisfoto's toe",
                "Isolate business hardware/profiles, add UPS & off-site asset log",
                "Gebruik apart zakelijk OS-profiel/telefoonnummer, overspanningsbeveiliging/UPS en bewaar apparatuurfoto's met aankoopbonnen off-site.",
                "Separate business vs. family access, use surge/UPS battery backup, and store asset inventory photos off-site.",
            ),
            _chk(
                "ob04_cybersecurity_privacy_baseline",
                "Activeer TLS/HTTPS, updates, MFA/unieke wachtwoorden & privacybeleid",
                "Enforce TLS, auto-patching, unique passwords/MFA & privacy policy",
                "Dicht bekende kwetsbaarheden snel, gebruik wachtwoordkluis zonder hergebruik en leef je eigen privacyverklaring strikt na.",
                "Enable firewall/malware defense, timely OS patches, unique strong passwords with MFA, and publish a policy you strictly obey.",
            ),
            _chk(
                "ob04_saas_sla_and_insurance_audit",
                "Toets SaaS-contracten op verborgen kosten & check zakelijke verzekering",
                "Audit SaaS/ASP 'gotcha' fees & verify commercial insurance coverage",
                "Controleer dat woonhuisverzekering zakelijke apparatuur of klantenbezoek NIET uitsluit en onderhandel heldere SaaS-SLA's.",
                "Reject boilerplate SaaS contracts hiding backup/customization fees and confirm commercial GL/equipment/cyber coverage.",
            ),
            _chk(
                "ob04_stack_first_12pt_host_audit",
                "Leg 4-laags tech-stack eerst vast & voer 12-punts host- + bandbreedte-audit uit",
                "Lock 4-layer stack first & execute 12-pt host + bandwidth formula audit",
                "Check DB-opslagtoeslagen apart, bereken datalimiet (paginagrootte x bezoekers), test live referenties van de host en weiger self-hosting thuis.",
                "Lock runtime/DB/server/OS first, verify DB storage fees, compute monthly transfer cap, check host customer references, and skip DIY self-hosting.",
            ),
            _chk(
                "ob04_physical_locks_16min_patch_dmz",
                "Borg 4-laags diefstalbeveiliging, automatische patches (<16 min), anti-spyware & firewall/DMZ",
                "Enforce 4-layer theft locks, auto-patching (<16m window), anti-spyware & firewall/DMZ",
                "Plaats nachtslot/kabelslot/UV-merk/MDM-tracking, draai aparte anti-spyware scan, patch binnen minuten automatisch en bescherm met router-firewall.",
                "Deploy physical locks + UV/MDM tracking, enable immediate auto-patching against ~16-min probes, scan spyware separately, and use perimeter firewall.",
            ),
            _chk(
                "ob04_ram_sizing_8tool_suite_budget",
                "Dimensioneer werkstation-RAM op gelijktijdige apps & richt 8-tools suite in",
                "Size RAM for concurrent apps & provision complete 8-tool software suite",
                "Tel benodigd RAM van browser+editor+foto+boekhouding op, reserveer jaarlijks IT-onderhoud (~$1.150/jr richtlijn) en test 24/7 garantie vóór aankoop.",
                "Provision concurrent-app RAM headroom, budget annual IT refresh (~$800-$1k HW + ~$350 SW), and standardize the 8-tool business suite.",
            ),
        ),
    ),
    _step(
        step_id="OB-05",
        step_number=5,
        part_ref="Part I, II & V",
        book_chapters=(1, 5, 16, 17),
        title_nl="Stap 5 — Complementair Team & 3-Referentie Vetting",
        title_en="Step 5 — Complementary Help & 3-Reference Vetting",
        goal_nl=(
            "Vul je eigen blinde vlekken aan met complementaire partners of freelancers, screen "
            "externe specialisten op 3 referenties en testopdracht, en borg IP + zzp/werknemer-compliance."
        ),
        goal_en=(
            "Complement your skill gaps instead of cloning yourself, vet remote contractors via 3+ references and "
            "a responsiveness test, hire a designer smartly for the core template, and lock down IP & worker classification."
        ),
        inputs_from_steps=("OB-03",),
        outputs_to_steps=("OB-06", "OB-08"),
        linked_tree_nodes=("F6.2", "F6.4", "B6.2", "B10.2"),
        linked_phases=("business_development",),
        linked_components=("organisation_people", "governance_decisions", "external_relationships"),
        primary_route="/venture-builder",
        frameworks_nl=(
            "Complementariteitsregel: zoek partners/adviseurs die sterk zijn waar jij zwak bent (bijv. techniek vs. sales/financiën).",
            "5-Punts Remote Vetting: (1) CV, (2) 3+ echte referenties bellen, (3) live portfolio/werkmonsters, (4) reactiesnelheidstest, (5) strakke schriftelijke paginaspecificatie.",
            "Slim design-budget: laat een pro de merkidentiteit + basis-template bouwen zodat jij daarna goedkoop zelf dagelijkse content bijhoudt.",
        ),
        frameworks_en=(
            "Complementarity rule: partner with or hire people strong where you are blind (never clone your own skill set).",
            "5-Step Remote Vetting: résumé + 3+ verified references + live work samples + response-speed check + written page-by-page spec.",
            "High-leverage design spend: hire a pro for brand logo, palette & master template; update routine text/items yourself.",
        ),
        pitfalls_nl=(
            "Zonder duidelijke schriftelijke spec en IP-overdracht een webbouwer inhuren (resultaat: scope-creep en discussie wie broncode of domein bezit).",
            "Vaste medewerkers verhullen als freelancer/ZZP terwijl je wel werktijden en werkwijze stuurt (hoge naheffingsboetes).",
        ),
        pitfalls_en=(
            "Hiring freelancers verbally without a written spec or IP/domain ownership clause (causing lockouts and scope blowups).",
            "Misclassifying directed ongoing staff as independent contractors or failing to collect proper vendor invoices.",
        ),
        checklist=(
            _chk(
                "ob05_skill_gap_inventory",
                "Inventariseer eigen sterke punten vs. operationele blinde vlekken",
                "Map founder skill strengths vs. critical capability gaps",
                "Benoem concreet welke taken (design, dev, boekhouding, marketing, juridisch) je aanvult via netwerk of inhuur.",
                "Identify exactly which capabilities (design, engineering, bookkeeping, legal, copy) require complementary help.",
            ),
            _chk(
                "ob05_three_ref_contractor_vetting",
                "Screen freelancers met 3+ referenties, portfolio & reactietest",
                "Vet contractors with 3+ references, samples & response-time test",
                "Bel minimaal 3 eerdere opdrachtgevers en test communicatiesnelheid voordat je betaalt.",
                "Verify résumés, inspect live sites/work samples, call at least 3 past clients, and check communication responsiveness.",
            ),
            _chk(
                "ob05_written_scope_ip_contract",
                "Leg schriftelijke spec, deadlines, mijlpaalbetaling & IP-overdracht vast",
                "Sign written spec, milestones, payment triggers & IP ownership",
                "Zorg dat domein, broncode en designbestanden direct op jouw bedrijfsnaam geregistreerd worden.",
                "Ensure written scope specs, revision limits, domain/code custody in your name, and signed IP transfer.",
            ),
            _chk(
                "ob05_pro_template_self_maintain",
                "Kies herbruikbare merk-template voor goedkoop dagelijks eigen beheer",
                "Establish reusable master design template for self-service updates",
                "Voorkom dat je voor elke tekst- of prijsaanpassing afhankelijk bent van externe ontwikkelaars.",
                "Separate one-time professional brand/template creation from fast self-managed product/content publishing.",
            ),
            _chk(
                "ob05_worker_classification_invoices",
                "Toets zzp vs. loondienst & verzamel alle facturen van opdrachtnemers",
                "Verify contractor classification & collect all contractor invoices",
                "Houd feitelijke zelfstandigheid aan, verzamel BTW/KvK-facturen en raadpleeg accountant vóór eerste loonlijst.",
                "Maintain true contractor independence, collect compliant tax/vendor invoices, and consult an accountant before payroll.",
            ),
            _chk(
                "ob05_5min_daily_upkeep_delegation",
                "Bereid 5-min/dag delegatieprotocol & wegwerp-signup e-mailadres voor assistenten voor",
                "Set up 5-min/day upkeep delegation protocol & isolated tool accounts",
                "Plan hoe een parttime assistent via een korte dagelijkse briefing catalogus/updates bijhoudt zodra ordervolume piekt.",
                "Prepare a 5-min daily briefing SOP for a part-time assistant plus isolated tool-signup aliases so site upkeep never stalls.",
            ),
            _chk(
                "ob05_intranet_screenshare_ops",
                "Verlaag interne vragen & reistijd via gedeelde kalender/FAQ-portaal & screensharing",
                "Eliminate internal Q&A & demo travel via shared portal & live video/screenshare",
                "Bundel herhaalde handleidingen, declaraties en klantdemo's in een gedeeld zelfbedieningsportaal en browser-videogesprekken.",
                "Centralize repeatable SOPs/FAQs in a shared portal and run live screenshare demos instead of costly onsite travel.",
            ),
        ),
    ),
    _step(
        step_id="OB-06",
        step_number=6,
        part_ref="Part II, IV & VI",
        book_chapters=(1, 5, 6, 8, 11, 18),
        title_nl="Stap 6 — Website-Architectuur, 20-Seconden Test & Pre-Launch QA",
        title_en="Step 6 — Website Structure, 20-Second Clarity & Pre-Launch QA",
        goal_nl=(
            "Bouw een razendsnelle, scanbare 2- tot 3-laags website met korte merknaam, directe "
            "20-seconden helderheid boven de vouw, zichtbare prijzen en grondige pre-launch QA."
        ),
        goal_en=(
            "Build a fast, cleanly organized 2-3 tier website with a short hyphen-free domain, <20-second above-the-fold clarity, "
            "scannable 'you'-centered copy, upfront prices, copyright-clean visuals, and full cross-browser QA."
        ),
        inputs_from_steps=("OB-02", "OB-04", "OB-05"),
        outputs_to_steps=("OB-07", "OB-08", "OB-09"),
        linked_tree_nodes=("B4.2", "B8.1", "B9.2"),
        linked_phases=("product_concept_testing", "business_prototype_testing"),
        linked_components=("brand_narrative", "quality_management", "offering_portfolio"),
        primary_route="/venture-builder",
        frameworks_nl=(
            "20-Seconden Helderheidstest: beantwoord binnen 20s boven de vouw: (1) Wie ben je? (2) Wat is je missie? (3) Wat levert het mij op? (4) Waarom jij?",
            "Scanbare webtekst (Nielsen): alinea's van 1-2 zinnen, spreekwoordelijk 'je/jij' (niet 'wij'), beschrijvende koppen & linklabels, paginatitels <=64 tekens.",
            "3-Link Productregel & Snelheidsnorm: op elke productpagina terug naar Categorie + Home + Gerelateerd; zware/trage checkouts jagen tot 48% kopers weg.",
        ),
        frameworks_en=(
            "The 20-Second Clarity Test: above the fold answers Who are you? Mission? What's in it for me? Why choose you over rivals?",
            "Scannable Web Copy (Nielsen/Morkes): 1-2 sentence paragraphs, 'you' perspective, descriptive headers/links, page titles <=64 chars.",
            "3-Link Product Rule & Speed Guard: every product page links Back to Category + Home + Related; slow pages lose up to 48% of buyers.",
        ),
        pitfalls_nl=(
            "Prijzen verstoppen achter 'prijs op aanvraag' of aparte prijslijsten terwijl consumenten direct transparantie verwachten.",
            "Afbeeldingen of teksten zonder licentie van internet kopiëren — vrijwel alles online is automatisch auteursrechtelijk beschermd.",
        ),
        pitfalls_en=(
            "Hiding prices behind separate price sheets or inquiry walls instead of placing transparent pricing next to every product.",
            "Copying images, graphics, or text found online without explicit license (copyright protection is automatic on creation).",
        ),
        checklist=(
            _chk(
                "ob06_short_domain_identity",
                "Registreer korte, koppeltekenvrije domeinnaam + merkconsistente stijl",
                "Launch short hyphen-free domain & consistent visual identity",
                "Gebruik één herkenbaar logo, kleurenpalet, leesbare schreefloze typografie en zakelijke e-mail op eigen domein.",
                "Apply one consistent logo, high-contrast color palette, readable typography, and domain-branded email across all pages.",
            ),
            _chk(
                "ob06_20_second_clarity_test",
                "Haal de 20-Seconden Test op je homepage",
                "Pass the 20-Second Clarity Test with outside reviewers",
                "Test bij 3+ onbekenden of zij binnen 20 seconden exact kunnen navertellen wat je verkoopt en voor wie.",
                "Verify 3+ fresh testers can state what you offer, who it helps, and why you stand out within 20 seconds.",
            ),
            _chk(
                "ob06_scannable_copy_and_prices",
                "Maak teksten scanbaar ('je/jij') & zet prijzen + specs direct bij elk item",
                "Use scannable 'you'-copy and show prices & specs right beside items",
                "Voeg eigen scherpe productfoto's (multi-hoek/detail), maten, verpakking, betrouwbare verzendkosten en duidelijke CTA toe.",
                "Include clear multi-angle own photography, dimensions/specs, exact price next to each item, and benefit-driven headings.",
            ),
            _chk(
                "ob06_copyright_clean_fast_media",
                "Check beeldrechten, alt-teksten & snelle laadtijd op mobiel/desktop",
                "Audit media copyright licenses, alt text & checkout page speed",
                "Comprimeer afbeeldingen, verwijder zware vertragende scripts en voeg eigen copyright/watermerk toe op originele beelden.",
                "Compress images, eliminate bloated load blockers, confirm rights for every visual asset, and add descriptive alt attributes.",
            ),
            _chk(
                "ob06_three_link_nav_cross_browser_qa",
                "Test 2-3 laags navigatie, zoekbalk (>10 pag.) & formulieren cross-browser",
                "Verify 3-link product nav, search (>10 pages) & cross-browser forms",
                "Doorloop de volledige bestel- en contactflow zelf op desktop én mobiel (geen dode links of kapotte bevestigingsmails).",
                "Run full click-depth audit, broken-link scan, form/email test, and checkout walkthrough across major browsers/devices.",
            ),
            _chk(
                "ob06_authentic_founder_story",
                "Publiceer je authentieke Over Ons / Oprichtersverhaal + direct contact",
                "Publish authentic Founder Bio / About page + multi-channel contact",
                "Toon echte mensen, relevante ervaring, fysiek/vestigingsadres en zichtbaar telefoon-/e-mailcontact.",
                "Tell your founder story clearly ('deal with real people'), listing credentials, location, and responsive contact paths.",
            ),
            _chk(
                "ob06_paper_feng_shui_14tld_spec",
                "Teken eerst papieren 2- of 3-laags Feng Shui sitemap + volg 4-10 teken / 14-TLD regel",
                "Sketch paper-first 2/3-tier site topology & verify 4-10 char / 14-TLD spec",
                "Beperk tot commerciële TLD's (.com/.biz/.info/.pro/.net) met .net/.org/spelfout-redirects, broodkruimels en click-depth <=3 naar aankoop.",
                "Sketch site hierarchy on paper first, enforce commercial TLDs + defensive variants, omit search under 10 pages, and deploy breadcrumbs at scale.",
            ),
            _chk(
                "ob06_nine_step_image_2to1_typography",
                "Volg 9-stappen foto-pipeline (crop vóór schalen), 2:1 sans-serif & H1-H4 oogbeweging",
                "Run 9-step image pipeline (crop then resize), 2:1 sans-serif & H1-H4 eye-tracking layout",
                "Zet hoog-contrast sans-serif lettertypes met fallback in, declareer exact width/height naast koppen en schrap alle intro-splashpagina's.",
                "Crop before resizing images, limit heavy page media, set font fallback stacks, declare explicit width/height attributes, and ban splash pages.",
            ),
            _chk(
                "ob06_copyright_dmca_150k_protocol",
                "Borg $150k copyright-bescherming (registratie/watermerk) & voorkom Fair Use / DMCA-risico",
                "Secure formal copyright protection ($150k statutory ROI) & clear Fair Use / DMCA risks",
                "Vraag altijd schriftelijke toestemming bij externe content i.p.v. gokken op Fair Use; plaats ©-vermelding, watermerken en test 0 mail-bounces.",
                "Never gamble on Fair Use without written permission; register key original works ($150k statutory damages), add watermarks, and run zero-bounce QA.",
            ),
        ),
    ),
    _step(
        step_id="OB-07",
        step_number=7,
        part_ref="Part I, II, IV & V",
        book_chapters=(1, 8, 12, 17),
        title_nl="Stap 7 — Betalen, Fraudecheck, Fulfillment & Boekhouding",
        title_en="Step 7 — Payments, Fraud Guardrails, Fulfillment & Accounting",
        goal_nl=(
            "Zet veilige meervoudige betaalopties op, check altijd voorraad vóór afschrijving en "
            "factuur-/verzendadres tegen chargebacks, en voer audit-bestendige (accrual bij voorraad) boekhouding vanaf Dag 1."
        ),
        goal_en=(
            "Enable trusted payment methods with billing/shipping fraud verification and stock check BEFORE capture, "
            "run transparent fulfillment with tracking & 30-day returns, and keep audit-proof accrual/cash books from Day 1."
        ),
        inputs_from_steps=("OB-03", "OB-04", "OB-06"),
        outputs_to_steps=("OB-08", "OB-10"),
        linked_tree_nodes=("B5.4", "B7.2", "B9.1", "B9.3"),
        linked_phases=("business_development",),
        linked_components=("economic_model", "finance_capital", "operations_delivery", "value_streams"),
        primary_route="/financial-records",
        frameworks_nl=(
            "Betaal- & Fraudebescherming: als handelaar draag jij het chargeback-risico bij online kaarten; verifieer afwijkende factuur-/afleveradressen vóór verzending en incasseer nooit zonder voorraadcheck.",
            "Boekhoudregels: voorraadbedrijven moeten verplicht op factuur-/accrualbasis boeken (voorkomt schijnwinst); houd leningen/eigen inleg strikt gescheiden van belaste omzet.",
            "Fiscale dossierdiscipline: houd omzet-, kosten- en activa-/afschrijvingsregister bij (incl. % zakelijk woonoppervlak voor thuiswerkaftrek) en reserveer kwartaalbelasting + BTW.",
        ),
        frameworks_en=(
            "Payment & Fraud Control: merchants bear online card-not-present fraud liability — verify billing vs. shipping mismatches and confirm real stock BEFORE capturing payment.",
            "Accounting Rules: carry-inventory businesses MUST use Accrual-basis accounting (not cash-basis); isolate non-taxable loans/capital injections from sales revenue.",
            "Audit-Proof Records (IRC §6001 / EU statutory): log every receipt, separate capital vs. operating spend, maintain Asset & Depreciation log, and reserve quarterly/VAT taxes.",
        ),
        pitfalls_nl=(
            "Klanten direct afrekenen voor producten die uitverkocht zijn of orders zonder adrestraceerbaarheid verzenden.",
            "Eigen privé-stortingen of leningen op de zakelijke rekening zonder label boeken waardoor de fiscus ze als belaste omzet ziet.",
        ),
        pitfalls_en=(
            "Capturing payment on backordered/out-of-stock items or shipping suspicious mismatched-address orders unverified.",
            "Co-mingling loans or personal capital deposits with sales receipts, triggering false unreported-income tax penalties.",
        ),
        checklist=(
            _chk(
                "ob07_payment_options_and_fee_floor",
                "Richt passende betaalopties in (PSP / Merchant Account / Escrow) & reken fees door",
                "Set up multi-option payments & price in discount/gateway/chargeback fees",
                "Vergelijk PSP (snelle start, vaste fee) met eigen merchant account en vermijd contant per post of ongedekte methoden.",
                "Compare PSP vs. merchant account rates (incl. card-not-present surcharge, monthly minimum & escrow for high ticket).",
            ),
            _chk(
                "ob07_billing_shipping_fraud_check",
                "Activeer adresverificatie (AVS) & bel/mail bij afwijkend afleveradres",
                "Enforce billing vs. shipping address fraud checks before fulfillment",
                "Neem persoonlijk contact op bij verdachte spoedorders of verschillende factuur-/verzendadressen — dit bouwt ook klantvertrouwen.",
                "Require AVS/3DS checks and verify mismatched billing/shipping orders by phone/email before releasing goods.",
            ),
            _chk(
                "ob07_stock_check_before_charge",
                "Controleer actuele voorraad ALTIJD vóór definitieve betaling/incasso",
                "Verify physical/inventory availability BEFORE capturing payment",
                "Stel duidelijke bestelpunten (reorder points) en voorraadbuffer in zodat gretige kopers niet op 'uitverkocht' stuiten.",
                "Authorize first and capture only once stock is confirmed; set explicit reorder points and safety stock.",
            ),
            _chk(
                "ob07_shipping_tiers_returns_reorder",
                "Publiceer eerlijke verzendtarieven-tabel, tracking & helder 30-dagen retourbeleid",
                "Publish transparent shipping tier table, tracking & 30-day return policy",
                "Voorkom oneerlijk hoge standaard-verzendkosten voor lichte artikelen; verpak stevig en stuur altijd een persoonlijke bedankkaart mee.",
                "Offer multiple cost+transit options (never gouge small items), provide tracking + signature on high value, and pack securely.",
            ),
            _chk(
                "ob07_accrual_books_separate_loans",
                "Kies juiste boekhoudmethode (Accrual bij voorraad) & scheid leningen van omzet",
                "Lock Cash vs. Accrual method (mandatory if inventory) & isolate loans",
                "Gebruik professionele boekhoudsoftware met off-site back-up en registreer kapitaalstortingen apart van belaste verkopen.",
                "Use dedicated bookkeeping with backups; mandate Accrual accounting for inventory businesses and tag capital/loans separately.",
            ),
            _chk(
                "ob07_tax_reserve_assets_deductions",
                "Richt BTW/kwartaalbelastingpotje, activastaat & thuiswerk-aftrekdossier in",
                "Set up tax reserve, Asset & Depreciation schedule & deduction log",
                "Noteer zakelijke % van werkruimte (exclusief gebruik), domeinen, hardware en verzendkosten direct per transactie.",
                "Track sales tax/VAT nexus (incl. taxable shipping rules), quarterly tax reserves, Asset/Depreciation log, and home-office %.",
            ),
            _chk(
                "ob07_cnp_fee_audit_backup_rail",
                "Auditeer volledige CNP-fee structuur (+1-2% toeslag) & stel backup-betaalrail in",
                "Audit full CNP fee schedule (+1-2% online surcharge) & verify backup payment rail",
                "Check setup-, statement-, minimum- en gatewayfees, koop i.p.v. lease een virtual terminal en voorkom bevriezingsrisico via een 2e betaalroute.",
                "Compare CNP surcharge + monthly fees side-by-side, avoid leasing terminals, add <1-min express wallets alongside raw cards, and keep a backup PSP.",
            ),
            _chk(
                "ob07_destination_carrier_doublebox",
                "Hanteer 3-traps verzendmatrix, handtekening bij hoge waarde & double-boxing breekbaar",
                "Enforce 3-stage rate shopping, Signature Required high-value & double-box fragile packing",
                "Stuur bij zakelijke/dure drops altijd met Handtekening vereist, vergelijk carriers op gewicht/afstand, pak breekbaar dubbel in met bedankkaart & weiger contant/COD.",
                "Require signature on office/high-value shipments, double-box fragile parcels with a thank-you insert, refuse cash-in-envelope/COD, and hold paper checks until cleared.",
            ),
            _chk(
                "ob07_four_field_ledgers_setup",
                "Richt alle 4 wettelijke registers in (Income 5 velden, Asset 5 velden, Expense Part II/V, ZZP)",
                "Implement all 4 field-level ledgers (Income 5f, Asset 5f, Expense 3f, Worker log)",
                "Annoteer elke bon binnen 30 dagen (tegen geheugenverlies), bereken lineaire afschrijving (<50% regel!), wis demo-data in software & scherm toegang voor huisgenoten af.",
                "Run 6-step accounting setup (Business vs Personal isolation, access lock), log 5 Income + 5 Asset fields, annotate receipts immediately, and enforce <50% depreciation rule.",
            ),
            _chk(
                "ob07_sales_tax_nexus_fiscal_calendar",
                "Leg boekjaar + 3,5-mnd deadline, BTW-nexus (incl. verzending) & kwartaalafdracht vast",
                "Lock fiscal year (+3.5 mo deadline), sales tax/shipping nexus & quarterly estimated taxes",
                "Controleer verzendkosten-belasting, Use Tax, eventuele vrijgestelde staten (NOMAD) en moderne omzetdrempels (EU €10k OSS / VS Wayfair) + genereer 5 maandrapporten.",
                "Set calendar vs fiscal close (+3.5 mo deadline), configure checkout tax on shipping & nexus thresholds, remit quarterly estimated taxes, and review 5 standard reports.",
            ),
        ),
    ),
    _step(
        step_id="OB-08",
        step_number=8,
        part_ref="Part I, II, III, IV & VI",
        book_chapters=(1, 2, 6, 10, 13, 18),
        title_nl="Stap 8 — Persoonlijke Service (<24u), FAQ, Nieuwsbrief & Community",
        title_en="Step 8 — Personal Service (<24h), FAQ, Newsletter & Community",
        goal_nl=(
            "Maak van snel menselijk contact (<24u), transparante FAQ's, gratis vakkundig advies en "
            "een strikte opt-in nieuwsbrief + wekelijks ritme met verplichte rustdag jouw vertrouwensvoorsprong."
        ),
        goal_en=(
            "Turn <24h courteous human replies, comprehensive FAQ/Fact Sheets, free expertise, an anti-spam opt-in newsletter, "
            "and a disciplined weekly operating cadence (with a protected rest day) into repeat buyers and >=98% reputation."
        ),
        inputs_from_steps=("OB-05", "OB-06", "OB-07"),
        outputs_to_steps=("OB-09", "OB-10"),
        linked_tree_nodes=("B8.4", "B9.2", "F4.1"),
        linked_phases=("business_prototype_testing",),
        linked_components=("customer_success", "quality_management", "founder_readiness"),
        primary_route="/connected-accounts",
        frameworks_nl=(
            "24-Uurs Persoonlijke Regel: autoresponder direct voor ontvangstbevestiging, echte menselijke reactie <24 uur met bedankje & uitnodiging tot vervolgvraag.",
            "Kennisdeling verkoopt ('Try Before You Buy'): hyperlinked FAQ / Fact Sheet + vaste nieuwsbrief met nuttige tips voorkomt supportdrukte én verhoogt herhaalaankopen.",
            "Marktplaats- & Ondernemersritme: streef >=98% positieve reviews na en blokkeer vaste weekblokken voor sourcing, foto's, klantenservice, verzending en minimaal 1 vrije rustdag.",
        ),
        frameworks_en=(
            "<24h Personal Touch: immediate auto-acknowledgment + genuine named reply within 24h ending with thank-you and open invitation.",
            "Generous Expertise & FAQ Hub: hyperlink an exhaustive Fact Sheet covering service, returns, tax & shipping; share guides freely.",
            "Reputation & Weekly Cadence: maintain >=98% seller ratings and follow a repeatable weekly ops timetable that protects 1 weekly rest day.",
        ),
        pitfalls_nl=(
            "Ongevraagde bulk-e-mail (spam) sturen: breekt vertrouwen onherstelbaar en leidt tot blokkade wegens schending van host/ISP-voorwaarden (AUP).",
            "Geen wekelijkse rustdag inbouwen of bestellingen ad-hoc verwerken waardoor oprichters binnen enkele maanden opbranden.",
        ),
        pitfalls_en=(
            "Sending unsolicited bulk email (spam) or omitting opt-out links, risking ISP/host Acceptable Use termination and blacklisting.",
            "Operating 24/7 without a structured weekly shipping/listing schedule and rest day, accelerating founder burnout.",
        ),
        checklist=(
            _chk(
                "ob08_24h_human_response_sla",
                "Garandeer auto-ontvangstbevestiging én menselijke reactie binnen 24 uur",
                "Enforce <24h courteous human response SLA + order follow-up",
                "Voeg bij elk antwoord een korte handtekening (naam, rol, URL in 3-4 regels) en vraag na levering actief naar tevredenheid.",
                "Use immediate info@ auto-acknowledgment, respond thoughtfully inside 24h, and send post-delivery satisfaction check-ins.",
            ),
            _chk(
                "ob08_hyperlinked_faq_fact_sheet",
                "Bouw een hyperlinked FAQ / Fact Sheet voor alle veelgestelde vragen",
                "Publish comprehensive hyperlinked FAQ / Fact Sheet",
                "Behandel contact, bestelinstructies, garantie/retour, verzendtijden en BTW/sales tax in één overzichtelijke kennisbank.",
                "Cover ordering steps, warranty/returns, shipping matrix, taxes, and customer care in a linked FAQ before buyers hesitate.",
            ),
            _chk(
                "ob08_free_expertise_resource_hub",
                "Deel gratis praktijkkennis, checklists of keuzehulpen + bricks-&-clicks bridge",
                "Provide free niche guides/tools & cross-link offline/online touchpoints",
                "Zet je domein-URL op alle fysieke bonnen/verpakkingen en verzamel omgekeerd via je site wensen voor je kernaanbod.",
                "Give away authentic how-to knowledge freely and put your URL on all receipts/packaging to bridge physical & online loyalty.",
            ),
            _chk(
                "ob08_optin_newsletter_anti_spam_backup",
                "Start een opt-in waardegedreven nieuwsbrief + anti-spam & lijst-back-up",
                "Run strict opt-in newsletter with zero spam & backed-up subscriber list",
                "Stuur op vast ritme waardevolle tips/nieuwe items met makkelijke afmeldlink, in kleine batches en mét regelmatige CSV-backup.",
                "Send consistent value-first newsletters only to explicit opt-ins, honor one-click unsubscribe, and regularly back up the list.",
            ),
            _chk(
                "ob08_weekly_ops_rhythm_and_rest_day",
                "Leg wekelijks operationeel schema vast incl. >=98% reviewdoel & 1 rustdag",
                "Lock weekly ops timetable (>=98% feedback discipline & 1 rest day)",
                "Plan vaste dagen voor inkoop, fotografie, listings/updates, verpakken/verzenden én beschermde hersteltijd.",
                "Time-block sourcing, photo shoots, listings, daily support, shipping, and one non-negotiable day off every week.",
            ),
            _chk(
                "ob08_3part_courtesy_inline_quoting",
                "Gebruik 3-delig reactiescript ($1-$2 heuristiek) & inline quoting (> + <snip>)",
                "Apply 3-part courtesy script ($1-$2 heuristic) & inline email quoting (> + <snip>)",
                "Beantwoord meerdelige vragen regel-voor-regel met '>' en '<snip>', vermijd 'gratis' reclame-autoresponders en open/sluit elke reactie warm.",
                "Use 3-part courtesy bookends (thank -> full answer -> invite follow-up), inline quoting on multi-part questions, ad-free autoresponders, and anti-harvester contact forms.",
            ),
            _chk(
                "ob08_vip_codes_and_bricks_survey",
                "Lanceer exclusieve VIP-/partner-kortingscodes & 3-vragen winkelkassa-onderzoek",
                "Issue exclusive VIP/partner promo codes & run 3-question bricks-and-clicks survey",
                "Geef vaste fans en partnerbedrijven eigen kortingscodes (Alfresco-hefboom) en vraag fysieke bezoekers naar hun online productwensen.",
                "Create exclusive fan-club/corporate promo codes, publish all 4 local MVP details (fees, hours, parking, reviews), and poll offline buyers on web wishes.",
            ),
            _chk(
                "ob08_moderation_and_live_chat_threshold",
                "Activeer verplichte vooraf-moderatie & zet Live Chat pas aan bij >=100 actieve fans",
                "Enforce mandatory pre-moderation & hold Live Chat until strong active repeat traffic",
                "Keur reacties vooraf goed tegen laster/spam, houd discussiefora gericht op het brede passiethema (nooit 'winkelklachten') en vermijd lege live chat.",
                "Pre-moderate all UGC/reviews against libel, center communities on the broader passion topic, and wait for meaningful active repeat volume before live chat.",
            ),
        ),
    ),
    _step(
        step_id="OB-09",
        step_number=9,
        part_ref="Part I, III & IV",
        book_chapters=(1, 4, 9, 10, 14, 15),
        title_nl="Stap 9 — SEO, Analytics, Multi-Channel & Gerichte Promotie",
        title_en="Step 9 — SEO, Analytics, Multi-Channel & Targeted Publicity",
        goal_nl=(
            "Trek koopklare bezoekers via zoekmachines (keywords + indexeerbare tekst + kwaliteitslinks), "
            "multi-channel synergie, behulpzame niche-participatie en meetbare CPC/CTR-campagnes."
        ),
        goal_en=(
            "Win high-intent traffic via indexable on-page SEO and complementary partner links, cross-promote across "
            "own site and marketplaces, participate helpfully in niche communities, and measure ad spend via CPC/CTR."
        ),
        inputs_from_steps=("OB-06", "OB-08"),
        outputs_to_steps=("OB-10",),
        linked_tree_nodes=("B8.2", "B8.3", "B10.3"),
        linked_phases=("business_development", "business_prototype_testing"),
        linked_components=("marketing_demand", "channels_distribution", "sales_operations"),
        primary_route="/venture-builder",
        frameworks_nl=(
            "On-Page SEO Basis: plaats zoektermen (incl. combinaties & synoniemen) in domein/URL, <title>, <meta description>, H1-H3, eerste 50-100 woorden zichtbare tekst en alt-teksten.",
            "Autoriteit zonder trucjes: verdien kwaliteitslinks via partner-sites, branchegidsen en behulpzame sub-guides — vermijd zware onleesbare hero-animaties die zoekmachines blokkeren.",
            "Paid Ads Economie: begrijp CPM (kosten per 1.000 weergaven — let op niet-ontdubbelde herhaalbezoeken) vs. CPC/CTR (afrekenen op gerichte kliks & zoekintentie).",
        ),
        frameworks_en=(
            "On-Page SEO Discipline: place real buyer phrases in URL, <title>, <meta description>, H1-H3, opening 50-100 words of crawlable text, and image alt tags.",
            "Authority & Multi-Channel: earn inbound links from complementary niche partners and directories; cross-link proprietary site <-> marketplaces/POD.",
            "Paid Media Economics: understand CPM impression bloat vs. performance-aligned CPC/CTR search ads and test small before scaling spend.",
        ),
        pitfalls_nl=(
            "Geld verspillen aan ongerichte banner-campagnes op basis van CPM terwijl je doelgroep en zoekconversie nog niet zijn bewezen.",
            "Winacties/prijsvragen houden zonder expliciete begin-/einddatum, spelregels en juridische check (loterij-/kansspelwet).",
        ),
        pitfalls_en=(
            "Buying broad CPM banner ads before validating intent-based search/CPC conversion rates and organic channel fit.",
            "Running sweepstakes or giveaways without fixed start/end dates, official rules pages, or jurisdiction compliance.",
        ),
        checklist=(
            _chk(
                "ob09_onpage_seo_indexability",
                "Optimaliseer koopintentie-zoekwoorden in titles, koppen, openingsalinea & alt-tekst",
                "Optimize buyer-intent keywords across URL, titles, H1-H3 & crawlable copy",
                "Zorg dat kernboodschap als echte HTML-tekst hoog in de pagina staat en niet verstopt zit in afbeeldingen of scripts.",
                "Verify key buyer search phrases sit in crawlable HTML text near the top of pages, metadata, and descriptive image alt text.",
            ),
            _chk(
                "ob09_partner_links_community_sig",
                "Bouw kwaliteitsbacklinks via aanvullende partners & 3-4 regelige forum-signatuur",
                "Build complementary partner link exchanges & helpful community presence",
                "Geef waardevolle antwoorden in nichegroepen met alleen een bescheiden handtekening (naam, functie, link).",
                "Exchange links with non-competing complementary businesses and participate helpfully with a clean 3-4 line signature.",
            ),
            _chk(
                "ob09_multichannel_cross_promotion",
                "Koppel eigen site, marktplaatsen & print-on-demand wederzijds aan elkaar",
                "Connect proprietary site, marketplaces & POD listings into one funnel",
                "Verwijs op marktplaatsen en verpakkingen terug naar je eigen hoofddomein + opt-in gids (binnen platformregels).",
                "Cross-link external storefront/marketplace buyers back to your owned site hub and opt-in newsletter within platform rules.",
            ),
            _chk(
                "ob09_pr_and_compliant_giveaways",
                "Zet gerichte PR-pitches, affiliaties of juridisch correcte winacties in",
                "Execute targeted PR pitches & legally compliant giveaways/contests",
                "Publiceer duidelijke start-/einddatums (nooit tussentijds veranderen), voorwaarden en eerlijke winstkansen.",
                "Pitch concrete story angles to niche press/blogs and enforce strict written rules & locked deadlines on any giveaway.",
            ),
            _chk(
                "ob09_cpm_vs_cpc_conversion_tracking",
                "Meet advertentie-ROI op CPC/CTR en echte verkopen (niet alleen kliks/ranking)",
                "Track ad ROI on CPC/CTR & actual sales rather than vanity traffic",
                "Start met klein intentie-gestuurd zoekbudget en zet campagnes stil als kosten per verkoop boven marge uitkomen.",
                "Benchmark CPM vs. intent-driven CPC campaigns strictly by cost-per-order and profitable payback before scaling budget.",
            ),
            _chk(
                "ob09_seo_baseline_and_hub_spoke_links",
                "Voer 3-staps SEO-nulmeting uit & bouw diepe Hub-and-Spoke gidsen (6-7 kerntermen)",
                "Run 3-step SEO baseline audit & build Hub-and-Spoke content clusters (6-7 core terms)",
                "Inspecteer concurrent-metadata, focus op 6-7 koopzinnen in de eerste 50 woorden + rijke ankerteksten en claim eerst lokale/niche-mappen boven dure algemene gidsen.",
                "Audit own brand, backlinks & rival <title>/meta code; target upstream engines (Google/Bing), focus on 6-7 phrases, and prioritize local/niche directories.",
            ),
            _chk(
                "ob09_30kb_batched_newsletter_rss",
                "Houd nieuwsbrieven <=30 KB in off-peak batches + publiceer RSS/XML-feed voor blogs",
                "Keep newsletters <=30 KB in off-peak batches & expose RSS/Atom feeds on blogs",
                "Laat elke editie extern proeflezen, test tegen zakelijke HTML-filters, bouw aan autoriteit zonder directe blog-ad-illusie (~$50/mnd) en bescherm IM/SMS tegen ongevraagde push.",
                "Proofread editions externally, throttle off-peak sends <=30 KB with list backups, add RSS/Atom feeds on niche blogs, and ban unsolicited IM/SMS promo blasts.",
            ),
            _chk(
                "ob09_marketplace_listing_timing_upgrade",
                "Plan veiling/promo-eindtijden zat/zon & kies enkel positieve-ROI upgrades (Gallery Thumbnail)",
                "Schedule weekend evening endings & limit paid listing upgrades to positive-ROI slots",
                "Gebruik 6-7 woordentitels + echte eigen foto's + Gallery Thumbnail ($0,25) en mijd dure Homepage Featured upgrades op kleine marges.",
                "Use 6-7 word keyword-packed titles, 5-6+ real-unit photos, Saturday/Sunday evening end times, and skip overpriced featured promos on low-margin items.",
            ),
        ),
    ),
    _step(
        step_id="OB-10",
        step_number=10,
        part_ref="Part I, II, IV, V & VI",
        book_chapters=(1, 8, 14, 15, 17, 18),
        title_nl="Stap 10 — Meten, Verbeteren, Opschalen & Internationaal Handelen",
        title_en="Step 10 — Review, Revise, Scale & Cross-Border Trade",
        goal_nl=(
            "Lanceer slank, stuur wekelijks bij op webanalytics (referrers + zoektermen) en P&L, "
            "schaal catalogus & hosting mee (>20 SKU's -> database-store), en regel export/Incoterms veilig voor internationaal."
        ),
        goal_en=(
            "Launch lean and iterate via analytics (referrers & search queries) and weekly P&L checks, upgrade catalog/hosting "
            "as SKUs scale (>20 SKUs dynamic storefront), and enforce localization, Incoterms, export screening & escrow globally."
        ),
        inputs_from_steps=("OB-07", "OB-08", "OB-09"),
        outputs_to_steps=(),
        linked_tree_nodes=("B4.4", "B10.1", "B10.4"),
        linked_phases=("business_prototype_testing",),
        linked_components=("performance_learning", "scaling_lifecycle", "planning_projects_change"),
        primary_route="/venture-profile",
        frameworks_nl=(
            "Webanalytics Stuurwiel: bekijk referrer-rapporten (waar komen betalende bezoekers echt vandaan?) en interne zoektermen om aanbod/copy te verbeteren.",
            "Schaaldrempels: >20 SKU's vraagt dynamische database-catalogus; stijgende latency vraagt tijdige upgrade van shared naar dedicated/cloud hosting met uptime-alerts.",
            "Cross-Border Checklist: menselijk nagekeken vertalingen zonder straattaal, Proforma/Commercial Invoice, Certificate of Origin, Incoterms (EXW/FOB/CFR/CPT), sanctie-/exportcheck, voorafbetaling/escrow & transportverzekering.",
        ),
        frameworks_en=(
            "Analytics Feedback Loop: audit referrer logs, entry pages, and actual search keywords regularly to refine offers and conversion.",
            "Scaling Thresholds: move >20 SKUs onto database-driven catalogs and upgrade hosting before latency degrades checkout conversion.",
            "International Trade Discipline: human-proofread localization, Proforma & Commercial Invoices, Certificate of Origin, Incoterms (EXW/FOB/CFR/CPT), export compliance screening (avoid >$100k fines), and escrow/upfront payment + insurance.",
        ),
        pitfalls_nl=(
            "Wachten op een 'perfecte' website voordat je lanceert in plaats van lean starten en doorlopend verbeteren.",
            "Internationaal verzenden of software/goederen exporteren zonder exportcontroles/sanctielijsten, Incoterms-afspraken of betaalzekerheid.",
        ),
        pitfalls_en=(
            "Delaying launch endlessly waiting for perfection instead of shipping a compliant MVP and iterating on live data.",
            "Shipping internationally without export/sanctions screening, explicit Incoterms, insured express transit, or escrow/home-currency upfront payment.",
        ),
        checklist=(
            _chk(
                "ob10_analytics_referrer_keyword_loop",
                "Analyseer maandelijks/wekelijks referrers, zoektermen & uitvalpagina's",
                "Run recurring analytics review on referrers, search terms & drop-offs",
                "Versterk kanalen die echt verkopen en verwijder knelpunten in de bestelstappen.",
                "Inspect referrer reports, search query logs, and funnel drop-off steps; double down on profitable acquisition channels.",
            ),
            _chk(
                "ob10_weekly_pnl_and_uptime_review",
                "Monitor winst & verlies (P&L), kaspositie & geautomatiseerde uptime-alerts",
                "Review P&L / cash flow weekly and enforce automated uptime alerts",
                "Stuur bij op bruto marge, retouren en serverbereikbaarheid (nooit 'launch and forget').",
                "Monitor P&L margin, cash conversion, return rates, and automated uptime/broken-link alerts every week.",
            ),
            _chk(
                "ob10_catalog_refresh_hosting_scale",
                "Voeg continu nieuw aanbod toe & schaal naar DB-catalogus / betere hosting",
                "Refresh catalog regularly & scale DB architecture (>20 SKUs) + hosting",
                "Investeer winst selectief terug in bestlopende SKU's, betere beelden en automatisering voordat werkdruk piekt.",
                "Maintain steady catalog additions, adopt database storefronts above ~20 SKUs, and upgrade hosting proactively.",
            ),
            _chk(
                "ob10_localization_and_incoterms",
                "Regel menselijk gecontroleerde lokalisatie & heldere Incoterms voor buitenland",
                "Verify human-proofread localization & explicit Incoterms (EXW/FOB/CFR/CPT)",
                "Gebruik eenvoudig, jargonvrij taalgebruik, cultureel passende aanspreekvormen en duidelijke leveringsrisico-verdeling.",
                "Strip idioms for global readability, proofread translated key pages natively, and specify Incoterms + landed fees upfront.",
            ),
            _chk(
                "ob10_export_controls_escrow_insurance",
                "Toets exportcontroles/sancties, douanedocumenten, verzekering & escrow-betaling",
                "Clear export controls/sanctions, customs docs, insurance & escrow payment",
                "Stel Proforma/Commercial Invoice en Certificate of Origin op en lever pas na vooruitbetaling of vertrouwde escrow.",
                "Screen export restrictions/denied lists, prepare Proforma/Commercial Invoices, insure express shipping, and use upfront/escrow payment.",
            ),
            _chk(
                "ob10_uptime_5to60min_outage_protocol",
                "Draai 5-60 min uptime-/404-monitoring & volg 4-stappen Outage-Escalatieworkflow",
                "Run 5-60 min uptime/broken-link monitoring & follow 4-step outage escalation",
                "Check eerst statuspagina, wacht herhaalde meldingen af, bewaar logs en schaal af bij chronisch trage shared hosting.",
                "Poll availability/images/links every 5-60 min (never 1s), log recurring slowness on shared hosts, and migrate to VPS/dedicated when latency grows.",
            ),
            _chk(
                "ob10_weekend_comp_6step_merchandising",
                "Draai wekelijkse zat/zon afgelopen-verkopen audit & 6-stappen merchandising-loop",
                "Execute weekly Sat/Sun completed-listing demand audit & 6-step merchandising loop",
                "Herzie je aanbod wekelijks op echte verkochte prijzen en zet teruggekeerde zoekwoorden om in nieuwe producten/gidsen.",
                "Audit actual weekend sold comps to retire dead SKUs, refine pricing, and feed search-log terms into fresh inventory drops.",
            ),
            _chk(
                "ob10_cultural_salutations_2500_eei_ftz",
                "Pas land-aanspreekvormen (DE/BE/IN/JP), >$2.500 exportaangifte & Free Trade Zones toe",
                "Enforce regional salutations, >$2,500 export filing (EEI) & FTZ duty optimization",
                "Vermijd 'Fräulein'/voornamen waar ongepast, test non-Western UX-dichtheid, raadpleeg consulaat-handelsgroepen en check FTZ's tegen tussentijdse invoerrechten.",
                "Apply correct Austria/Belgium/India/Japan business titles, file >$2,500 export declarations, ask consulates for trade groups, and check FTZ duty deferral.",
            ),
        ),
    ),
)


def get_online_blueprint_step(step_id: str) -> Optional[Dict[str, Any]]:
    """Return canonical step dictionary for an ID like 'OB-01'."""
    for step in ONLINE_LAUNCH_STEPS:
        if step["id"] == step_id:
            return step
    return None


def get_all_step_check_ids() -> Set[str]:
    """Return the set of every valid checklist item ID across OB-01..OB-10."""
    ids: Set[str] = set()
    for step in ONLINE_LAUNCH_STEPS:
        for item in step["checklist"]:
            ids.add(item["id"])
    return ids


def get_online_blueprint_catalog() -> Dict[str, Any]:
    """Return complete static blueprint catalog metadata."""
    return {
        "source": ONLINE_BLUEPRINT_SOURCE,
        "site_goal_models": list(SITE_GOAL_MODELS),
        "archetypes_catalog": list(ONLINE_BUSINESS_ARCHETYPES),
        "ten_must_have_features": list(TEN_MUST_HAVE_SITE_FEATURES),
        "steps": list(ONLINE_LAUNCH_STEPS),
    }
