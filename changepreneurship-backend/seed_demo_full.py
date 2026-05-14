#!/usr/bin/env python3
"""
Seed a full 100% completed demo user directly inside the backend container.
Credentials: demo_full / DemoFull2024!

Idempotent: if the user already exists, it is dropped and re-created.
"""
import sys, os, json
sys.path.insert(0, '/app')

os.environ.setdefault('FLASK_ENV', 'production')
os.environ.setdefault('DATABASE_URL', os.getenv('DATABASE_URL', ''))

from datetime import datetime
from src.main import app
from src.models.assessment import db, Assessment, AssessmentResponse, User, UserSession
from src.models.founder_profile import FounderReadinessProfile, PhaseGate
from src.models.market_research import MarketContext, CompetitorEntry
from src.models.ecosystem import EvidenceLedgerEntry
from src.models.business_pillars import BusinessPillarsBlueprint
from src.models.concept_testing import ConceptTestResult
from src.models.business_development import VentureEnvironment
from src.models.prototype_testing import PrototypeTestResult
from src.models.venture_record import VentureRecord
from src.models.user_action import UserAction
from werkzeug.security import generate_password_hash

USERNAME = 'demo_full'
PASSWORD = 'DemoFull2024!'
EMAIL    = 'demo_full@changepreneurship.test'

