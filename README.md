# Changepreneurship Platform Codebase

## 🎉 **Complete 7-Part Entrepreneurship Assessment Platform**

This package contains the Changepreneurship platform codebase with database integration, user authentication, assessment persistence, analytics, AI/provider integration points, and Docker deployment support. Production use requires the verification steps and operational safeguards documented in `docs/`.

## 🌐 **Live Demo**

**Deployment note**: No deployment URL in this README should be treated as production evidence. Verify the current deployment target, credentials, provider keys, database, cache, migrations, and privacy controls before using the platform with real user data.

## 📦 **Package Contents**

### **Backend (Flask) - `changepreneurship-backend/`**

- **Complete REST API** with authentication and assessment endpoints
- **SQLite Database** with comprehensive schema
- **User Management** with secure session handling
- **Assessment Progress Tracking** and data persistence
- **Analytics API** for dashboard insights

### **Frontend (React) - `changepreneurship-enhanced/`**

- **Complete 7-part assessment framework**
- **User authentication** with beautiful modals
- **Real-time progress tracking** across all phases
- **Analytics dashboard** with comprehensive insights
- **Professional UI/UX** with dark theme and orange branding

## 🚀 **Key Features**

### **✅ Complete Assessment Framework:**

1. **Self-Discovery Assessment** - Entrepreneurial personality analysis
2. **Idea Discovery** - Business opportunity identification
3. **Market Research** - Competitive analysis and validation
4. **Business Pillars Planning** - Comprehensive business plan development
5. **Product Concept Testing** - Market acceptability and pricing validation
6. **Business Development** - Strategic decision-making and resource alignment
7. **Business Prototype Testing** - Complete business model validation

### **✅ Database Integration:**

- **User Registration/Login** with secure authentication (username or email)
- **Session Management** with persistent login
- **Assessment Progress** automatically saved to database
- **Cross-device Continuity** - users can continue on any device
- **Data Export** capabilities for users

### **✅ Advanced Features:**

- **AI-Powered Recommendations** with success probability analysis
- **Venture Brain and Builder** — 44 connected, persistent venture components. The Brain maps the private MBA knowledge catalogue to the relevant component, evidence request and next action; founders are never asked to navigate the underlying frameworks.
- **Usage billing** — live provider-token cost is metered, settled against actual usage and billed at direct cost × 2.5. There are no subscription access tiers.
- **User Dashboard** with comprehensive analytics
- **Progress Tracking** across all 7 phases
- **Authentication Bypass Mode** for testing (configurable)
- **Responsive Design** works on all devices
- **Redis-backed Caching** for session tokens and principles dataset
- **PostgreSQL-ready** with automated Alembic migrations on container start
- **Healthcheck Endpoints & Docker Healthchecks** for observability
- **SPA Routing via BrowserRouter + nginx fallback** in production container

## 🛠️ **Setup Instructions**

### **🐳 Docker Deployment (Recommended)**

**Prerequisites:**
- Docker Desktop installed and running
- 4GB+ RAM available
- Ports 80, 5000, 5432, 6379 available

**Quick Start:**
```bash
# 1. Clone repository
git clone https://github.com/Noodzakelijk-Online/001-Changepreneurship.git
cd 001-Changepreneurship

# 2. Configure environment
# Copy .env.example to .env and set real PostgreSQL, Redis, Flask and Caddy
# secrets. Compose refuses to start when any of those values are blank.
# If a live LLM provider key is configured, also set its current EUR-per-million
# input and output token prices.

# 3. Start the stack
docker compose up -d --build

# 4. Check status
docker compose ps

# 5. View logs
docker compose logs -f

# 6. Create test user (optional; non-production with ENABLE_TEST_HELPERS=true)
docker exec changepreneurship-backend python seed_database.py
```

**Access the application:**
- Frontend: http://localhost
- Backend API: http://localhost:5000
- API Docs: http://localhost:5000/api/docs

**Test users:**
Seeded/demo users are for local or E2E verification only. They must never be enabled, advertised, or accepted as production access.

### Venture Brain data contract

Every founder receives the same high-level Builder experience: describe the
current state, desired state, accountable owner and key assumption. Behind that
surface, Changepreneurship maintains a private master index of MBA concepts and
maps relevant methods into one of 44 venture components. Each component keeps a
durable record of its definition, boundaries, applicability, maturity, evidence,
dependencies, stakeholders, capabilities, processes and activities, policies
and business rules, systems, financial effects, metrics and thresholds, risks,
obligations, decisions, actions, target/review dates and history. Framework
names and routing context are intentionally not returned to the founder.

