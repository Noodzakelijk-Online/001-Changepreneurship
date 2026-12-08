"""Structured Playbook & Failure-Pattern Knowledge Base for Changepreneurship.

Synthesizes timeless operational knowledge across:
  1. First-Principles Dual-Axis Founder & Venture Capability Architecture
  2. EFMD / Jonathan T. Scott (2nd Ed.) — all 36 chapters across Parts I-IV
  3. Entrepreneur.com — all 8 core hubs & Small Business Encyclopedia
  4. Online Business Launch Blueprint — all 19 chapters / 6 parts modernized

Used deterministically by:
  - VentureTreeEngine (failure-pattern scanner, node playbooks, checklists)
  - AIContextBuilder (bounded, provenance-tagged prompt injection)
  - Frontend Playbook Drawer (/venture-blueprint & Venture Builder)
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

from src.data.online_business_blueprint import ONLINE_BLUEPRINT_SOURCE


KNOWLEDGE_SOURCES: Tuple[Dict[str, str], ...] = (
    {
        "id": "first_principles",
        "title": "First-Principles Founder & Venture Capability Model",
        "scope": "8 Founder capability layers (F1-F8), 11 Company lifecycle stages (B0-B10), N1/N2/N3 safety tiers, V0-V5 certainty ladder.",
    },
    {
        "id": "efmd_scott_36ch",
        "title": "EFMD / Jonathan T. Scott — Building a Successful Business (36 Chapters)",
        "scope": "Empirical patterns from 224 SMEs in 14 countries: 4 entry routes, 13 failure causes, 18 pricing tactics, Garvin quality, 12-step delegation, supplier/lease vetting, circular waste reduction.",
    },
    {
        "id": "entrepreneur_com_8pillars",
        "title": "Entrepreneur.com Core Pillars & Encyclopedia Synthesis",
        "scope": "8 editorial pillars + Encyclopedia: startup checklists, SBA/bootstrap/VC/SAFE/term sheets, Franchise FDD 23-item DD, unit economics (CAC/LTV/Burn Multiple), SEO/funnel/retention, HR classification, AI/cybersecurity, burnout/80% slack, SDE/EBITDA exits.",
    },
    ONLINE_BLUEPRINT_SOURCE,
)


def _pb(
    *,
    sources: List[str],
    core_patterns: List[str],
    trade_offs: List[str] = (),
    formulas: List[Dict[str, str]] = (),
    checklists: List[str] = (),
    common_failures: List[str] = (),
    diagnostic_questions: List[str] = (),
) -> Dict[str, Any]:
    return {
        "sources": list(sources),
        "core_patterns": list(core_patterns),
        "trade_offs": list(trade_offs),
        "formulas": list(formulas),
        "checklists": list(checklists),
        "common_failures": list(common_failures),
        "diagnostic_questions": list(diagnostic_questions),
    }


NODE_PLAYBOOKS: Dict[str, Dict[str, Any]] = {
    # ------------------------------------------------------------------
    # TRACK A: FOUNDER (F1 .. F8)
    # ------------------------------------------------------------------
    "F1": _pb(
        sources=["first_principles", "efmd_scott_36ch", "entrepreneur_com_8pillars", "online_business_blueprint_19ch"],
        core_patterns=[
            "Build strictly on personal hardware, accounts, and non-employer time to keep IP clean (PIIA-ready).",
            "Check municipal home-business zoning, lease/mortgage allowances, DBA/trade name, and visa work authorization before commercial activity.",
            "Identify licensing, VOG/background checks, health/safety permits, and spousal guarantee consent early ('ignorance of the law is no excuse').",
        ],
        trade_offs=[
            "Part-time moonlighting protects salary vs. increases employer IP/conflict exposure if contracts are vague.",
        ],
        checklists=[
            "Read current employment contract for non-compete, non-solicitation, and moonlighting clauses.",
            "Verify home-office zoning (whether clients visit or signage is restricted).",
            "Confirm banking KYC/KYB readiness and director eligibility.",
            "Map unemployment/benefits/allowance impact before logging commercial hours.",
        ],
        common_failures=[
            "Building prototypes on an employer laptop and triggering disputed IP ownership.",
            "Assuming residential zoning allows client traffic, inventory storage, or exterior signs.",
        ],
        diagnostic_questions=[
            "If an investor or lawyer audited the origin of your prototype today, is every hour and line of code provably clean?",
        ],
    ),
    "F2": _pb(
        sources=["first_principles", "efmd_scott_36ch", "entrepreneur_com_8pillars"],
        core_patterns=[
            "Separate liquid unencumbered runway from household emergency reserves and illiquid home equity or retirement funds.",
            "Secure credit lines, mortgage eligibility, and disability/health coverage WHILE still employed — lenders favor steady paychecks.",
            "Budget founder living wages inside business costs even if temporarily living off savings (EFMD Ch. 11).",
        ],
        trade_offs=[
            "Zero outside capital enforces frugality (10% capital / 90% guts) vs. undercapitalization kills momentum in year 1.",
        ],
        formulas=[
            {"name": "Effective Runway (months)", "expression": "(Unencumbered Liquid Cash / Monthly Essential Burn) - Re-employment Parachute", "benchmark": ">= 6 months before quitting full-time job"},
        ],
        checklists=[
            "Separate personal household cashbook from dedicated business bank account.",
            "Reserve VAT/sales tax and income tax separately — VAT is never your money.",
            "Lock an explicit Affordable Loss cap for Tier-2 experiments.",
        ],
        common_failures=[
            "Confusing gross revenue or accounting profit with spendable personal cash.",
            "Forgetting health/disability insurance, pension, and taxes when comparing salary to freelance revenue.",
        ],
        diagnostic_questions=[
            "If the venture produces €0 revenue for 6 months, which exact month does household liquidity cross zero?",
        ],
    ),
    "F3": _pb(
        sources=["first_principles", "efmd_scott_36ch", "entrepreneur_com_8pillars"],
        core_patterns=[
            "EFMD 3 stages: Attitude (curiosity, will to win) -> Implementation (action without applause) -> Diligence (resilience without stubbornness).",
            "Defeat the 4 core fears: age (Dell at 13 / Sanders at 64), little money, rejection (try twice as often), and lack of formal business degree.",
            "Adopt a staircase definition of success and calibrate fear against overconfidence bias (Wright: healthy caution keeps pilots alive).",
        ],
        trade_offs=[
            "Persistence in problem commitment vs. stubbornness on a failing solution (Coca-Cola 'New Coke' vs. Ray Kroc cutting losers fast).",
        ],
        checklists=[
            "Test starting motives: pull-oriented building vs. pure desperation or escape ('no other choice', 'more free time').",
            "Actively log contradicting customer responses to counter confirmation bias.",
        ],
        common_failures=[
            "Taking customer 'no' personally or over-indexing on polite encouragement from friends/family.",
            "Romanticizing overnight unicorn stories instead of building sustainable SME earnings (Shane top-10 myths).",
        ],
        diagnostic_questions=[
            "What disconfirming evidence would convince you in 30 days to change your current approach?",
        ],
    ),
    "F4": _pb(
        sources=["first_principles", "efmd_scott_36ch", "entrepreneur_com_8pillars"],
        core_patterns=[
            "Founder strain comes primarily from decision fatigue, identity fusion (self-worth = metrics), and chronic recovery deficit — not hours alone.",
            "Keep schedules around ~80% utilization while scaling so urgent surprises do not collapse execution quality.",
            "Spot operational overwork early (irritability, sleep disruption, avoidance of hard outreach via 'safe busyness') and keep a 2-week pause plan (GDPR Art. 9 safe-harbor: operational pacing only).",
        ],
        checklists=[
            "Tackle highest-friction customer/sales task before low-value tweaking.",
            "Maintain at least one non-work physical/recovery routine and clean pause handover protocol.",
        ],
        common_failures=[
            "Running at 100% alarm mode indefinitely until reactive bad decisions accumulate.",
            "Busywork procrastination (redesigning logos/websites) to avoid picking up the phone.",
        ],
        diagnostic_questions=[
            "If you are unreachable for 14 days, what breaks immediately and what stays paused safely?",
        ],
    ),
    "F5": _pb(
        sources=["first_principles", "efmd_scott_36ch", "online_business_blueprint_19ch"],
        core_patterns=[
            "Real progress runs on uninterrupted calendar blocks with fresh cognitive energy — not leftover midnight hours.",
            "15-20 minute opening/closing daily planning prevents fragmentation across 30+ small daily founder tasks.",
            "Build an independent founder stack (laptop, phone number, email, domain, password vault, surge/UPS battery backup, automated off-site backups) and physical switch-off boundary.",
        ],
        checklists=[
            "Protect dedicated deep-work blocks in calendar and keep a weekly ops rhythm with 1 protected rest day.",
            "Batch admin errands, separate family vs. business hardware/OS profiles, and store equipment inventory + receipts off-site.",
        ],
        common_failures=[
            "Mixing employer assets or personal email threads with customer operations.",
            "Operating without off-site backups or a recovery plan (2 of 5 disaster-hit firms close within 5 years).",
        ],
    ),
    "F6": _pb(
        sources=["first_principles", "efmd_scott_36ch", "entrepreneur_com_8pillars", "online_business_blueprint_19ch"],
        core_patterns=[
            "Household surprises sink more ventures than competitors — align partners on income, time, and risk early.",
            "Break founder isolation through candid peer masterminds and mentors rather than cheerleaders (EFMD Failure #12).",
            "Co-founder teams need complementary strengths (never clones) + formal written governance before equity gains value; vet remote freelancers with 3+ references and a responsiveness test.",
        ],
        checklists=[
            "For solo founders: establish at least 2 honest industry/founder sparring partners.",
            "For co-founders: execute written 4y/1y vesting cliff, PIIA IP transfer, Good/Bad Leaver & deadlock clauses.",
        ],
        common_failures=[
            "50/50 equity split on a handshake with zero vesting; co-founder exits after 3 months holding half the company.",
        ],
    ),
    "F7": _pb(
        sources=["first_principles", "efmd_scott_36ch", "entrepreneur_com_8pillars"],
        core_patterns=[
            "Zero-to-one founders must combine discovery listening, 30-second clarity, scrappy concierge execution, selling courage, napkin margin math, and clean daily admin.",
            "Practice describing benefit and problem fit in <30 seconds so buyers can talk without boredom (EFMD Ch. 5/28).",
        ],
        checklists=[
            "Deliver first version manually or via low-cost tooling before hiring agencies.",
            "Never perform free work without explicit test milestones or future leverage.",
        ],
        common_failures=[
            "Outsourcing core product/sales too early because the founder avoids learning the basics.",
        ],
    ),
    "F8": _pb(
        sources=["first_principles", "efmd_scott_36ch", "entrepreneur_com_8pillars"],
        core_patterns=[
            "Align business archetype with lifestyle goal: solo practitioner vs. profitable SME vs. VC-backed scale (where <1 in 4,000 startups win institutional VC).",
            "Match cash urgency (<60 day service cashflow vs. 18-month build) with personal runway and prior experience (try/shadow industry first).",
        ],
        checklists=[
            "Test venture daily routine against energy givers/drainers (owner of dental lab story: admin > craft led to burnout).",
        ],
        common_failures=[
            "Adopting a hyper-growth SaaS/VC playbook for a lifestyle SME — or vice versa.",
        ],
    ),

    # ------------------------------------------------------------------
    # TRACK B: BUSINESS (B0 .. B10)
    # ------------------------------------------------------------------
    "B0": _pb(
        sources=["first_principles", "efmd_scott_36ch", "entrepreneur_com_8pillars"],
        core_patterns=[
            "Explicitly choose among 4 valid entry routes: Part-Time/Side-Hustle, Full-Time Startup, Buying an Existing Business, or Franchising.",
            "Set pre-committed stop, pivot, and long-term exit criteria upfront while objective (EFMD Ch. 11 Section 9 + Entrepreneur.com 12-36m exit horizon).",
        ],
        checklists=[
            "Part-Time: confirm customer availability windows outside day job.",
            "Startup: minimize fixed overhead until behavioral validation.",
            "Existing Business or Franchise: complete dedicated due diligence checklists before any deposit.",
        ],
        common_failures=[
            "Buying a 'sunny lifestyle' failing shop or franchise on seller promises without independent audit.",
        ],
    ),
    "B0.3": _pb(
        sources=["efmd_scott_36ch", "entrepreneur_com_8pillars"],
        core_patterns=[
            "4 Entry Routes demand completely different due diligence:",
            "1) Part-time: keeps income bridge, risks slow momentum and limited live service hours.",
            "2) Full-time Startup: highest flexibility, longest ramp-up (often 5-7y to mature base).",
            "3) Buy Existing Business: inspect REAL reason for sale (unprofitable, shrinking demand, obsolete gear).",
            "4) Franchise: verify all 5 Franchise 500 pillars (Costs/Fees, Support, Size/Growth, Brand, Audited Financials) + legal 14-day FDD review.",
        ],
        checklists=[
            "Acquisition 15-pt check: history, co-owners, debt/liens, pending lawsuits, permits, equipment/warranty, customer & supplier retention, demographics, 3y audits, inventory validity, IP rights, payback period, seller transition commitment in writing.",
            "Franchise 23-item FDD check: wait mandatory 14 days, audit Item 2 (management), Item 3/4 (litigation/bankruptcy), Item 5-7 (all fees & capex), Item 19 (written earnings vs illegal verbal claims), Item 20 (call 5-10 current & departed franchisees), Item 21 (franchisor financials), territory exclusivity, hire specialist franchise attorney.",
        ],
        common_failures=[
            "Signing franchise or purchase agreements based on slick sales pitches or verbal revenue claims omitted from FDD Item 19.",
        ],
    ),
    "B1": _pb(
        sources=["first_principles", "efmd_scott_36ch", "entrepreneur_com_8pillars", "online_business_blueprint_19ch"],
        core_patterns=[
            "79% of profitable business ideas originate outside the founder (27% customers, 16% suppliers, 15% competitors, 15% literature/web, 6% staff — EFMD Ch. 3).",
            "Separate the End User, Decision Maker, Gatekeeper, and Economic Buyer; never target 'everyone'.",
            "Research the 3 Cs online (Competitors, Customers, Culture — lurk first to learn community rules & vocabulary) and anchor on the 4 Cs that sell (Cheap/Value, Customized/Hard-to-find, Convenient, Content-rich).",
        ],
        checklists=[
            "Log who hurts, how often, financial/time cost of status quo, and switching barriers.",
            "Avoid leading survey questions ('Would you eat at a nice restaurant? Yes/No').",
            "Observe 10+ real community questions/complaints before pitching a single product.",
        ],
        common_failures=[
            "Assuming founder preference equals buyer demand ('75% of bad ideas should fail on paper, not on the street').",
            "Pitching cold into online communities before lurking or learning unspoken rules.",
        ],
    ),
    "B2": _pb(
        sources=["first_principles", "efmd_scott_36ch", "online_business_blueprint_19ch"],
        core_patterns=[
            "Every research sprint pursues 2 core targets: reliable cost estimate AND realistic demand estimate (who buys, how many, how long demand lasts).",
            "Always apply Triangulation (combine primary interviews/field observation + secondary demographics/government data) and pilot-test questionnaires on ~12 people.",
            "Evaluate World Bank IFC 5 environment checks & honest SWOT before selecting location or scaling.",
            "Run 3-pillar online competitor teardown: Selling/Upsells, Site Organization/Click Depth, and Educational Depth/Stickiness.",
        ],
        checklists=[
            "Estimate bottom-up SOM using Worst/Expected/Best scenarios (~1% realistic capture of addressable pool).",
            "Track direct vs indirect competitors, completed online marketplace sales comps, and why buyers pick them.",
        ],
        common_failures=[
            "Validating only with 6 friends/family members or picking crowded high-failure sectors blindly (EFMD/Shane 0.77 entry-failure correlation).",
        ],
    ),
    "B3": _pb(
        sources=["first_principles", "efmd_scott_36ch", "entrepreneur_com_8pillars", "online_business_blueprint_19ch"],
        core_patterns=[
            "Design across 3 Product Levels: Core Benefit (why people actually buy) + Actual Product (quality/design/features) + Augmented Product (service, delivery, warranty — where small businesses beat giants).",
            "Choose ONE focused competitive strategy (Low-Cost, Differentiation, Focus/Niche, Innovation) and 'do one thing well' online — avoid trying to be all things to everyone.",
            "Resolve the 7 Business Model Paradoxes consciously (margin vs volume, profitability vs market share, less choice = often more sales, competition vs cooperation).",
        ],
        checklists=[
            "Write clear USP + pinpoint a competitor weakness small agile teams can win on.",
            "Cut bloated menu/SKU sprawl to test whether fewer clear offers convert better.",
        ],
        common_failures=[
            "Competing head-to-head on bulk price discounts against retail/enterprise giants without a cost advantage.",
        ],
    ),
    "B4": _pb(
        sources=["first_principles", "efmd_scott_36ch", "entrepreneur_com_8pillars", "online_business_blueprint_19ch"],
        core_patterns=[
            "Lean Thinking & Stahel Product-to-Service: customers often buy the outcome/benefit rather than asset ownership (e.g. leasing/maintenance smoothens boom-bust cycles).",
            "Build smallest concierge MVP to verify payment/LOI behavioral proof before building costly infrastructure; iterate continuously using web analytics & referrer feedback.",
            "Extend product life systematically across Uses (new use cases), Users (new segments), and Usage frequency; refresh online catalogs steadily.",
        ],
        checklists=[
            "Define objective MVP pass/fail thresholds before showing prototypes.",
            "Capture exact customer wording on missing value and price resistance.",
        ],
        common_failures=[
            "Building 100% capacity/inventory before confirmed orders (unlike Dell make-to-order).",
        ],
    ),
    "B5": _pb(
        sources=["first_principles", "efmd_scott_36ch", "entrepreneur_com_8pillars", "online_business_blueprint_19ch"],
        core_patterns=[
            "Price is the ONLY marketing-mix element producing revenue; it signals perceived value.",
            "Model Contribution Margin (net of fulfillment, payment fees, shipping, support) and fully-loaded CAC rather than raw ad ROAS.",
            "Protect the Cash Conversion Cycle: match CAC Payback Period against supplier payment terms, check stock BEFORE payment capture, and beware card-fee floors (~2.9% + $0.30) on micropayments.",
        ],
        formulas=[
            {"name": "Gross Margin %", "expression": "(Revenue - COGS) / Revenue", "benchmark": "Must absorb overhead & CAC payback"},
            {"name": "LTV : CAC Ratio", "expression": "(Gross Margin Profit over Customer Lifespan) / Fully-Loaded CAC", "benchmark": ">= 3 : 1"},
            {"name": "CAC Payback (months)", "expression": "Fully-Loaded CAC / Monthly Gross Profit per Customer", "benchmark": "< 6 to 12 months"},
            {"name": "Storefront Plan Breakeven", "expression": "Monthly Fixed Platform Fee / Per-Item Commission Saved", "benchmark": "e.g., $39.99 / $0.99 = ~40 orders/month"},
        ],
        common_failures=[
            "Computing LTV on top-line revenue instead of gross margin.",
            "Slashing prices by 10% without realizing it can cut operating profit by up to 50%.",
            "Hiding product prices on separate sheets or auto-charging customers before verifying stock availability.",
        ],
    ),
    "B5.2": _pb(
        sources=["efmd_scott_36ch"],
        core_patterns=[
            "Price-setting approaches: Value Pricing (differentiate upward), Target Costing (work backward from buyer price), Cost-Plus (cost + markup incl. owner labor).",
            "18 Proven Pricing Mechanics: Breakdown/Installments, Seasonal, Pay-One vs Pay-as-You-Go, Bundling/Unbundling, Exclusivity, Discount, Captive (razor/blades), Psychological ($99), Promotional, Value-Added (13 for 12), Trials/Guarantees, Fixed-to-Variable, Differential (member tiers), Creative Variable, Price-Performance (value perception), Differing Segments, Product-Line Anchoring, Avoid Hidden-Cost surprises.",
        ],
        common_failures=[
            "Undercharging labor as a beginner — once delivered free or cheap, raising prices later is much harder.",
        ],
    ),
    "B5.3": _pb(
        sources=["entrepreneur_com_8pillars", "efmd_scott_36ch"],
        core_patterns=[
            "Unit economics verify whether growth creates wealth or multiplies cash burn per order.",
            "Include payment gateway fees, pick/pack/shipping, onboarding hours, and first-order discounts inside contribution margin.",
        ],
        formulas=[
            {"name": "Contribution Margin", "expression": "Price - Variable COGS - Payment/Fulfillment/Shipping Fees", "benchmark": "Positive on order 1 or paid back within < 6-12m"},
            {"name": "Burn Multiple (SaaS/Tech)", "expression": "Net Cash Burned / Net New ARR Added", "benchmark": "< 1.5x strong; > 2.5x inefficient"},
        ],
    ),
    "B6": _pb(
        sources=["first_principles", "efmd_scott_36ch", "entrepreneur_com_8pillars", "online_business_blueprint_19ch"],
        core_patterns=[
            "Separate personal and corporate liability via proper legal entity, dedicated banking, commercial credit, and airtight signed contracts ('Get it in writing!').",
            "Clear global trademarks & WIPO/UDRP domains BEFORE branding (the Web is borderless), register DBA/trade name, verify residential home-office zoning, and license all site images/copy (copyright is automatic).",
            "Prevent contractor (ZZP/1099) misclassification: day-to-day behavioral control + ongoing core duties require employee status (or EOR abroad).",
            "Secure PIIA IP assignments from all founders/contractors, separate home-business insurance (homeowners excludes business!), enforce your own published Privacy Policy + ISP anti-spam AUP, and run the 2-round Ethical Litmus Test.",
        ],
        checklists=[
            "Entity & bank account separation; written Partnership Agreement (never rely on unwritten 50/50 defaults).",
            "Run national/EU/USPTO trademark search + short hyphen-free domain clearance before printing/launching.",
            "Check GDPR/privacy policies as a visible consumer trust asset — and strictly obey every clause you publish.",
            "Verify GL, E&O/Professional, Cyber, Product, Vehicle, and D&O insurance.",
            "Apply 2-Round Ethics Check: Round 1 (Legality, Fairness, Self-Respect, Long-Term Impact) + Round 2 (Purpose, Perception, Consistency, Perspective, 'Would I explain this to my family/staff?').",
        ],
        common_failures=[
            "Operating commercial clients or receiving deliveries at home while relying on a personal homeowner policy.",
            "Hiring full-time controlled staff under contractor agreements or launching a brand without global trademark screening.",
        ],
    ),
    "B7": _pb(
        sources=["first_principles", "efmd_scott_36ch", "entrepreneur_com_8pillars", "online_business_blueprint_19ch"],
        core_patterns=[
            "Track cashflow daily/monthly — profitable firms go bankrupt waiting 60-90 days for receivables while payroll/suppliers demand cash.",
            "Carry-inventory businesses MUST use Accrual-basis accounting (not cash-basis); isolate non-taxable loans and owner capital injections from taxable sales revenue, and maintain an Asset & Depreciation log + quarterly tax reserves.",
            "Protect online payments: verify billing vs. shipping mismatches to prevent chargeback liability (merchants bear card-not-present fraud) and verify inventory BEFORE capturing payment.",
            "Build business credit early (Entity + Tax ID/EIN + Business Bank + Net-30 trade lines + D&B/bureau profile) and blend the 12 capital options wisely while doubling initial capital need estimates.",
        ],
        formulas=[
            {"name": "Break-Even Units", "expression": "Total Fixed Expenses / (Selling Price per Unit - Variable Cost per Unit)", "benchmark": "Stress-tested under Worst / Expected / Best scenarios"},
            {"name": "COGS", "expression": "All Inventory Purchase Costs - Ending Inventory Remaining", "benchmark": "Monitor shrinkage on every stock count"},
        ],
        checklists=[
            "Include owner salary, merchant/gateway fees, and hidden permits in Year 1-3 budget.",
            "Keep double-entry audit-proof receipts (IRC §6001 / EU retention), separate capital injections from sales, and verify home-office exclusive floor-% rules.",
        ],
        common_failures=[
            "First-year spending spree on luxury furniture/office instead of remanufactured/lean setup.",
            "Booking loans/owner deposits without tags (taxed as unreported income) or using cash-basis while holding inventory.",
        ],
    ),
    "B7.1": _pb(
        sources=["efmd_scott_36ch"],
        core_patterns=[
            "Full 16-line P&L and overhead budget always includes owner wage requirements, maintenance, audit/legal, insurance, bank charges, and depreciation.",
            "Always build 3 market capture scenarios (Worst / Expected / Best) across Years 1, 3, and 5 using visual charts over prose walls.",
        ],
        formulas=[
            {"name": "Break-Even Point (Units)", "expression": "Fixed Costs / (Price per Unit - Variable Cost per Unit)", "benchmark": "Validate weekly sales capacity matches break-even"},
        ],
    ),
    "B7.4": _pb(
        sources=["efmd_scott_36ch", "entrepreneur_com_8pillars"],
        core_patterns=[
            "Sequencing matters: trade credit, customer pre-orders, grants, and equipment loans dilute 0% equity.",
            "SBA (7a working capital / 504 fixed assets / Microloans) require solid personal credit, skin in the game, and realistic cash repayment.",
            "Seed/VC (SAFE/Convertible Notes/Priced Equity): scrub Term Sheets for valuation cap, liquidation preference, anti-dilution, board control, and founder vesting.",
        ],
        checklists=[
            "Pitch Deck 10 slides: Hook, Problem, Solution, TAM/SAM/SOM, Product, Traction, Competition, Business Model (CAC/LTV), Team, Ask.",
        ],
    ),
    "B8": _pb(
        sources=["first_principles", "efmd_scott_36ch", "entrepreneur_com_8pillars", "online_business_blueprint_19ch"],
        core_patterns=[
            "Marketing brings buyer and seller together (7 Ps + TOFU/MOFU/BOFU + 3-7 touchpoints); Selling closes the order.",
            "Pass the Online 20-Second Clarity Test above the fold (Who, Mission, Value for 'you', Why you), use scannable 1-2 sentence copy, display prices next to items, and place buyer keywords in crawlable HTML/titles/headings/alt text.",
            "Do NOT rely solely on passive social-media likes (Harvard study cited in EFMD: 80-87% fail to prove ROI without 2-way dialogue); build an owned opt-in email newsletter (zero spam, backed-up subscriber CSV) + intent SEO + multi-channel links.",
            "Service drives retention: 66% quit over poor service vs 20% product; reply personally in <24h, publish a hyperlinked FAQ/Fact Sheet, and aim for >=98% marketplace/seller reputation.",
        ],
        checklists=[
            "Apply 7 Naming Rules & 5 Ad Principles (1 message in <3s, proof numbers, test on 4-5 peers, clear CTA/tracking, spark curiosity).",
            "Verify 20-second homepage clarity, authentic Founder Bio ('deal with real people'), and 3-link product navigation.",
            "Verify CPM vs. CPC/CTR conversion ROI before paid campaigns, comply with giveaway start/end rules, and cap single-customer revenue below 10-15%.",
        ],
        common_failures=[
            "Talking past decision-makers, hiding prices, or continuing to pitch after the buyer says 'yes'.",
            "Sending unsolicited bulk email (AUP violation), burying text inside unindexable hero images, or over-concentrating in one key account.",
        ],
    ),
    "B8.3": _pb(
        sources=["efmd_scott_36ch", "entrepreneur_com_8pillars"],
        core_patterns=[
            "Connect to buyer motivation: moving toward reward vs moving away from fear/loss.",
            "15-Minute Consultative Call Discipline: open cleanly, 30s core benefit, listen & diagnose needs, show samples AFTER fit check.",
            "Track 9 Buying Signals (specific delivery/price/guarantee questions, sample/reference requests) and close via non-yes/no option questions.",
        ],
        checklists=[
            "Never argue or bad-mouth competitors; handle difficult/unclosed prospects for follow-up.",
            "Respond to inbound leads fast — slow follow-up kills conversion.",
        ],
    ),
    "B9": _pb(
        sources=["first_principles", "efmd_scott_36ch", "entrepreneur_com_8pillars", "online_business_blueprint_19ch"],
        core_patterns=[
            "Document end-to-end Value Streams (SOPs) before scaling headcount; eliminate waste (Lean / Deming preventive quality).",
            "Use Garvin's 8 Quality Dimensions (Performance, Features, Reliability, Conformance, Durability, Serviceability, Aesthetics, Perceived Quality) + 4-step benchmarking.",
            "Digital Ops & Hosting Discipline: avoid 2-3 year hosting/SaaS lock-ins early, apply 'Stop, Look, Adjust' on SaaS/ASP SLAs (watch hidden setup/backup fees), automate off-site backups, run uptime monitors, vet remote freelancers with 3+ references, and enforce TLS + patching + MFA.",
            "Fulfillment & Catalog Discipline: set explicit inventory reorder points, publish fair tiered shipping + written 30-day returns, and move >20 SKUs onto a dynamic database catalog.",
        ],
        common_failures=[
            "Signing 3-5 year leases, multi-year hosting lock-ins, or large supplier MOQs without sample/site/SLA inspection.",
            "Running online stores on home hardware without off-site backups or letting slow checkouts drive ~48% cart abandonment.",
        ],
    ),
    "B9.3": _pb(
        sources=["efmd_scott_36ch", "entrepreneur_com_8pillars"],
        core_patterns=[
            "10-Step Supplier Selection: exact spec, MOQ alignment, directory/NAICS/CPA search, 14 qualification questions, prototype sample, credit check (D&B/bank), terms negotiation, written contract.",
            "Pay reliable suppliers on time to earn trade credit; control inventory shrinkage (theft, damage, poor counting).",
            "Overseas Sourcing Guardrails: verify quality/warranties, return shipping cost, transit inventory cost, FX volatility, customs/embassy checks, IP theft risk.",
        ],
    ),
    "B9.5": _pb(
        sources=["efmd_scott_36ch"],
        core_patterns=[
            "Location must maximize visibility/access and minimize buyer decision friction.",
            "Inspect prospective sites on weekdays, weekends, AND nights for 'dead zones', foot/auto flow, neighboring repellents, and city council roadworks.",
        ],
        checklists=[
            "Independent building, electrical, load, and fire inspection BEFORE signing (avoid unexpected rewiring/fire-code capital shocks).",
            "Commercial Lease Review: beware percentage-of-sales rent hikes, verify renewal options, turn-key vs bare shell capex, and broad permitted-use clause; review with neutral attorney.",
        ],
    ),
    "B10": _pb(
        sources=["first_principles", "efmd_scott_36ch", "entrepreneur_com_8pillars", "online_business_blueprint_19ch"],
        core_patterns=[
            "Growth is not simple multiplication — 5-person habits break at 30-50 staff; remove the founder as single bottleneck.",
            "Management Choice: serve external/internal customers (MBWA, empowerment, behavioral trigger-action-payoff) vs serving ego/insecurity/incompetence.",
            "Prevent Overtrading (EFMD #13: too many orders without fulfillment capacity or working capital kills growing firms) and scale >20 SKUs onto database-driven catalogs with automated uptime alerts.",
        ],
        formulas=[
            {"name": "SDE (Main-Street Exit <$5M)", "expression": "Net Profit + Interest + Taxes + Depreciation/Amort + Owner Comp + Add-Backs", "benchmark": "Typical 1.5x - 4.0x SDE"},
            {"name": "EBITDA (Managed Scale $5M+)", "expression": "Operating Profit + D&A (normalized at market mgmt salaries)", "benchmark": "Typical 3.0x - 7.0x+ EBITDA; boosted by recurring revenue & owner independence"},
        ],
    ),
    "B10.2": _pb(
        sources=["efmd_scott_36ch", "entrepreneur_com_8pillars"],
        core_patterns=[
            "Hire for work hunger and complementary skills (never hire clones); background-check claims and start with clear written rules + 6-method training.",
            "12-Step Delegation ('Delegate, don't abdicate'): assign outcomes, define boundaries, insist staff bring proposed solutions, verify via feedback.",
            "Crisis Reclaim Trap: when pulling decisions back in a crisis, ALWAYS state an explicit exit date/metric for handing authority back.",
        ],
        checklists=[
            "Rotate holidays/cross-train staff and split financial duties to prevent internal theft/single-point fragility.",
        ],
    ),
    "B10.4": _pb(
        sources=["efmd_scott_36ch", "entrepreneur_com_8pillars", "online_business_blueprint_19ch"],
        core_patterns=[
            "Circular Sustainability: define waste as <100% value from purchases/investments; smaller reuse/repair loops create higher local margin and EU compliance readiness (WEEE/RoHS/REACH).",
            "International Expansion & Cross-Border Trade: strip idioms & human-proofread translations, verify export controls/denied-party sanctions (>$100k fine risk), classify HS/CPA codes, prepare Proforma & Commercial Invoices + Certificate of Origin, agree Incoterms (EXW/FOB/CFR/CPT), insure express transit, and use upfront home-currency or Escrow payment.",
            "Exit Planning starts 12-36 months early: clean 3-year financials, recurring revenue, <15% single-client cap, Virtual Data Room, and owner-independent SOPs.",
        ],
    ),
}


# ---------------------------------------------------------------------------
# DETERMINISTIC FAILURE-PREVENTION PATTERN SCANNER
# (EFMD 13 Failure Reasons + Entrepreneur.com Operational Anti-Patterns)
# ---------------------------------------------------------------------------
FAILURE_PATTERN_RULES: Tuple[Dict[str, Any], ...] = (
    {
        "id": "FP_INSUFFICIENT_PLANNING",
        "severity": "warning",
        "node_id": "B0.1",
        "title_nl": "Onvoldoende vooronderzoek vóór commitment (EFMD #1)",
        "title_en": "Inadequate Planning Before Commitment (EFMD #1)",
        "trigger_key": "unassessed_business_core_ratio_high",
        "advice_nl": "Laat slechte ideeën liever op papier sneuvelen dan op straat: breng probleem, doelgroep, kosten en concurrentie eerst helder in kaart.",
        "advice_en": "Let weak ideas fail on paper rather than in the street: map problem, customer, costs, and rivals first.",
    },
    {
        "id": "FP_PROFIT_VS_CASHFLOW",
        "severity": "high",
        "node_id": "B5.4",
        "title_nl": "Winst ≠ Cashflow — liquiditeitsrisico (EFMD #3)",
        "title_en": "Profit Confused With Cash Flow Risk (EFMD #3)",
        "trigger_key": "short_runway_or_unverified_cash",
        "advice_nl": "Winstgevende bedrijven gaan failliet door openstaande facturen (30-90 dgn) of voorraad. Stuur maandelijks op echte kasstroom, vooruitbetaling en korte betaaltermijnen.",
        "advice_en": "Profitable businesses fail waiting on Net-60/90 receivables. Manage monthly cash, ask deposits, and check buyer credit.",
    },
    {
        "id": "FP_OVERCONFIDENCE_NO_EVIDENCE",
        "severity": "high",
        "node_id": "B1.4",
        "title_nl": "Hoge overtuiging zonder direct klantbewijs (EFMD & Matrix)",
        "title_en": "Overconfidence With Zero Direct Evidence",
        "trigger_key": "high_confidence_zero_direct_evidence",
        "advice_nl": "79% van sterke ideeën komt uit de markt. Vervang aannames door echte klantgesprekken (inclusief tegenspraak) voordat je bouwt of geld uitgeeft.",
        "advice_en": "79% of winning insights come from outside the founder. Log direct customer interviews including objections before building.",
    },
    {
        "id": "FP_HIGH_CAPEX_LOW_RUNWAY",
        "severity": "critical",
        "node_id": "F2.2",
        "title_nl": "Zware vaste lasten / CapEx bij korte persoonlijke buffer (EFMD #9)",
        "title_en": "High Fixed Commitments on Short Runway (EFMD #9)",
        "trigger_key": "low_runway_high_capital_route",
        "advice_nl": "Start kleiner (parttime/concierge/lease i.p.v. kopen). Bescherm minimaal 3-6 maanden persoonlijke buffer en bouw eerst aanbetalingen of omzet op.",
        "advice_en": "Start smaller (concierge/lease/part-time). Protect 3-6+ months liquid buffer before irreversible debt or CapEx.",
    },
    {
        "id": "FP_EMPLOYER_IP_BOUNDARY",
        "severity": "high",
        "node_id": "F1.1",
        "title_nl": "Ongetoetste werkgevers- of IP-grens",
        "title_en": "Unverified Employer / IP Ownership Boundary",
        "trigger_key": "employment_legal_watch",
        "advice_nl": "Controleer nevenwerkzaamheden-, concurrentie- en relatiebedingen en bouw nooit op werkgeversapparatuur/-tijd.",
        "advice_en": "Audit employment contracts for non-compete/IP clauses and isolate founder hardware, hours, and accounts.",
    },
    {
        "id": "FP_COFOUNDER_GOVERNANCE_GAP",
        "severity": "high",
        "node_id": "F6.4",
        "title_nl": "Team / co-founders zonder schriftelijke governance-triade",
        "title_en": "Co-Founders Operating Without Vesting / IP / Deadlock Terms",
        "trigger_key": "team_without_governance",
        "advice_nl": "Leg rolverdeling, 4j/1j vesting cliff, PIIA IP-overdracht en deadlock-regels vast vóór waardecreatie of klantcontracten.",
        "advice_en": "Execute Co-Founder Agreement with 4y/1y vesting cliff, PIIA IP assignment, and deadlock breaker before scaling.",
    },
    {
        "id": "FP_ACQUISITION_DD_REQUIRED",
        "severity": "high",
        "node_id": "B0.3",
        "title_nl": "Bedrijfsovername vraagt volledige 15-punts due diligence",
        "title_en": "Existing Business Acquisition Requires 15-Point Due Diligence",
        "trigger_key": "entry_buy_existing",
        "advice_nl": "Achterhaal de échte verkoopreden, laat inventaris/voorraad/klantenbehoud door een onafhankelijke adviseur en accountant toetsen en leg overdrachtsbegeleiding vast.",
        "advice_en": "Verify real reason for sale, independent valuation, debt/litigation, customer retention, and written seller handover support.",
    },
    {
        "id": "FP_FRANCHISE_FDD_REQUIRED",
        "severity": "high",
        "node_id": "B6.3",
        "title_nl": "Franchise vereist 23-items FDD-toets & validatie met franchisenemers",
        "title_en": "Franchise Entry Requires 23-Item FDD & Franchisee Validation",
        "trigger_key": "entry_franchise",
        "advice_nl": "Neem minimaal 14 dagen voor FDD-beoordeling met een gespecialiseerde franchise-advocaat, controleer Item 19/20/21 en bel zelf 5-10 huidige én oud-franchisenemers.",
        "advice_en": "Respect 14-day FDD review, inspect Item 19/20/21 with specialist counsel, and interview 5-10 current & former franchisees.",
    },
    {
        "id": "FP_DISCOUNT_PROFIT_TRAP",
        "severity": "medium",
        "node_id": "B5.2",
        "title_nl": "Risico op onderprijzen & margerosie door korting (EFMD #10)",
        "title_en": "Undercharging & Discount Margin Erosion Trap (EFMD #10)",
        "trigger_key": "business_model_pricing_weak",
        "advice_nl": "Een prijsverlaging van 10% kan 50% van de winst kosten. Reken eigen uren mee, verhoog gepercipieerde waarde en bied termijnen/bundels i.p.v. kale korting.",
        "advice_en": "A 10% price cut can wipe out 50% of profit. Include founder labor, anchor on value, and offer bundles/installments instead of discounts.",
    },
    {
        "id": "FP_SOCIAL_ONLY_ILLUSION",
        "severity": "medium",
        "node_id": "B8.2",
        "title_nl": "Alleen leunen op passieve social media zonder salesdialoog (EFMD #8)",
        "title_en": "Passive Social-Media-Only Marketing Trap (EFMD #8)",
        "trigger_key": "weak_sales_channel_signal",
        "advice_nl": "Likes leveren zelden betalende klanten op zonder directe salesgesprekken en eigen e-maillijst. Combineer 7 P's, directe outreach en heldere 15-min opvolging.",
        "advice_en": "Likes rarely convert without direct customer dialogue and owned email/SEO channels. Track conversion and ask directly for orders.",
    },
    {
        "id": "FP_GOING_IT_ALONE",
        "severity": "medium",
        "node_id": "F6.2",
        "title_nl": "Risico van te veel alleen doen zonder klankbord (EFMD #12)",
        "title_en": "Founder Isolation / Going It Alone Risk (EFMD #12)",
        "trigger_key": "low_network_mentorship",
        "advice_nl": "Zoek minstens twee eerlijke klankborden (mentor, branchegenoot, KvK/SCORE) om blinde vlekken en tunnelvisie vroeg te breken.",
        "advice_en": "Connect with experienced peers or mentors to challenge blind spots and prevent isolation.",
    },
    {
        "id": "FP_BURNOUT_OVERLOAD_PACE",
        "severity": "high",
        "node_id": "F4.1",
        "title_nl": "Overbelasting & gebrek aan bufferruimte in agenda (80%-regel)",
        "title_en": "Founder Overload & Missing 80%-Capacity Buffer",
        "trigger_key": "overload_or_low_health_energy",
        "advice_nl": "Verlaag tijdelijk het werk-in-uitvoering, blokkeer herstelmomenten en herstel ~20% speling zodat besliskwaliteit en gezondheid intact blijven.",
        "advice_en": "Trim active WIP, restore ~20% schedule slack, and protect recovery before fatigue degrades judgment.",
    },
    {
        "id": "FP_LIMITED_HOURS_OVERREACH",
        "severity": "medium",
        "node_id": "F5.1",
        "title_nl": "Brede ambities botsen met beperkte weekuren",
        "title_en": "Broad Venture Scope Exceeds Weekly Hours",
        "trigger_key": "low_time_capacity",
        "advice_nl": "Focus met <10 u/wk rigoureus op één doelgroep, één aanbod en één verkoopkanaal; stel secundaire lijnen bewust uit.",
        "advice_en": "Under 10 hrs/wk, narrow rigorously to one beachhead customer, one offer, and one acquisition channel.",
    },
    {
        "id": "FP_CONCENTRATION_OR_RETENTION",
        "severity": "medium",
        "node_id": "B8.4",
        "title_nl": "Klantconcentratie & retentie bewaken (max 15% per klant)",
        "title_en": "Customer Concentration & Retention Guardrail",
        "trigger_key": "prototype_or_operating_stage",
        "advice_nl": "Voorkom dat één klant >15% van de omzet vormt; 66% van klanten vertrekt door servicefouten, niet door het product zelf.",
        "advice_en": "Keep any single buyer under 10-15% of revenue and track service follow-up closely (66% leave over poor service).",
    },
    {
        "id": "FP_LEASE_LOCATION_TRAP",
        "severity": "high",
        "node_id": "B9.5",
        "title_nl": "Locatie- & huurcontract-controle vereist vóór tekenen",
        "title_en": "Physical Site & Commercial Lease Trap Warning",
        "trigger_key": "physical_location_unverified",
        "advice_nl": "Check locatie op meerdere dagen/avonden, toets bestemmingsplan & wegwerkzaamheden bij gemeente en laat omzethuur/bouwkeuring door specialist lezen.",
        "advice_en": "Audit footfall day & night, check municipal roadworks/zoning, and verify electrical/fire codes plus lease renewal/percentage clauses.",
    },
    {
        "id": "FP_HOME_INSURANCE_EXCLUSION",
        "severity": "medium",
        "node_id": "B6.5",
        "title_nl": "Woonhuis-/inboedelverzekering dekt zakelijke schade thuis meestal NIET",
        "title_en": "Homeowner Insurance Typically Excludes Home-Based Business",
        "trigger_key": "early_stage_uninsured_operations",
        "advice_nl": "Controleer aansprakelijkheid (AVB/beroeps/product/cyber) en bestelauto-dekking voordat klanten thuis of op locatie komen.",
        "advice_en": "Verify commercial GL, E&O, cyber, and business vehicle coverage before live client operations.",
    },
    {
        "id": "FP_CONTRACTOR_MISCLASSIFICATION",
        "severity": "high",
        "node_id": "B6.2",
        "title_nl": "Risico schijnzelfstandigheid bij vaste werksturing (ZZP / 1099)",
        "title_en": "Worker Misclassification Risk (Contractor vs. Employee)",
        "trigger_key": "team_venture_active",
        "advice_nl": "Niet de contracttitel maar het feitelijk gezag en de vaste inbedding bepalen of iemand werknemer is. Gebruik bij buitenland lokaal recht of een EOR.",
        "advice_en": "Behavioral control and ongoing core duties determine employee status regardless of label; use local entity or EOR cross-border.",
    },
    {
        "id": "FP_OVERTRADING_GROWTH",
        "severity": "medium",
        "node_id": "B10.4",
        "title_nl": "Te snel groeien zonder capaciteit of werkkapitaal (EFMD #13)",
        "title_en": "Overtrading / Growing Too Fast Risk (EFMD #13)",
        "trigger_key": "scaling_stage_active",
        "advice_nl": "Meer orders dan je levercapaciteit en kasbuffer aankunnen leidt tot kwaliteitsverlies en liquiditeitsklem. Plan opschalingsbuffers vooraf.",
        "advice_en": "Accepting more orders than fulfillment and working capital support causes quality collapse and cash crunch; plan capacity first.",
    },
    {
        "id": "FP_ONLINE_NO_20SEC_CLARITY",
        "severity": "medium",
        "node_id": "B8.1",
        "title_nl": "Website faalt mogelijk 20-Seconden Helderheidstest",
        "title_en": "Online Storefront Lacks Verified 20-Second Clarity Test",
        "trigger_key": "online_site_clarity_unverified",
        "advice_nl": "Laat 3+ buitenstaanders in 20 seconden boven de vouw navertellen wie je bent, wat het oplevert en waarom jij — toon prijzen en authentiek oprichtersverhaal direct.",
        "advice_en": "Test above-the-fold clarity with 3+ outside testers (<20s to explain who you are, value for 'you', and why choose you) with visible prices.",
    },
    {
        "id": "FP_ONLINE_HOSTING_LOCKIN_OR_NO_BACKUP",
        "severity": "high",
        "node_id": "B9.4",
        "title_nl": "Online infrastructuur zonder geverifieerde SLA & off-site back-up",
        "title_en": "Unverified Hosting / SaaS SLA Terms & Missing Off-Site Backups",
        "trigger_key": "online_infra_backup_unverified",
        "advice_nl": "Vermijd 2-3 jaar hosting-/SaaS-lock-ins in het begin, eis schriftelijke SLA zonder verborgen herstelkosten en test automatische off-site back-ups.",
        "advice_en": "Avoid multi-year hosting/SaaS lock-ins early, audit SLA/backup fees ('Stop, Look, Adjust'), and verify automated off-site backups.",
    },
    {
        "id": "FP_ONLINE_PAYMENT_FRAUD_BACKORDER",
        "severity": "high",
        "node_id": "B7.2",
        "title_nl": "Online betaal-chargeback & voorraadincasso-risico",
        "title_en": "Online Payment Fraud & Pre-Stock Chargeback Exposure",
        "trigger_key": "online_payment_fraud_guard_unverified",
        "advice_nl": "Als webhandelaar draag je chargeback-aansprakelijkheid: verifieer afwijkende factuur-/afleveradressen én check voorraad ALTIJD vóór definitieve afschrijving.",
        "advice_en": "Merchants bear card-not-present fraud losses: enforce billing vs. shipping checks and verify inventory availability BEFORE capturing payment.",
    },
    {
        "id": "FP_ONLINE_INVENTORY_CASH_ACCOUNTING",
        "severity": "high",
        "node_id": "B7.2",
        "title_nl": "Voorraadmodel vereist Accrual-boekhouding & gescheiden leningen",
        "title_en": "Inventory E-Commerce Requires Accrual Accounting & Loan Separation",
        "trigger_key": "online_inventory_accounting_risk",
        "advice_nl": "Boek bij voorraad verplicht op factuur-/accrualbasis en scheid eigen stortingen/leningen strikt van belaste verkopen en activaregisters.",
        "advice_en": "Carry-inventory stores must use Accrual-basis accounting (not cash-basis) and separate non-taxable loans/capital deposits from taxable sales.",
    },
    {
        "id": "FP_ONLINE_TRADEMARK_COPYRIGHT_EXPOSURE",
        "severity": "high",
        "node_id": "B6.4",
        "title_nl": "Merknaam-/domeintoets & beeldlicenties niet geverifieerd",
        "title_en": "Online Brand Trademark, Domain & Media Copyright Unchecked",
        "trigger_key": "online_ip_clearance_unverified",
        "advice_nl": "Check nationale en internationale merkenregisters vóór merkuitgaven (WIPO/UDRP-risico) en gebruik alleen beelden/teksten met aantoonbare licentie.",
        "advice_en": "Run global trademark/domain clearance before branding (avoid UDRP disputes) and verify explicit licenses for every site image and copy asset.",
    },
    {
        "id": "FP_ONLINE_SPAM_AUP_VIOLATION",
        "severity": "medium",
        "node_id": "B8.2",
        "title_nl": "Nieuwsbrief zonder strikte opt-in, afmeldlink & lijst-back-up",
        "title_en": "Email List Lacks Verified Opt-In Anti-Spam & Backup Safeguards",
        "trigger_key": "online_email_spam_risk",
        "advice_nl": "Stuur alleen opt-in e-mails met duidelijke afmelding (anders AUP-blokkade door host/ISP) en maak maandelijks een off-site back-up van je abonneelijst.",
        "advice_en": "Enforce strict opt-in + one-click unsubscribe to avoid ISP Acceptable Use shutdowns, and back up your subscriber list off-site regularly.",
    },
    {
        "id": "FP_ONLINE_WRITTEN_AGREEMENTS_MISSING",
        "severity": "high",
        "node_id": "B6.2",
        "title_nl": "Online partners/freelancers zonder getekende spec & IP-contract",
        "title_en": "Missing Written Partner, Supplier & Freelancer IP Agreements",
        "trigger_key": "online_written_contracts_missing",
        "advice_nl": "Leg partnerverdeling, leveranciersvoorwaarden en webdesign-/code-eigendom altijd getekend vast op papier ('Get it in writing!') — niet alleen via e-mail.",
        "advice_en": "Put partner splits, supplier terms, and contractor scope + IP/domain assignment into signed written contracts rather than informal emails.",
    },
    {
        "id": "FP_ONLINE_CROSS_BORDER_COMPLIANCE",
        "severity": "medium",
        "node_id": "B10.4",
        "title_nl": "Internationale groei zonder export-, Incoterms- & escrow-check",
        "title_en": "Cross-Border Scaling Lacks Export, Incoterms & Escrow Controls",
        "trigger_key": "online_cross_border_unverified",
        "advice_nl": "Check exportcontroles/sanctielijsten (hoge boeterisico's), spreek Incoterms (EXW/FOB/CFR/CPT) en douanedocumenten af, en gebruik voorafbetaling of escrow.",
        "advice_en": "Verify export controls/sanctions, define Incoterms (EXW/FOB/CFR/CPT) + Commercial Invoices, insure transit, and protect cross-border payment via escrow.",
    },
    {
        "id": "FP_ONLINE_PRE_STRATEGY_HOSTING_SPEND",
        "severity": "medium",
        "node_id": "B9.4",
        "title_nl": "Hosting of software-stack inkopen vóór strategie & 12-punts audit",
        "title_en": "Buying Hosting / Tech Stack Before Strategy & 12-Point Audit",
        "trigger_key": "online_hosting_before_strategy",
        "advice_nl": "Sluit geen jaarhosting af voordat je de 4 oprichtersvragen, 4-laags stack en bandbreedte-budget (paginagrootte x bezoeken) hebt bepaald.",
        "advice_en": "Never prepay hosting before locking your 4 plan anchors, 4-layer application stack, and monthly bandwidth budget (payload x visits).",
    },
    {
        "id": "FP_ONLINE_UNPATCHED_OR_SINGLE_AGGREGATOR",
        "severity": "high",
        "node_id": "B9.4",
        "title_nl": "Enkelvoudig betaalpunt of onvoldoende fysieke/cyber-bescherming",
        "title_en": "Unpatched Device / Physical Theft Risk or Single Payment Aggregator",
        "trigger_key": "online_security_or_payment_spof",
        "advice_nl": "Automatische updates (ongedichte pc's worden binnen ~16 min gescand!), 4-laags fysieke beveiliging en minimaal één back-up betaalrail beschermen tegen plotselinge uitval.",
        "advice_en": "Enforce auto-patching (unpatched machines are probed in ~16 min), 4-layer physical theft defense, and a secondary payment rail against sudden aggregator freezes.",
    },
    {
        "id": "FP_ONLINE_BINDING_POLICY_OR_CONTEST_VIOLATION",
        "severity": "high",
        "node_id": "B6.3",
        "title_nl": "Juridisch bindend site-beleid, winactie-einddatum of AUP-risico",
        "title_en": "Binding Site Policy, Contest Deadline or Dual-AUP Compliance Risk",
        "trigger_key": "online_policy_or_contest_risk",
        "advice_nl": "Geposte Privacy/Voorwaarden binden juridisch tegen je; verschuif winactie-einddatums nooit en volg zowel je Webhost- als ISP-AUP strikt.",
        "advice_en": "Published policies are legally enforceable against you; never alter live giveaway end dates, avoid filter-tripping profanity, and obey both Host and ISP AUPs.",
    },
    {
        "id": "FP_ONLINE_DMCA_FAIR_USE_TRAP",
        "severity": "medium",
        "node_id": "B6.4",
        "title_nl": "Onderschatte DMCA-takedown, 'gratis' clipart-licentie of gemiste $150k bescherming",
        "title_en": "Fair Use Misconception, Clip-Art License Trap or Missed Copyright Protection",
        "trigger_key": "online_fair_use_copyright_risk",
        "advice_nl": "Gok nooit op Fair Use bij artikelen/afbeeldingen (ook niet bij gratis iconen); vraag schriftelijke toestemming en registreer sleutelwerk voor tot $150k wettelijke bescherming.",
        "advice_en": "Never gamble on Fair Use or 'free' clip-art without checking commercial rights; ask permission in writing and register original works ($150k statutory damages).",
    },
    {
        "id": "FP_ONLINE_TAX_RECORDS_OR_NEXUS_GAP",
        "severity": "high",
        "node_id": "B7.2",
        "title_nl": "Ontbrekende 4-veldige belastingregisters, 30d bonnetjes-notitie of BTW-nexus",
        "title_en": "Missing 4 Field-Level Accounting Schemas, Receipt Notes or Tax Nexus",
        "trigger_key": "online_tax_ledger_gap",
        "advice_nl": "Leg de 4 wettelijke registers vast (Income 5 velden, Asset 5 velden + <50% regel, Expense Part II/V binnen 30d geannoteerd, ZZP-facturen) + btw op verzending & kwartaalbelasting.",
        "advice_en": "Maintain all 4 IRC/statutory schemas (annotate receipts inside 30 days, enforce <50% computer depreciation rule), track shipping taxability/nexus, and remit quarterly taxes.",
    },
    {
        "id": "FP_ONLINE_PREMATURE_LIVE_CHAT_OR_UNMODERATED_UGC",
        "severity": "medium",
        "node_id": "B8.4",
        "title_nl": "Ongemodereerde klantreacties of voortijdige lege Live Chat",
        "title_en": "Unmoderated User Comments (Libel Risk) or Premature Live Chat",
        "trigger_key": "online_community_moderation_risk",
        "advice_nl": "Zet altijd vooraf-moderatie aan tegen lasterlijke reviews en voeg geen live chatroom toe voordat je honderden actieve fans hebt.",
        "advice_en": "Always pre-moderate user comments/reviews against libel before publishing, and wait for substantial active repeat traffic before adding live chat.",
    },
)


def get_node_playbook(node_id: str) -> Optional[Dict[str, Any]]:
    """Return structured playbook for an exact node id, or inherit parent layer playbook."""
    if node_id in NODE_PLAYBOOKS:
        return {"node_id": node_id, "inherited_from": None, **NODE_PLAYBOOKS[node_id]}
    parent_id = node_id.split(".", 1)[0] if "." in node_id else None
    if parent_id and parent_id in NODE_PLAYBOOKS:
        return {"node_id": node_id, "inherited_from": parent_id, **NODE_PLAYBOOKS[parent_id]}
    return None


def get_knowledge_stats() -> Dict[str, Any]:
    """Return inventory statistics for UI badges and observability."""
    return {
        "sources_count": len(KNOWLEDGE_SOURCES),
        "sources": [s["id"] for s in KNOWLEDGE_SOURCES],
        "playbooks_count": len(NODE_PLAYBOOKS),
        "failure_rules_count": len(FAILURE_PATTERN_RULES),
    }


def evaluate_failure_patterns(signals: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Deterministically evaluate active failure-prevention warnings from observed signals."""
    triggered: List[Dict[str, Any]] = []
    for rule in FAILURE_PATTERN_RULES:
        if signals.get(rule["trigger_key"]):
            triggered.append(dict(rule))
    severity_rank = {"critical": 0, "high": 1, "medium": 2, "warning": 2, "low": 3}
    triggered.sort(key=lambda item: severity_rank.get(item.get("severity", "medium"), 9))
    return triggered