# ── Phase definitions & realistic answers ────────────────────────────────────
# NOTE: section_id and question_id values MUST match exactly what each UI
# assessment component expects (see src/components/assessment/*.jsx).
PHASES = [
    {
        'id': 'self_discovery', 'name': 'Self Discovery', 'order': 1,
        'questions': [
            # section: motivation (3 questions)
            ('primary-motivation', 'motivation', 'solve-problems',  'multiple-choice'),
            ('success-vision',     'motivation',
             'A profitable SaaS company serving 10,000 SMBs globally, with a strong team, '
             'recurring revenue, and genuine impact on how small businesses operate.',
             'textarea'),
            ('risk-tolerance',     'motivation', '8', 'scale'),
            # section: life-impact (1 question — multiple-scale, areas keyed by label string)
            ('life-satisfaction', 'life-impact',
             json.dumps({"Health": 8, "Money": 7, "Family": 9, "Friends": 8,
                         "Career": 7, "Growth": 9, "Recreation": 6, "Environment": 8}),
             'multiple-scale'),
            # section: values (1 question — ranking, options keyed by value strings)
            ('top-values', 'values',
             json.dumps(["financial-success", "personal-freedom", "making-difference",
                         "learning", "security", "family-time", "adventure", "recognition"]),
             'ranking'),
            # section: vision (1 question)
            ('ten-year-vision', 'vision',
             'Build a globally recognized platform helping 100,000+ small businesses '
             'thrive through AI. A team of 150 people sharing ownership and purpose. '
             'Working remotely, financially free, with time for family and health.',
             'textarea'),
            # section: confidence (1 question)
            ('vision-confidence', 'confidence', '9', 'scale'),
        ]
    },
    {
        'id': 'idea_discovery', 'name': 'Idea Discovery', 'order': 2,
        'questions': [
            # section: core-alignment
            ('passion-work-matrix', 'core-alignment',
             json.dumps({
                 "creative-work":    {"passion": 3, "skill": 4, "potential": 4},
                 "analytical-work":  {"passion": 4, "skill": 5, "potential": 5},
                 "technical-work":   {"passion": 4, "skill": 5, "potential": 5},
                 "people-work":      {"passion": 3, "skill": 4, "potential": 4},
                 "operational-work": {"passion": 3, "skill": 4, "potential": 3},
             }),
             'matrix'),
            ('cause-alignment', 'core-alignment',
             json.dumps(["technology-innovation", "economic-empowerment", "education",
                         "personal-development", "community-building",
                         "healthcare", "environmental", "social-justice"]),
             'ranking'),
            # section: skills-assessment
            ('current-skills', 'skills-assessment',
             json.dumps({
                 "leadership":           {"current": 4, "importance": 5, "willingness": 4},
                 "sales-marketing":      {"current": 3, "importance": 5, "willingness": 4},
                 "financial-management": {"current": 3, "importance": 4, "willingness": 4},
                 "product-development":  {"current": 5, "importance": 5, "willingness": 5},
                 "operations":           {"current": 4, "importance": 4, "willingness": 3},
                 "strategic-thinking":   {"current": 5, "importance": 5, "willingness": 5},
                 "communication":        {"current": 4, "importance": 5, "willingness": 4},
                 "problem-solving":      {"current": 5, "importance": 5, "willingness": 5},
             }),
             'matrix'),
            # section: problem-identification
            ('problem-experiences', 'problem-identification',
             'Spent 6 years working in SMB operations. Daily pain: juggling 6+ separate tools, '
             'manual data re-entry between systems, missed customer follow-ups, no consolidated '
             'view of business health. Lost revenue due to poor CRM/scheduling coordination.',
             'textarea'),
            ('problem-observation', 'problem-identification',
             'Every SMB owner I interviewed mentioned the same 3 problems within the first '
             '2 minutes: tool overload, manual admin consuming 10+ hours per week, and no '
             'single source of truth for their business data.',
             'textarea'),
            # section: market-promise
            ('value-proposition', 'market-promise',
             'An AI-powered all-in-one platform that replaces 5 separate tools with one unified '
             'workspace — purpose-built for service SMBs. Industry-specific AI automations out '
             'of the box, no technical setup required.',
             'textarea'),
            ('target-customer', 'market-promise',
             'Owner-operated service businesses with 5–50 employees: retail, hospitality, '
             'professional services, trades, and health & beauty. Digitally aware but '
             'non-technical, time-poor, frustrated with fragmented tooling.',
             'textarea'),
            # section: opportunity-scoring
            ('opportunity-criteria', 'opportunity-scoring', '8', 'scale'),
        ]
    },
    {
        'id': 'market_research', 'name': 'Market Research', 'order': 3,
        'questions': [
            # section: competitive-analysis
            ('competitor-identification', 'competitive-analysis',
             json.dumps([
                 {"title": "HubSpot",
                  "description": "Enterprise CRM & marketing platform. Strong brand and ecosystem. "
                                 "Expensive (800+/mo for SMBs), complex onboarding, not industry-specific."},
                 {"title": "Zoho",
                  "description": "Broad suite of 50+ apps. Good pricing. Poor UX, no cohesive AI "
                                 "workflow, steep learning curve for non-technical users."},
                 {"title": "Monday.com",
                  "description": "Visual project management. Excellent UX. Project-only focus — "
                                 "no CRM, billing, or industry-specific automations."},
                 {"title": "Notion",
                  "description": "All-in-one workspace. Highly flexible. No automation engine, "
                                 "no vertical focus, requires heavy customisation."},
                 {"title": "Pipedrive",
                  "description": "Sales-focused CRM. Clean UX, strong pipeline. Limited to "
                                 "sales — no operations, scheduling, or billing."},
             ]),
             'competitor-analysis'),
            ('competitive-advantage', 'competitive-analysis',
             'Deep vertical focus combined with AI automation out-of-the-box for sub-50 employee '
             'businesses at under 100/month. No competitor offers industry-specific workflows for '
             'this segment at this price point. Proprietary SMB dataset enables AI features '
             'competitors cannot replicate quickly.',
             'textarea'),
            ('market-positioning', 'competitive-analysis', 'niche', 'multiple-choice'),
            # section: customer-research
            ('primary-persona', 'customer-research',
             'Emma, 38, owner of a 15-person interior design studio.\n\n'
             'Demographics: urban, college-educated, annual revenue 600K, tech-comfortable but time-poor.\n\n'
             'Goals: grow revenue, reduce admin time, retain clients longer.\n\n'
             'Pains: uses 7 tools (Gmail, Sheets, Trello, Xero, Calendly, WhatsApp, Instagram). '
             'Re-enters data manually 2+ hours/day. Misses follow-ups regularly.\n\n'
             'How she currently solves it: pays VA 1,200/mo to handle admin — still has gaps.\n\n'
             'Where to find her: LinkedIn, local business associations, design community Slack groups.',
             'textarea'),
            ('customer-journey', 'customer-research',
             'Awareness: sees an Instagram ad or gets a referral from a peer -> '
             'Interest: visits landing page, reads case study -> '
             'Consideration: starts free trial, imports existing contacts -> '
             'Decision: has 1:1 demo with sales, gets ROI calculator -> '
             'Purchase: monthly subscription, migration support -> '
             'Onboarding: 2-week guided setup -> '
             'Activation: first AI workflow saves 3+ hours, shares with team.',
             'textarea'),
            ('customer-validation', 'customer-research', 'interviews', 'multiple-choice'),
            # section: stakeholder-mapping
            ('stakeholder-ecosystem', 'stakeholder-mapping',
             json.dumps({
                 "customers":  "SMB owner-operators in service industries (retail, hospitality, "
                               "professional services, trades, health & beauty). Primary decision makers.",
                 "suppliers":  "AWS (cloud), Stripe (payments), Google Workspace (integrations), "
                               "Xero/QuickBooks (accounting sync), OpenAI (AI capabilities).",
                 "regulators": "GDPR supervisory authorities (EU), national data protection "
                               "regulators, industry-specific compliance bodies.",
                 "community":  "Local SMB owner networks, industry trade associations, entrepreneur "
                               "communities (YC alumni, Indie Hackers), digital business hubs.",
                 "investors":  "Pre-seed angels in B2B SaaS/AI, seed-stage VCs focused on "
                               "vertical SaaS, potential strategic investors from CRM sector.",
             }),
             'stakeholder-map'),
            # section: problem-classification
            ('problem-type',      'problem-classification', 'hybrid',  'multiple-choice'),
            ('problem-urgency',   'problem-classification', '9',       'scale'),
            ('problem-frequency', 'problem-classification', 'daily',   'multiple-choice'),
            # section: market-validation
            ('validation-methods', 'market-validation',
             '500 customer discovery interviews across 8 countries; 3 paying pilot customers '
             'at 99/mo; 4,200 MRR pre-launch; landing page A/B tests generated 1,400 waitlist '
             'sign-ups at 23% conversion. Validated willingness-to-pay through JTBD interviews.',
             'textarea'),
            ('success-metrics', 'market-validation',
             'Primary: NPS >50 after 30 days, weekly active usage >70%, churn <5% monthly. '
             'Secondary: time-saved per user >5 hrs/week, support tickets per account <2/month, '
             'referral rate >20%.',
             'textarea'),
            ('validation-timeline', 'market-validation', '3-months', 'multiple-choice'),
        ]
    },
    {
        'id': 'business_pillars', 'name': 'Business Pillars', 'order': 4,
        'questions': [
            # section: customer-segmentation
            ('target-segments', 'customer-segmentation',
             json.dumps([
                 {"title": "SMB Retail & E-commerce",
                  "description": "Independent retailers with physical and online presence, 5-30 staff. "
                                 "Need inventory integration, customer loyalty, and automated follow-ups."},
                 {"title": "Professional Services",
                  "description": "Accountants, lawyers, consultants, designers, 5-25 staff. Need "
                                 "project tracking, client CRM, scheduling, and billing in one place."},
                 {"title": "Hospitality & Lifestyle",
                  "description": "Restaurants, salons, gyms, clinics with 10-50 staff. Need staff "
                                 "scheduling, booking management, and customer retention tools."},
             ]),
             'customer-segments'),
            ('segment-priority', 'customer-segmentation',
             'Professional Services is highest-priority for Year 1 due to faster sales cycles, '
             'higher willingness to pay, and strong referral behaviour. SMB Retail is Year 2 '
             'expansion once core platform is stable.',
             'textarea'),
            # section: value-proposition
            ('value-proposition-canvas', 'value-proposition',
             'Customer jobs: manage operations, retain customers, grow revenue. '
             'Pains: tool fragmentation, data re-entry, missed follow-ups, no business visibility. '
             'Gains: time savings, single source of truth, proactive AI suggestions.\n\n'
             'Gain creators: AI auto-drafts follow-ups; unified dashboard replaces manual reporting; '
             'industry templates eliminate setup time. Pain relievers: replaces 5+ tools with one '
             'login; migration service removes switching friction; ROI guarantee reduces financial risk.',
             'textarea'),
            ('unique-selling-proposition', 'value-proposition',
             'The only AI-powered business platform purpose-built for service SMBs — replace your '
             'patchwork of tools with one intelligent workspace that learns your industry, automates '
             'your admin, and keeps your customers coming back. Guaranteed to save you 5+ hours '
             'per week or your money back.',
             'textarea'),
            # section: business-model
            ('business-model-canvas', 'business-model',
             'Key Partners: AWS, Stripe, Google, Xero. Key Activities: AI model training, product '
             'development, customer success, vertical content. Key Resources: proprietary SMB dataset, '
             'AI models, brand, CS team. Value Proposition: AI-powered unified ops platform. '
             'Customer Relationships: self-serve + dedicated CSM. Channels: PLG, content SEO, '
             'vertical communities, direct sales. Cost Structure: R&D 38%, Sales 28%, Cloud 14%, '
             'CS 12%, G&A 8%. Revenue Streams: SaaS subscriptions + onboarding fees.',
             'textarea'),
            ('revenue-model', 'business-model', 'subscription', 'multiple-choice'),
            # section: financial-planning
            ('financial-projections', 'financial-planning',
             'Year 1: 200 customers, 240K ARR, burn 650K, runway 14 months. '
             'Year 2: 800 customers, 1.1M ARR, approaching breakeven at M22. '
             'Year 3: 2,500 customers, 3.5M ARR, Series A deployed, profitable unit economics. '
             'Key metrics: LTV 4,200, CAC 280, LTV:CAC 15:1, payback 4 months.',
             'textarea'),
            ('funding-strategy', 'financial-planning', 'angel-investors', 'multiple-choice'),
            # section: operational-strategy
            ('key-resources', 'operational-strategy',
             json.dumps({
                 "human-resources":       "Founder (CEO/Product), CTO co-founder, 2 full-stack engineers, "
                                          "1 AI/ML specialist, 1 Customer Success lead. Hiring plan: +3 "
                                          "engineers and 1 sales lead post-seed.",
                 "physical-resources":    "Fully remote team. Cloud infrastructure on AWS (multi-region). "
                                          "No physical office required for first 18 months.",
                 "intellectual-resources":"Proprietary vertical SMB dataset (500 interviews), trained AI "
                                          "workflow models, EU trademark filed, software copyright registered, "
                                          "trade secret policy, NDA standard.",
                 "financial-resources":   "4,200 MRR from 3 pilot customers. Targeting 800K seed round for "
                                          "18-month runway. Convertible note at 6M cap for angel bridging.",
             }),
             'resource-planning'),
            ('key-partnerships', 'operational-strategy',
             'Stripe (payments infrastructure), Google Workspace (calendar/email integrations), '
             'Xero & QuickBooks (accounting sync), AWS (preferred cloud with startup credits), '
             'vertical trade associations for distribution, certified implementation partners '
             'for onboarding at scale.',
             'textarea'),
            # section: go-to-market
            ('customer-acquisition', 'go-to-market',
             'Phase 1 (M1-M3): Direct outreach to 200 warm contacts from discovery research — '
             'convert 30 to paying beta users. '
             'Phase 2 (M4-M6): Content-led SEO targeting "SMB [tool] alternative" queries, '
             'referral programme (20% MRR credit for 3 months). '
             'Phase 3 (M7-M12): Vertical community sponsorship, partnership channel with '
             'accountants and bookkeepers who serve SMB clients.',
             'textarea'),
            ('marketing-channels', 'go-to-market', 'digital-marketing', 'multiple-choice'),
            ('launch-timeline',    'go-to-market', '6-months',           'multiple-choice'),
        ]
    },
    {
        'id': 'product_concept_testing', 'name': 'Product Concept Testing', 'order': 5,
        'questions': [
            ('pct-1', 'general',
             'Closed beta with 30 paying customers across professional services and retail. '
             '2-week sprint demos with structured feedback sessions. Metrics: NPS, weekly active '
             'users, feature adoption rate, support ticket volume. Target: NPS >50 and WAU >70% '
             'before public launch.',
             'textarea'),
            ('pct-2', 'general',
             '30 closed beta users: 15 professional service firms (accountants, designers, '
             'consultants), 10 retail shops, and 5 hospitality businesses — all recruited from '
             'discovery interview pool with confirmed willingness to pay.',
             'text'),
            ('pct-3', 'general',
             'In-app feedback widget after each AI automation completion; monthly 30-minute user '
             'interviews with cohort of 8 power users; automated NPS survey at day 7, 30, and 60; '
             'Slack community for real-time product feedback; fortnightly product roadmap review '
             'sessions with paying customers.',
             'textarea'),
        ]
    },
    {
        'id': 'business_development', 'name': 'Business Development', 'order': 6,
        'questions': [
            ('bd-1', 'general',
             'Product-led growth as core engine: freemium tier to drive top-of-funnel, conversion '
             'through AI "aha moments" in first session. Partnerships with accountants and bookkeepers '
             '(4,000+ in target markets) as distribution channel. Vertical community sponsorship for '
             'brand trust. Content SEO targeting 200+ high-intent keywords. Referral programme with '
             '20% MRR credit.',
             'textarea'),
            ('bd-2', 'general',
             'Seed round allocation: R&D 38% (4 engineers + AI infra), Sales & Marketing 28% '
             '(1 sales lead + content + events), Cloud infrastructure 14%, Customer Success 12% '
             '(2 CSMs), G&A 8%. Prioritise customer success over growth marketing in Year 1 — '
             'retention is the growth lever.',
             'textarea'),
            ('bd-3', 'general',
             'Stripe for payments automation, Google Workspace for core productivity integration, '
             'Xero/QuickBooks for financial sync (critical for professional services segment), '
             'AWS startup program for cloud credits, industry trade associations for co-marketing '
             'and distribution reach.',
             'textarea'),
        ]
    },
    {
        'id': 'business_prototype_testing', 'name': 'Business Prototype Testing', 'order': 7,
        'questions': [
            ('bpt-1', 'general',
             '3-month paid pilot with 15 SMBs across 3 verticals at 99/mo. Full access to all '
             'features, dedicated CSM support, bi-weekly retrospectives. Hypothesis: SMBs will '
             'actively use AI features 3+ times per week and achieve measurable time savings '
             'within 30 days.',
             'textarea'),
            ('bpt-2', 'general',
             'Weekly Active Users (target >70%), AI workflow completion rate (target >60%), '
             'monthly churn (target <5%), NPS (target >55), referral rate (target >20%), '
             'time saved per user per week (target >5 hours), support ticket volume per account '
             '(target <2/month).',
             'text'),
            ('bpt-3', 'general',
             '90-day structured programme: Days 1-14 onboarding and first AI workflow activation; '
             'Days 15-30 first ROI measurement and NPS; Days 31-60 advanced feature adoption and '
             'team expansion; Days 61-90 retention analysis, referral trigger, and Series A '
             'readiness assessment.',
             'text'),
        ]
    },
]