### Commercial and launch gates

- Live AI usage is refused unless both current provider price inputs are configured; this prevents invented usage receipts.
- Optional prepaid-credit replenishment uses Stripe-hosted one-time Checkout, never a subscription. Configure `STRIPE_SECRET_KEY`, `STRIPE_WEBHOOK_SECRET`, and `PUBLIC_BASE_URL`, then register the signed webhook endpoint at `/api/v1/billing/stripe/webhook` before accepting payments.
- Confirm the real deployment domain, DNS/TLS issuance, database backup and restore, monitoring, and privacy/legal review before processing customer data.

See [the live-launch runbook](docs/LIVE_LAUNCH_RUNBOOK.md) for the exact deployment, Stripe webhook and operational acceptance steps.

### **Database Migrations (Inside Docker):**

```bash
# Apply migrations
docker exec changepreneurship-backend flask db upgrade

# Generate new migration (after model changes)
docker exec changepreneurship-backend flask db migrate -m "describe changes"
```

### **Full-Stack Deployment:**

1. Build the React frontend: `npm run build`
2. Copy build files to Flask static directory: `cp -r dist/* ../changepreneurship-backend/src/static/`
3. Run Flask backend: `python src/main.py`
4. Access at: `http://localhost:5000`

## 🔧 **Configuration Options**

### **Authentication:**

The frontend has no client-side authentication bypass. Every user session is
created through the backend login or registration flow. Deterministic test
fixtures and mock controls require explicit non-production test helpers and
are visibly labelled as local test-only.

### **Database Configuration:**

In `/changepreneurship-backend/src/main.py`:

- SQLite database automatically created as `assessment.db`
- Modify database URI for PostgreSQL/MySQL if needed

### **API Configuration:**

In `/changepreneurship-enhanced/src/services/api.js`:

- Update `BASE_URL` for production deployment
- Configure CORS settings in Flask backend

## 📊 **Database Schema**

### **Core Tables:**

- **users** - User accounts and authentication
- **user_sessions** - Session management
- **entrepreneur_profiles** - Assessment results and archetypes
- **assessments** - Assessment progress tracking
- **assessment_responses** - Individual question responses

### **Key Features:**

- **Automatic table creation** on first run
- **JSON field support** for complex data structures
- **Cascade delete** for data integrity
- **Timestamp tracking** for all records

## 🎯 **Testing Guide**

### **Direct Phase Access (Recommended for Testing):**

- **Phase 1**: `/assessment?phase=1` (Self Discovery)
- **Phase 2**: `/assessment?phase=2` (Idea Discovery)
- **Phase 3**: `/assessment?phase=3` (Market Research)
- **Phase 4**: `/assessment?phase=4` (Business Pillars)
- **Phase 5**: `/assessment?phase=5` (Product Concept Testing)
- **Phase 6**: `/assessment?phase=6` (Business Development)
- **Phase 7**: `/assessment?phase=7` (Business Prototype Testing)

### **User Dashboard:**

- Access at `/user-dashboard` (requires authentication)
- View progress, analytics, and insights
- Export assessment data

### **AI Recommendations:**

- Access at `/ai-recommendations`
- View success probability and personalized insights

## 🔐 **Security Features**

### **Authentication:**

- **Password hashing** with Werkzeug
- **Secure session tokens** (32-byte URL-safe)
- **Session expiration** management
- **Email validation** and password strength requirements

### **API Security:**

- **CORS configuration** for cross-origin requests
- **Protected routes** requiring authentication
- **Input validation** and sanitization
- **Error handling** without information leakage

## 📈 **Analytics & Insights**

### **User Analytics:**

- **Progress tracking** across all 7 phases
- **Time investment** monitoring
- **Completion rates** and milestones
- **Achievement system** with unlockable badges

### **Assessment Analytics:**

- **Response analysis** and pattern recognition
- **Success probability** calculation
- **Entrepreneur archetype** determination
- **Personalized recommendations** based on progress

## 🚀 **Deployment**

### **🐳 Docker (Recommended - Production Ready)**

**Complete stack with PostgreSQL, Redis, Backend, and Frontend:**

```bash
# 1. Configure environment
cp .env.example .env
# Edit .env with your GROQ_API_KEY, SECRET_KEY, etc.

# 2. Start the stack
docker compose up -d --build

# 3. Check services
docker compose ps
```

**Services:**
- Frontend (nginx): http://localhost
- Backend API: http://localhost:5000 (health: /api/health)
- PostgreSQL: localhost:5432 (internal: postgres:5432)
- Redis: localhost:6379 (internal: redis:6379)