def run():
    with app.app_context():
        # ── Drop existing user if present ────────────────────────────────────
        existing = User.query.filter_by(username=USERNAME).first()
        if existing:
            # Delete sessions first (no cascade defined on User model)
            UserSession.query.filter_by(user_id=existing.id).delete()
            db.session.delete(existing)
            db.session.commit()
            print(f'Removed existing user: {USERNAME}')

        # ── Create user ───────────────────────────────────────────────────────
        user = User(
            username=USERNAME,
            email=EMAIL,
            password_hash=generate_password_hash(PASSWORD),
        )
        db.session.add(user)
        db.session.flush()
        uid = user.id
        print(f'Created user: {USERNAME}  (id={uid})')

        now = datetime.utcnow()

        # ── Create FounderReadinessProfile (needed for Phase 1 routing) ──────
        profile = FounderReadinessProfile(
            user_id=uid,
            version=1,
            is_latest=True,
            financial_readiness_score=80,  financial_readiness_level=2,
            time_capacity_score=75,        time_capacity_level=2,
            personal_stability_score=85,   personal_stability_level=2,
            motivation_quality_score=90,   motivation_quality_level=1,
            skills_experience_score=78,    skills_experience_level=2,
            idea_clarity_score=88,         idea_clarity_level=1,
            founder_idea_fit_score=82,     founder_idea_fit_level=1,
            strategic_position_score=70,   strategic_position_level=2,   # legal_employment
            evidence_quality_score=76,     evidence_quality_level=2,     # health_energy
            founder_market_fit_score=83,   founder_market_fit_level=1,
            market_validity_score=81,      market_validity_level=1,
            business_model_score=85,       business_model_level=1,
            network_mentorship_score=68,   network_mentorship_level=2,
            overall_readiness_level=2,
            recommended_route='CONTINUE',
            ai_narrative='Solid founder profile with strong motivation and idea clarity. Financial runway is adequate. Main risk is early market validation — continue to Phase 2.',
            created_at=now,
        )
        db.session.add(profile)
        db.session.flush()

        # ── Create VentureRecord (Phase 2 gate + deliverable anchor for Phase 4+) ─────
        # All deliverables that carry a venture_id FK must reference THIS record so
        # VentureStateService._get_deliverable_statuses() can find them when it
        # filters by the active venture_id.
        venture = VentureRecord(
            user_id=uid,
            is_active=True,
            version=1,
            problem_statement=(
                'Fragmented tooling causes SMB operators to spend 10+ hours per week '
                'on admin instead of growing their business.'
            ),
            target_user_hypothesis=(
                'Owner-operated service businesses with 5–50 employees who are '
                'digitally aware but time-poor and frustrated with fragmented tooling.'
            ),
            value_proposition=(
                'An AI-powered all-in-one platform that replaces 5 separate tools '
                'with one unified workspace purpose-built for service SMBs.'
            ),
        )
        db.session.add(venture)
        db.session.flush()  # obtain venture.id before linking deliverables
        vid = venture.id
        print(f'  VentureRecord created (id={vid}) — all deliverables will be linked to it')
        for i in range(1, 8):
            gate = PhaseGate(
                user_id=uid,
                phase_number=i,
                status='COMPLETED',
                blockers=[],
                unlock_conditions=[{'condition': f'phase_{i}_completed', 'met': True}],
                unlocked_at=now,
                completed_at=now,
            )
            db.session.add(gate)

        # ── Create Assessments + Responses ───────────────────────────────────
        total_r = 0
        for phase in PHASES:
            a = Assessment(
                user_id=uid,
                phase_id=phase['id'],
                phase_name=phase['name'],
                progress_percentage=100.0,
                is_completed=True,
                started_at=now,
                completed_at=now,
            )
            db.session.add(a)
            db.session.flush()

            for (qid, sec, val, rtype) in phase['questions']:
                db.session.add(AssessmentResponse(
                    assessment_id=a.id,
                    question_id=qid,
                    section_id=sec,
                    response_value=val,
                    response_type=rtype,
                    question_text=f'Question: {qid}',
                ))
                total_r += 1

            print(f'  Phase {phase["order"]}: {phase["name"]:30s}  {len(phase["questions"])} responses  100%')

        db.session.commit()

        # ── S1: Seed MarketContext + CompetitorEntry for Phase 3 gate ────────
        # Required for Phase 3 VALIDATED_COMPLETE (COMPLETED) status.
        ctx = MarketContext(
            user_id=uid,
            target_segment='Early-stage entrepreneurs in CEE markets, 25-45 years old',
            pain_intensity='HIGH',
            willingness_to_pay=True,
            estimated_price_range='50-200 USD/month',
        )
        db.session.add(ctx)
        comp = CompetitorEntry(
            user_id=uid,
            name='Traditional Business School Programs',
            description='MBA programs and executive education',
            strengths='Brand recognition, credentials',
            weaknesses='High cost, slow, theory-heavy',
            is_direct=False,
        )
        db.session.add(comp)

        # ── S1: Seed EvidenceLedgerEntry (Phase 3) for Phase 3+4 gates ───────
        EVIDENCE_ITEMS = [
            ('customer_interview', 'DIRECT',    'Interviewed 12 founders in Serbia and Croatia — all confirmed pain with fragmented advice'),
            ('customer_interview', 'DIRECT',    'Video call with 3 Romanian startup founders: confirmed WTP of ~100 EUR/month'),
            ('survey',             'INDIRECT',  'Online survey, 47 responses: 89% said they struggle to prioritize next step'),
            ('survey',             'BEHAVIORAL','Pre-order form: 8 paid €49 deposit to reserve early access'),
            ('loi',                'DIRECT',    'Signed LOI from Startup Grind Bucharest chapter to pilot with 20 founders'),
        ]
        for ev_type, strength, desc in EVIDENCE_ITEMS:
            db.session.add(EvidenceLedgerEntry(
                user_id=uid,
                phase=3,
                evidence_type=ev_type,
                strength=strength,
                description=desc,
                source_url=None,
            ))
        print(f'  Phase 3 gate: MarketContext + 1 competitor + {len(EVIDENCE_ITEMS)} evidence items seeded')

        # ── S1: Seed Phase 4/5/6 deliverables so Phase 5/6/7 gates pass ──────
        # Phase 5 gate: requires BusinessPillarsBlueprint.deliverable_status = 'APPROVED'
        db.session.add(BusinessPillarsBlueprint(
            user_id=uid,
            venture_id=vid,
            blueprint_data={'pillars': ['problem-solution fit', 'revenue model', 'team', 'go-to-market']},
            coherence_score=88,
            ready_for_concept_testing=True,
            generated_at=now,
            deliverable_status='APPROVED',
            confidence_score=85,
            evidence_count_at_generation=5,
        ))
        # Phase 6 gate: requires ConceptTestResult.adoption_signal != 'NONE'
        db.session.add(ConceptTestResult(
            user_id=uid,
            venture_id=vid,
            result_data={'signal': 'STRONG', 'nps': 62, 'sample_size': 47},
            adoption_signal='STRONG',
            decision='PROCEED',
            ready_for_business_dev=True,
            generated_at=now,
            deliverable_status='APPROVED',
            confidence_score=90,
            evidence_count_at_generation=5,
        ))
        # Phase 7 gate: requires VentureEnvironment.deliverable_status = 'APPROVED'
        db.session.add(VentureEnvironment(
            user_id=uid,
            venture_id=vid,
            environment_data={'legal': 'LLC registered', 'banking': 'done', 'tools': 'configured'},
            readiness_score=82,
            operational_ready=True,
            decision='APPROVED',
            generated_at=now,
            deliverable_status='APPROVED',
            confidence_score=80,
            evidence_count_at_generation=5,
        ))
        # Phase 7 gate: PrototypeTestResult with rich result_data (P10)
        # The result_data shape must satisfy PostJourneyDecisionService.get_phase7_report()
        # and drive a rich roadmap + decision.
        db.session.add(PrototypeTestResult(
            user_id=uid,
            venture_id=vid,
            result_data={
                'artifact_type': 'BUSINESS_PROTOTYPE_TEST_REPORT',
                'title': 'Business Prototype Test Report — Changepreneurship Platform',
                'decision': 'SCALE_CAREFULLY',
                'confidence': 'MEDIUM',
                'scale_readiness': 'STRONG',
                'ready_to_scale': True,
                'recommended_mode': 'operations',
                'insights': [
                    'Strong retention signals across pilot cohort (83% week-4 retention).',
                    'Revenue growing — MRR reached €2,100 after 8-week pilot.',
                    'Customer acquisition cost is 2.4× lifetime value at current conversion rate — must fix before scaling.',
                ],
                'prototype_or_pilot_summary': {
                    'scope': '8-week guided pilot with 24 early-stage founders across Romania, Serbia, Croatia, and Bulgaria.',
                    'offer': 'Paid founder operating system with phase gates, evidence ledger, and weekly operating guidance.',
                    'result': '21 paying users remained active at week 4; strongest adoption came from service SMB founders and solo operators.',
                },
                'traction_evidence': [
                    '83% week-4 retention across the 24-user pilot cohort.',
                    '€2,100 MRR reached after the 8-week pilot.',
                    '8 users paid a €49 pre-order deposit before full launch.',
                ],
                'sales_or_customer_response': [
                    'NPS 62 from post-pilot survey (n=21).',
                    'Startup Grind Bucharest signed LOI for a 20-founder cohort.',
                    'Three Romanian founders confirmed willingness to pay around €99/month in video interviews.',
                ],
                'what_worked': [
                    'Phase-by-phase progression resonated with first-time founders.',
                    'Personalized AI guidance reduced time-to-first-decision from weeks to days.',
                    'Evidence ledger built genuine founder confidence in their decisions.',
                ],
                'what_broke': [
                    'Manual onboarding required 2-3 hours of founder support per new user.',
                    'CAC calculation revealed paid acquisition at current conversion is not sustainable.',
                    'Phase 3 market research step had a 34% drop-off due to unclear instructions.',
                ],
                'what_must_change': [
                    'Automate onboarding with an in-product guided tour.',
                    'Improve Phase 3 UX and add example evidence templates.',
                    'Build a referral program to reduce CAC before paid acquisition scaling.',
                ],
                'operational_lessons': [
                    'Support load peaks in the first 3 days of each phase — build self-serve FAQ first.',
                    'Founder cohort calls 2×/week increased completion rate by 40%.',
                ],
                'financial_reality_check': (
                    'Current MRR €2,100 with 21 paying users at €99/month. '
                    'CAC via paid ads is €240 vs LTV of €396 at 4-month average retention. '
                    'Organic CAC (referrals + content) is €38 — lean into this channel first.'
                ),
                'founder_execution_analysis': (
                    'Execution quality is STRONG on product and customer communication. '
                    'Operational leverage is LOW — founder is bottleneck for support and onboarding. '
                    'Recommended: document and delegate support before growing past 50 users.'
                ),
                'evidence_basis': [
                    'Week-4 retention: 83% across 24-user pilot cohort.',
                    'NPS: 62 from post-pilot survey (n=21).',
                    'LOI signed by Startup Grind Bucharest for 20-founder cohort.',
                    'Pre-order deposit: 8 users paid €49 reservation fee.',
                    'Video calls with 3 Romanian founders — all confirmed WTP ~€99/month.',
                ],
                'blockers': [],
                'next_90_day_plan': [
                    'Document onboarding workflow and create self-serve FAQ (0-30 days).',
                    'Fix Phase 3 UX drop-off and add evidence templates (0-30 days).',
                    'Launch referral program targeting existing paid users (31-60 days).',
                    'Reach 50 paying users before activating any paid acquisition channel (61-90 days).',
                ],
            },
            scale_readiness='STRONG',
            scale_score=78,
            decision='SCALE_CAREFULLY',
            ready_to_scale=True,
            generated_at=now,
            deliverable_status='APPROVED',
            confidence_score=78,
            evidence_count_at_generation=8,
        ))
        print('  Phase 4/5/6/7 deliverables seeded (APPROVED) — all phase gates will pass')

        # ── P10: Seed action history with 1 completed + 1 approved + 1 proposed ──
        # This proves the Action Center has non-empty history for the demo user.
        from datetime import timedelta
        action_completed = UserAction(
            user_id=uid,
            action_type='DOCUMENT_OPERATING_PROCEDURES',
            title='Document delivery workflow from lead to fulfilled customer',
            source='POST_JOURNEY_DECISION_ENGINE',
            source_version='post_journey_decision_v1',
            approval_status='OUTCOME_RECORDED',
            rationale=(
                'Phase 7 identified manual delivery as the primary operational risk. '
                'Documenting the workflow before scaling prevents repeatable failures.'
            ),
            action_data={
                'phase7_decision': 'SCALE_CAREFULLY',
                'risk_reduced': 'delivery_failure',
                'period': '0_30',
            },
            outcome_data={
                'outcome': 'COMPLETED',
                'summary': 'Delivery workflow documented in 4-page SOP. Onboarding reduced from 3 hrs to 45 min.',
                'evidence_created': 'operating_procedure_v1',
            },
            outcome_summary='Delivery workflow SOP completed. Onboarding time reduced by 75%.',
            outcome_type='COMPLETED',
            proposed_at=now - timedelta(days=18),
            approved_at=now - timedelta(days=17),
            executed_at=now - timedelta(days=10),
            outcome_recorded_at=now - timedelta(days=8),
            audit_trail=[
                {'event': 'PROPOSED',         'at': (now - timedelta(days=18)).isoformat()},
                {'event': 'APPROVED',          'at': (now - timedelta(days=17)).isoformat()},
                {'event': 'EXECUTING',         'at': (now - timedelta(days=12)).isoformat()},
                {'event': 'EXECUTED',          'at': (now - timedelta(days=10)).isoformat()},
                {'event': 'OUTCOME_RECORDED',  'at': (now - timedelta(days=8)).isoformat()},
            ],
        )
        db.session.add(action_completed)

        action_approved = UserAction(
            user_id=uid,
            action_type='RECORD_OUTCOME',
            title='Run and record founder referral experiment',
            source='POST_JOURNEY_DECISION_ENGINE',
            source_version='post_journey_decision_v1',
            approval_status='APPROVED',
            rationale=(
                'Organic CAC is €38 vs paid CAC of €240. '
                'A structured referral programme is the highest-leverage growth lever before paid acquisition.'
            ),
            action_data={
                'phase7_decision': 'SCALE_CAREFULLY',
                'risk_reduced': 'unsustainable_cac',
                'period': '31_60',
            },
            proposed_at=now - timedelta(days=5),
            approved_at=now - timedelta(days=4),
            audit_trail=[
                {'event': 'PROPOSED', 'at': (now - timedelta(days=5)).isoformat()},
                {'event': 'APPROVED', 'at': (now - timedelta(days=4)).isoformat()},
            ],
        )
        db.session.add(action_approved)

        action_proposed = UserAction(
            user_id=uid,
            action_type='CREATE_90_DAY_OPERATING_PLAN',
            title='Approve your 90-day operating plan',
            source='POST_JOURNEY_DECISION_ENGINE',
            source_version='post_journey_decision_v1',
            approval_status='PROPOSED',
            rationale=(
                'Venture is validated and operating. The next risk is execution drift without a concrete plan. '
                'Approving a 90-day plan turns validated strategy into measurable weekly milestones.'
            ),
            action_data={
                'phase7_decision': 'SCALE_CAREFULLY',
                'journey_stage': 'POST_JOURNEY',
                'graduation_status': 'GRADUATED_READY_TO_OPERATE',
                'requires_approval': True,
                'url': '/post-journey',
            },
            proposed_at=now - timedelta(days=1),
            audit_trail=[
                {'event': 'PROPOSED', 'at': (now - timedelta(days=1)).isoformat()},
            ],
        )
        db.session.add(action_proposed)
        print('  Action history seeded: 1 completed, 1 approved, 1 proposed (P10)')

        db.session.commit()

        print()
        print('=' * 60)
        print('  DEMO USER CREATED — 100% complete')
        print('=' * 60)
        print(f'  Username : {USERNAME}')
        print(f'  Password : {PASSWORD}')
        print(f'  Email    : {EMAIL}')
        print(f'  Phases   : 7/7 COMPLETED')
        print(f'  Responses: {total_r}')
        print('=' * 60)

        # ── S1: Seed draft_phase3 test user (Phase 3 form complete, 0 evidence) ──
        _seed_draft_phase3_user(db, now)


def _seed_draft_phase3_user(db, now):
    """
    Creates a test user with Phase 3 assessment at 100% but no evidence.
    This produces a DRAFT_COMPLETE gate — used by @s1-gates PW tests.
    Credentials: draft_phase3 / DraftPhase32024!

    Gate expectations:
      Phase 1: VALIDATED_COMPLETE  (FounderReadinessProfile seeded)
      Phase 2: VALIDATED_COMPLETE  (VentureRecord with required fields seeded)
      Phase 3: DRAFT_COMPLETE      (assessment 100%, zero evidence → no MarketContext/EvidenceLedgerEntry)
      Phase 4: BLOCKED             (Phase 3 not VALIDATED_COMPLETE)
    """
    from src.models.assessment import User, UserSession, Assessment
    from src.models.founder_profile import FounderReadinessProfile
    from src.models.venture_record import VentureRecord
    import secrets

    DRAFT_EMAIL = 'draft_phase3@changepreneurship.test'
    DRAFT_PASS  = 'DraftPhase32024!'
    DRAFT_USER  = 'draft_phase3'

    existing = User.query.filter_by(email=DRAFT_EMAIL).first()
    if existing:
        UserSession.query.filter_by(user_id=existing.id).delete()
        db.session.delete(existing)
        db.session.flush()

    u = User(username=DRAFT_USER, email=DRAFT_EMAIL, password_hash=generate_password_hash(DRAFT_PASS))
    db.session.add(u)
    db.session.flush()

    # Phase 1 gate: FounderReadinessProfile with is_latest=True must exist
    db.session.add(FounderReadinessProfile(
        user_id=u.id, version=1, is_latest=True,
        financial_readiness_score=70, financial_readiness_level=2,
        time_capacity_score=65,       time_capacity_level=2,
        personal_stability_score=75,  personal_stability_level=2,
        motivation_quality_score=85,  motivation_quality_level=1,
        skills_experience_score=70,   skills_experience_level=2,
        idea_clarity_score=80,        idea_clarity_level=1,
        founder_idea_fit_score=75,    founder_idea_fit_level=1,
        strategic_position_score=60,  strategic_position_level=2,
        evidence_quality_score=65,    evidence_quality_level=2,
        founder_market_fit_score=72,  founder_market_fit_level=1,
        market_validity_score=68,     market_validity_level=2,
        business_model_score=55,      business_model_level=3,
        network_mentorship_score=58,  network_mentorship_level=2,
        overall_readiness_level=2,
        recommended_route='CONTINUE',
        ai_narrative='Good early-stage founder. Phase 3 evidence needed.',
        created_at=now,
    ))

    # Phase 2 gate: VentureRecord with required fields must exist
    db.session.add(VentureRecord(
        user_id=u.id, is_active=True, version=1,
        problem_statement='Fragmented tooling causes founders to waste time on admin.',
        target_user_hypothesis='Early-stage founders who need structured guidance.',
        value_proposition='Structured co-founder that guides you to responsible action.',
    ))

    PHASE_NAMES = {
        'self_discovery': 'Self Discovery Assessment',
        'idea_discovery': 'Idea Discovery Assessment',
        'market_research': 'Market Research',
    }
    for pid, pname in PHASE_NAMES.items():
        db.session.add(Assessment(user_id=u.id, phase_id=pid, phase_name=pname,
                                  progress_percentage=100.0, is_completed=True,
                                  started_at=now, completed_at=now))

    # No MarketContext / CompetitorEntry / EvidenceLedgerEntry —
    # Phase 3 gate requirements are unmet → gate stays DRAFT_COMPLETE.

    tok = secrets.token_urlsafe(32)
    db.session.add(UserSession(user_id=u.id, session_token=tok,
                               expires_at=now.replace(year=now.year + 1)))
    db.session.flush()

    # Write token to file for PW tests
    try:
        with open('/tmp/playwright-draft-token.txt', 'w') as f:
            f.write(tok)
        print(f'  draft_phase3 user created (id={u.id}), token saved')
    except Exception:
        print(f'  draft_phase3 user created (id={u.id}), token: {tok}')

    db.session.commit()


if __name__ == '__main__':
    run()