**Automations:**
- Database migrations run automatically on backend startup
- Health checks ensure dependency readiness
- Session caching via Redis (30 day TTL)
- Principles dataset caching (1-5 min TTL)

**SPA Routing:**
- Frontend uses BrowserRouter
- nginx.conf handles `try_files` fallback to index.html

**Useful Commands:**
```bash
# View logs
docker compose logs -f backend
docker compose logs -f frontend

# Restart services
docker compose restart backend

# Rebuild after code changes
docker compose build --no-cache backend
docker compose up -d

# Run migrations manually
docker exec changepreneurship-backend flask db upgrade

# Create test user (non-production with ENABLE_TEST_HELPERS=true)
docker exec changepreneurship-backend python seed_database.py

# Stop everything
docker compose down
```

### **☁️ Cloud Deployment**

- **Heroku / Render** – Use gunicorn + auto migrations (adapt entrypoint)
- **AWS/GCP** – Deploy container images or use managed services
- **Vercel/Netlify** – Frontend only (configure `VITE_API_BASE` to backend URL)

**Note:** Local venv development is deprecated. Use Docker for consistent environment.
	* Duplicate table errors -> confirm you are not invoking `db.create_all()` on Postgres (code already skips it). Remove any manual create scripts.
	* Connection refused -> check `DATABASE_URL`, Postgres running, and firewall/port 5432.

Summary: Outside Docker the only extra step vs. containers is to call `python migrate_upgrade.py` manually (the Docker entrypoint does this automatically). All other runtime behavior (CORS, caching, routes, migrations) is identical.

## 📝 **File Structure**

```
changepreneurship-final-package/
├── changepreneurship-backend/          # Flask Backend
│   ├── src/
│   │   ├── main.py                     # Main Flask application
│   │   ├── models/                     # Database models
│   │   │   ├── user.py                 # User model
│   │   │   └── assessment.py           # Assessment models
│   │   ├── routes/                     # API routes
│   │   │   ├── auth.py                 # Authentication endpoints
│   │   │   ├── assessment.py           # Assessment endpoints
│   │   │   └── analytics.py            # Analytics endpoints
│   │   └── static/                     # Frontend build files
│   ├── requirements.txt                # Python dependencies
│   └── venv/                          # Virtual environment
├── changepreneurship-enhanced/         # React Frontend
│   ├── src/
│   │   ├── components/                 # React components
│   │   │   ├── assessment/             # Assessment components
│   │   │   ├── auth/                   # Authentication components
│   │   │   ├── dashboard/              # Dashboard components
│   │   │   └── ui/                     # UI components
│   │   ├── contexts/                   # React contexts
│   │   │   ├── AuthContext.jsx         # Authentication state
│   │   │   └── AssessmentContext.jsx   # Assessment state
│   │   ├── services/                   # API services
│   │   │   └── api.js                  # Backend API client
│   │   ├── hooks/                      # Custom hooks
│   │   │   └── useAssessmentAPI.js     # Assessment API hook
│   │   ├── App.jsx                     # Main application
│   │   └── main.jsx                    # Application entry point
│   ├── package.json                    # Node.js dependencies
│   ├── vite.config.js                  # Vite configuration
│   └── dist/                          # Production build
└── README.md                          # This file
```

## 🎯 **Next Steps**

### **Immediate:**

1. **Test all 7 assessment phases** using direct URLs
2. **Verify user authentication** and session management
3. **Check database integration** and data persistence
4. **Review analytics dashboard** functionality

### **Production Deployment:**

1. **Configure production database** (PostgreSQL recommended)
2. **Set up environment variables** for sensitive data
3. **Configure domain and SSL** certificates
4. **Set up monitoring** and logging
5. **Implement backup strategy** for user data

### **Future Enhancements:**

1. **Email integration** for assessment results
2. **Payment processing** for premium features
3. **Mobile app** development
4. **Advanced analytics** and reporting
5. **Integration** with business tools and CRMs

## 📞 **Support**

This is an active entrepreneurship assessment platform codebase. Treat production readiness as evidence-based: run the tests, migrations, Docker checks, provider checks, privacy verification, and critical-path smoke test before deployment.

**Platform Status**: Partial verification recorded in `docs/FINAL_VERIFICATION_REPORT.md`
**Last Updated**: October 2025
**Version**: 2.1 (Docker, Redis Caching, Healthchecks)

---

Before real-world use, complete the remaining items in `docs/GOAL_COMPLETION_MATRIX.md` and `docs/FINAL_VERIFICATION_REPORT.md`.
