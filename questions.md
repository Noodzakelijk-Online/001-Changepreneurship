/format markdown

---

# Product & Technical Q&A

---

## 1. Assumptions — What are they and why do they matter?

**Što su?**
Assumptions (pretpostavke) su sve tvrdnje na kojima se temelji tvoj venture koje **još nisi provjerio stvarnim tržišnim podacima**. Primjeri:
- "Korisnici će platiti 29 EUR/mj za ovaj servis"
- "Moja ciljna skupina aktivno koristi LinkedIn"
- "Problem koji rješavam dovoljno boli da bi netko promijenio navike"

**Kako utječu na venture?**
Svaka Phase gate evaluacija provjerava je li ključna pretpostavka te faze testirana. Ako imaš nevalidiranu pretpostavku visokog rizika, to može **blokirati prolaz kroz fazu** ili smanjiti confidence score.

Tier ljestvica (od najjačeg prema najslabijeg):
1. `VERIFIED_FACT` — provjeren podatak iz primarnog istraživanja
2. `BEHAVIORAL_EVIDENCE` — korisnik je platio / naručio / koristio
3. `STRONG_VALIDATION` — više intervjua s jasnom potvrdom
4. `PARTIAL_VALIDATION` — neki, ali ne dovoljno snažni signali
5. `PROFESSIONAL_OPINION` — mišljenje stručnjaka iz domene
6. `WEAK_SIGNAL` — jedan razgovor, neformalna reakcija
7. `DESK_RESEARCH` — sekundarno istraživanje (izvještaji, studije)
8. `AI_RESEARCH` — AI je generirao tvrdnju — nikada nije market validation
9. `USER_BELIEF` / `HYPOTHESIS` — osnivač vjeruje, bez ikakve provjere

**Koji dokazi trebaju?**
Da bi pretpostavka prešla iz `HYPOTHESIS` u `VERIFIED_FACT`:
- Provedi 5–10 korisničkih intervjua (evidence type: `CUSTOMER_INTERVIEW`)
- Pokreni testnu prodaju / pre-order (evidence type: `PAYING_CUSTOMER`)
- Dodaj u Evidence Ledger → automatically se povežu s assumptions

**BUG (potvrđen): Pritisak na "Add Assumption" ništa ne sprema**
Uzrok: `AssumptionTrackerPage.jsx` koristi `apiService.get()` / `apiService.post()` koji **ne postoje** na ApiService klasi. Sve API pozive treba pisati kao `apiService.request(endpoint, { method, body })`. Ovo je prioritetan fix (vidjeti Tasks ispod).

---

## 2. AI Insights — Nikada se ne učitava / Groq tokeni

**Zašto ne radi?**
`LLMClient` (backend) defaultno koristi `GROQ_API_KEY` iz env varijable. Ako ključ nije postavljen ili je istekao, sve AI Insights pozive backend vraća grešku i frontend dobiva prazno stanje bez sadržaja.

**Slobodni LLM provideri (s redundancijom)**

| Provider | Model | Free tier | Limit |
|---|---|---|---|
| **Groq** | llama-3.3-70b-versatile | Da | 14.400 req/dan |
| **Google Gemini** | gemini-1.5-flash | Da | 1.500 req/dan |
| **Mistral** | mistral-7b / open-mixtral | Da | rate-limited |
| **Ollama** | llama3.2, phi4 (lokalno) | Da (self-hosted) | neograničeno |
| **Hugging Face Inference** | meta-llama / mistral | Da | rate-limited |

**Plan za redundanciju:**
1. `LLMClient` dobiva listu providera u prioritetnom redu (env: `LLM_PROVIDER_CHAIN=groq,gemini,mistral`)
2. Ako primarni vrati grešku ili timeout → automatski prelazi na sljedeći
3. Ollama kao lokalni fallback za dev/staging (0 troška, 0 rate limita)
4. Tasks ispod pokrivaju implementaciju.

---

## 3. Value Zone — Čemu služi? Da li je potrebna kao zasebna stranica?

**Što je?**
Value Zone prikazuje **mapping između validiranih dokaza i value proposition-a**. Konkretno:
- Svaki segment `ICP → Problem → Solution` je prikazan s evidence itemima koji ga potkrepljuju
- Pokazuje je li tvoja vrijednost stvarno potkrijepljena podacima ili samo teorijom
- Claim-level prikaz: "Korisnik X ima problem Y — dokaz: 3 intervjua, 1 paying customer"

**Razlika od Mind Map?**
- **Mind Map**: Vizualna eksploracija — slobodna, "divergentna" faza — istraživaš ideje i veze
- **Value Zone**: Validacijska faza — konvergentna — provjerava li stvarna evidencija tvoje hipoteze

**Treba li zasebna stranica?**
Da, ali treba **čišće UX**. Sada je previše slično Strategiji i Mind Mapu. Preporuka:
- Zadržati kao zasebnu stranicu ali preimenovati u **"Validation Map"** ili **"Evidence Map"**
- Jasno označiti što svaki claim znači (zeleno = validated, žuto = partial, crveno = hypothesis)
- Integrirati direktan link "Add Evidence" za svaki nepotvrđeni claim

---

## 4. Venture Environment — Što je? Razlika od Venture Profile?

**Što je?**
Venture Environment prati **operativnu infrastrukturu** tvog venturea:
- Dokumenti, SOP-ovi, ugovori (VOS DocumentRecord)
- Zadaci i procesi (TaskRecord)
- Metrics i KPI-ji (MetricRecord)  
- Rizici i odluke (RiskRecord, DecisionRecord)
- Ecosystem partneri (EvidenceLedgerEntry)

**Razlika od Venture Profile?**
- **Venture Profile** = IDEJA i hipoteze (problem statement, target user, value proposition, tip venturea)
- **Venture Environment** = OPERATIVNA stvarnost (što je izgrađeno, dokumentirano, automatizirano)

**Zašto smo ga izgradili?**
CEO dokument §6 — Phase 6 "Operating Environment": *"Entrepreneur must have documented systems, risk register, and operational capacity before external fundraising or scaling."* Venture Environment je ta Phase 6 radna površina.

**Treba li zasebna stranica?**
Da — ali UI je nedovoljno jasan. Treba prikazati **12 komponenti** (Venture Summary, Business Plan, Pitch Materials, Risk Register, itd.) s jasnim statusom svake. Sada se pri posjetu stranici dobiva 500 error (bug je lociran i fixan — `vr.venture_name` ne postoji, treba `vr.idea_raw`).

---

## 5. Dashboard — Previše noise, treba biti cockpit

**Problem:**
Dashboard trenutno prikazuje sve odjednom — dugačak scroll, previše sekcija, korisnik ne zna odakle krenuti.

**Preporuka — Cockpit model:**

```
┌─────────────────────────────────────────────────┐
│  VENTURE STATUS         NEXT REQUIRED ACTION     │
│  Phase 3 / VALIDATED    ► Add 2 customer interviews│
│                                                   │
│  READINESS SCORE  ████░░  62%  (+5 od prošlog)   │
├───────────────┬──────────────┬────────────────────┤
│  BLOCKERS (2) │  NEXT STEPS  │  EVIDENCE LEDGER   │
│  • No paying  │  1. Evidence │  7 items            │
│    customers  │  2. Phase 4  │  3 validated        │
│  • …          │              │  4 pending          │
└───────────────┴──────────────┴────────────────────┘
```

Ključni elementi na dashboard-u:
1. **Venture status** (faza, gate status)
2. **Jedno sljedeće potrebno djelovanje** — ne lista, nego jedna stvar
3. **Readiness score** s delta vs. prethodni tjedan
4. **Aktivni blockeri** (max 3 vidljiva)
5. **Brze akcije** (gumb: Add Evidence, Run Assessment, View Strategy)
6. **Engagement signal** (kada si zadnji put bio aktivan, koliko dana si na platformi)

Tasks za redesign su ispod.

---

## 6. Strategy Engine — Čemu služi? Razlika od Mind Map i Value Zone?

**Što je?**
Strategy Engine je **decision cockpit** — odgovara na pitanje: *"Što bih sada trebao raditi s obzirom na sve što znam?"*

Prikazuje:
- Gdje si na putu (journey stage, phase gates)
- Koji je preporučeni strateški smjer (Ops mode, Growth mode, Stabilization)
- Koje su ključne evidence sentences koje opravdavaju ili negiraju smjer
- Koje sljedeće akcije su predložene (s WHY i očekivanim efektom)
- Osjetljivost odluke — što se mijenja ako se promijeni ključna pretpostavka

**Razlike:**

| | Mind Map | Value Zone | Strategy Engine |
|---|---|---|---|
| **Svrha** | Istraži ideje | Validiraj pretpostavke | Donesi odluku |
| **Input** | Ti pišeš | Evidence iz ledgera | State + Evidence + Gates |
| **Output** | Vizualna mapa | Claim validation | Preporučena akcija |
| **Faza** | Rana (Phase 1–2) | Srednja (Phase 3–4) | Sva (kontinuirana) |

**Treba li zasebna stranica?**
Da — Strategy Engine je najvažnija stranica u aplikaciji. Ali trenutno se 500-ira (bug u importu fiksiran: `src.models.actions` → `src.models.user_action`). Treba i UI polish da jasno prikazuje decision path.

---

# Detaljni taskovi

---

## TASK-1 — Fix: Assumptions se ne mogu snimiti

### Problem
`AssumptionTrackerPage.jsx` koristi API helper metode koje **ne postoje** na ApiService klasi:
- `apiService.get(url)` — ne postoji
- `apiService.post(url, body)` — ne postoji
- `apiService.patch(url, body)` — ne postoji

Postoji jedino `apiService.request(endpoint, options?)` koji vraća `{ success: bool, data: any }`.
Kod zatim poziva `res.json?.()` na ovom objektu — metoda ne postoji, vraća `undefined`, pa uvjet `if (data?.assumption)` nikad ne prolazi. Korisnik vidi da se ništa nije dogodilo.

### Rješenje
Zamijeniti sve pogrešne API pozive s `apiService.request()` i promijeniti provjeru rezultata s `.json()` na `.data`.

### Implementacija — logika korak po korak

**1. Funkcija `load()` — dohvat liste**
```js
// BEFORE (nonfunctional):
const res = await apiService.get('/v1/vos/assumptions')
const data = await res.json?.()
if (Array.isArray(data?.assumptions)) { ... }

// AFTER:
const res = await apiService.request('/v1/vos/assumptions')
if (res.success && Array.isArray(res.data?.assumptions)) { ... }
setError(res.success ? null : (res.error || 'Could not load assumptions.'))
```

**2. Funkcija `handleAdd()` — kreiranje nove pretpostavke**
```js
// BEFORE (nonfunctional):
const res = await apiService.post('/v1/vos/assumptions', {
  assumption_text: newText.trim(),
  assumption_type: newType,
})
const data = await res.json?.()
if (data?.assumption) { ... }

// AFTER:
const res = await apiService.request('/v1/vos/assumptions', {
  method: 'POST',
  body: JSON.stringify({
    assumption_text: newText.trim(),
    assumption_type: newType,
  }),
})
if (res.success && res.data?.assumption) {
  setAssumptions(prev => [res.data.assumption, ...prev])
  setNewText(''); setShowAdd(false)
  setExpandedGroups(prev => ({ ...prev, [newType]: true }))
} else {
  // surface error to user, don't silently swallow
  setError(res.error || 'Could not save assumption.')
}
```

**3. Funkcija `handleStatusChange()` — promjena statusa**
```js
// BEFORE (nonfunctional):
const res = await apiService.patch(`/v1/vos/assumptions/${id}`, { status })
if (res.ok || res.status === 200) {
  const data = await res.json?.()
  setAssumptions(prev => prev.map(a => a.id === id
    ? (data?.assumption || { ...a, status }) : a))
}

// AFTER:
const res = await apiService.request(`/v1/vos/assumptions/${id}`, {
  method: 'PATCH',
  body: JSON.stringify({ status }),
})
if (res.success) {
  setAssumptions(prev => prev.map(a =>
    a.id === id ? (res.data?.assumption || { ...a, status }) : a))
}
```

**4. Funkcija `handleDelete()` — brisanje (već ispravno)**
```js
// Ovo je već ispravno, nema promjena:
await apiService.request(`/v1/vos/assumptions/${id}`, { method: 'DELETE' })
```

**5. Dodati error state u UI**
Kada `setError()` dobije vrijednost, prikazati crvenu obavijest ispod forme:
```jsx
{error && (
  <p className="text-xs text-red-400 mt-2" role="alert">{error}</p>
)}
```

Resetirati `error` na `null` na početku svake `handleAdd` i `load` akcije.

### Cilj i željeni rezultat
- Korisnik može upisati pretpostavku, odabrati tier, kliknuti "Add Assumption" — pretpostavka se pojavljuje u listi odmah
- Reload stranice pokazuje snimljenu pretpostavku (potvrda persistencije)
- Korisnik može kliknuti na CheckCircle → promjena statusa iz UNTESTED → TESTED → VALIDATED se sprema
- Korisnik može obrisati pretpostavku
- Ako API vrati grešku, korisnik vidi kratku poruku (ne "ništa se nije dogodilo")

### Što ne smije biti
- `apiService.get()` / `apiService.post()` / `apiService.patch()` ne smiju se koristiti nigdje u ovom fajlu
- `res.json?.()` pattern ne smije se koristiti — svaki API rezultat se čita kao `res.data`
- Tiho gutanje grešaka (`catch (_) {}` bez ikakve povratne informacije) nije prihvatljivo za add operaciju
- Ako API nije dostupan, stranica ne smije crashati — prikazati fallback error state

### Acceptance criteria
- [ ] Otvaram `/assumptions`, vidim praznu listu ili postojeće pretpostavke (ne bijeli ekran)
- [ ] Klikam "Add Assumption", upisujem tekst, klikam Save → pretpostavka se pojavljuje u listi bez reload-a
- [ ] Refresham stranicu → pretpostavka je i dalje tu
- [ ] Klikam CheckCircle na UNTESTED pretpostavci → badge se mijenja u "Tested"
- [ ] Klikam Validated / Invalidated → status se mijenja i vizualno prikazuje
- [ ] Klikam Trash → pretpostavka nestaje iz liste
- [ ] Ako API vrati 500, vidim "Could not save assumption." poruku, forma ostaje otvorena
- [ ] Nema JS console errora na ovoj stranici

### Definition of Done
- [ ] Svi `apiService.get/post/patch` pozivi zamijenjeni s `apiService.request`
- [ ] Error state prikazan korisniku za neuspješne operacije
- [ ] Backend API rute potvrđene da rade (GET/POST/PATCH/DELETE `/v1/vos/assumptions`)
- [ ] Playwright test prolazi: može dodati, promijeniti status i obrisati pretpostavku
- [ ] Guard test provjeren (249 passing, 0 failing)

---

## TASK-2 — Fix: AI Insights nikad ne učitava — LLM fallback chain

### Problem
`LLMClient` (backend) je konfiguriran s **jednim providerom** (defaultno Groq). Ako `GROQ_API_KEY` nije postavljen, istekao ili Groq vrati rate-limit/timeout:
1. `_generate_groq()` baca `RuntimeError("Missing GROQ_API_KEY environment variable")`
2. Gornji `generate()` hvata grešku, logira je, i **vraća prazan string** `""`
3. Svaki AI Insights endpoint dobiva prazan odgovor → frontend prikazuje blank page ili error
4. Nema automatskog ponovnog pokušaja s drugim providerom

### Rješenje
Dodati **fallback chain** u `generate()` metodu. Pokušavati providere redom dok jedan ne uspije. Konfigurirati se env varijablom `LLM_PROVIDER_CHAIN`.

### Implementacija — logika korak po korak

**Backend: `changepreneurship-backend/src/services/llm_client.py`**

```python
# 1. U __init__: čitati PROVIDER_CHAIN i per-provider ključeve
self.provider_chain = [
    p.strip()
    for p in os.getenv("LLM_PROVIDER_CHAIN", self.provider).split(",")
    if p.strip()
]
self.gemini_api_key = os.getenv("GEMINI_API_KEY", "")
self.mistral_api_key = os.getenv("MISTRAL_API_KEY", "")
self.ollama_url = os.getenv("OLLAMA_URL", "http://localhost:11434")
```

```python
# 2. Zamijeniti generate() dispatcher s iteracijom kroz chain:
def generate(self, prompt, system=None, options=None):
    # Cache check ostaje isti...

    last_error = None
    for provider in self.provider_chain:
        try:
            response = self._try_provider(provider, prompt, system, options)
            if response:
                self.cache.set(provider, self.model, prompt, system, response)
                self.audit_logger.log_response(...)
                return response
        except Exception as e:
            last_error = e
            logger.warning(f"[LLM] Provider '{provider}' failed: {e}. Trying next.")
            continue

    # Svi provideri su pali
    logger.error(f"[LLM] All providers failed. Last error: {last_error}")
    return ""  # ili raise ovisno o kontekstu

def _try_provider(self, provider, prompt, system, options):
    if provider == "groq":   return self._generate_groq(prompt, system, options)
    if provider == "gemini": return self._generate_gemini(prompt, system, options)
    if provider == "mistral":return self._generate_mistral(prompt, system, options)
    if provider == "ollama": return self._generate_ollama(prompt, system, options)
    if provider == "openai": return self._generate_openai(prompt, system, options)
    if provider == "mock":   return self._generate_mock(prompt, system, options)
    raise ValueError(f"Unknown provider: {provider}")
```

```python
# 3. Dodati _generate_gemini() metodu (Google Gemini Flash — besplatan tier)
def _generate_gemini(self, prompt, system, options):
    import urllib.request, json
    key = self.gemini_api_key
    if not key:
        raise RuntimeError("Missing GEMINI_API_KEY")
    url = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        f"gemini-1.5-flash:generateContent?key={key}"
    )
    parts = []
    if system:
        parts.append({"text": f"{system}\n\n{prompt}"})
    else:
        parts.append({"text": prompt})
    payload = json.dumps({"contents": [{"parts": parts}]}).encode()
    req = urllib.request.Request(url, data=payload,
          headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=self.timeout) as resp:
        data = json.loads(resp.read())
    return data["candidates"][0]["content"]["parts"][0]["text"].strip()
```

```python
# 4. Dodati _generate_mistral() metodu (Mistral free — open-mistral-7b)
def _generate_mistral(self, prompt, system, options):
    import urllib.request, json
    key = self.mistral_api_key
    if not key:
        raise RuntimeError("Missing MISTRAL_API_KEY")
    messages = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": prompt})
    payload = json.dumps({
        "model": "open-mistral-7b",
        "messages": messages,
        "max_tokens": self.max_tokens,
        "temperature": self.temperature,
    }).encode()
    req = urllib.request.Request(
        "https://api.mistral.ai/v1/chat/completions",
        data=payload,
        headers={"Content-Type": "application/json",
                 "Authorization": f"Bearer {key}"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=self.timeout) as resp:
        data = json.loads(resp.read())
    return data["choices"][0]["message"]["content"].strip()
```

**Docker-compose.yml — dodati env varijable:**
```yaml
# U backend environment sekciji:
- GEMINI_API_KEY=${GEMINI_API_KEY:-}
- MISTRAL_API_KEY=${MISTRAL_API_KEY:-}
- LLM_PROVIDER_CHAIN=${LLM_PROVIDER_CHAIN:-groq,gemini,mistral}
- OLLAMA_URL=${OLLAMA_URL:-http://host.docker.internal:11434}
```

**Dodati health check endpoint:**
```
GET /api/v1/llm/status
→ { providers: { groq: bool, gemini: bool, mistral: bool }, active_provider: str }
```

**Frontend: `AIInsightsPage.jsx`**
- Kada API vrati prazan odgovor ili error: prikazati banner "AI Insights su privremeno nedostupni. Pokušaj ponovo za nekoliko minuta."
- Prikazati "Retry" gumb koji ponovo poziva endpoint
- Ako postoji cache iz prethodnog uspješnog zahtjeva: prikazati stare uvide s "Generated X hours ago" labelom

### Cilj i željeni rezultat
- AI Insights se učitavaju čak i ako Groq API nije dostupan
- Automatski prelazak na Gemini Flash (free tier, 1.500 req/dan) ili Mistral ako Groq pada
- Korisnik nikad ne vidi blank page samo zbog API ključa
- Backend logira koji provider je koristio za svaki poziv (audit trail)
- Za dev/lokalno: Ollama kao nulti-trošak fallback

### Što ne smije biti
- AI provider ne smije utjecati na determinističke logike (gate evaluacija, score izračun) — LLM je samo za tekstualne uvide
- Ne smije se cachirati grešku — samo uspješni odgovori idu u cache
- Fallback ne smije izazivati kašnjenje duže od `LLM_FALLBACK_TIMEOUT_SECONDS` (default 10s) po provideru
- Gemini/Mistral API ključ ne smije biti hardkodiran — uvijek iz env varijable
- Mock provider (`mock-*` prefix) nikad ne smije biti aktivan u produkciji

### Acceptance criteria
- [ ] Postavljam `GROQ_API_KEY=invalid` u env → AI Insights se učitava koristeći Gemini
- [ ] Postavljam i `GEMINI_API_KEY=invalid` → koristi Mistral
- [ ] Postavljam sve na invalid → vidim "AI Insights unavailable" banner, ne blank page
- [ ] Backend log prikazuje koji provider je koristio za svaki poziv
- [ ] `GET /api/v1/llm/status` vraća status svakog providera
- [ ] `LLM_PROVIDER_CHAIN=groq,gemini,mistral` env varijabla kontrolira redoslijed
- [ ] Nema hardkodiranih API ključeva u kodu

### Definition of Done
- [ ] `_generate_gemini()` i `_generate_mistral()` implementirane i testirane ručno
- [ ] `generate()` iterira kroz `provider_chain`, logira fallback pokušaje
- [ ] `GET /api/v1/llm/status` endpoint postoji i vraća ispravan status
- [ ] `docker-compose.yml` ima sve nove env varijable (s praznim defaultom)
- [ ] Frontend pokazuje graceful degradation kad svi provideri padnu
- [ ] Guard test za novi endpoint dodan
- [ ] Playwright test: otvoriti AI Insights, vidjeti sadržaj (ne blank)

---

## TASK-3 — Dashboard cockpit redesign

### Problem
`UnifiedDashboard.jsx` (1052 linije) prikazuje sve istovremeno: faze, metrike, pending akcije, runway, AI uvide, VentureGuidancePanel, PostJourney panel, ChangeImpact banner — sve jedno ispod drugog u dugačkom scrollu. Korisnik mora skrolati daleko da nađe što treba napraviti. Nema jasne vizualne hijerarhije.

### Rješenje
Reorganizirati dashboard u **cockpit layout** — sve kritično na jednom ekranu bez skrolanja, s jasnom vizualnom hijerarhijom. Svi existirajući API pozivi ostaju isti, samo renderiranje se reorganizira.

### Implementacija — logika korak po korak

**Datoteka:** `changepreneurship-enhanced/src/components/dashboard/UnifiedDashboard.jsx`

**Layout struktura (4 zone):**

```
┌────────────────────────────────────────────────────┐
│  ZONA 1: STATUS BAR (top, 1 red)                   │
│  Venture name · Phase N · Gate badge · Score ██ 62%│
├──────────────────┬────────────────┬────────────────┤
│  ZONA 2:         │  ZONA 3:       │  ZONA 4:       │
│  NEXT ACTION     │  BLOCKERS      │  QUICK ACTIONS │
│  (1 item, large) │  (max 3 items) │  3 gumba       │
│                  │                │                │
│  Why now? text   │  [+ show more] │  + Evidence    │
│                  │                │  ▶ Assessment  │
│                  │                │  ⚡ Strategy   │
├──────────────────┴────────────────┴────────────────┤
│  ZONA 5: SEKUNDARNE INFO (collapsible)             │
│  Readiness trend (sparkline) · Evidence count     │
│  Runway · Recent activity                         │
└────────────────────────────────────────────────────┘
```

**Zona 1 — Status Bar:**
- Prikazati: `venture.idea_raw || 'Your Venture'` (skraćeno na 40 znakova)
- `Phase {state.current_phase}` badge
- Gate status badge: `IN_PROGRESS` / `VALIDATED` / `BLOCKED` (boje: žuta/zelena/crvena)
- Readiness score progres bar: `{state.readiness_score}% (+{delta})` — koristiti `state.current_readiness_score` i `state.readiness_delta_vs_prev` iz `/v1/metrics/user-progress`

**Zona 2 — Next Action (jedno, najveće):**
- Koristiti `state.next_required_action` iz VentureStateContext
- Prikazati: `title`, `why_now` (ispod, manja slova), gumb "Do this now →" koji vodi na `url`
- Ako nema akcije: "No blockers. You're on track." s Zap ikonom

**Zona 3 — Blockers (max 3 vidljiva):**
- Iterirati kroz `state.blockers || []`, prikazati prvih 3
- Svaki blocker: kratki tekst + ikona
- Ako ih ima više od 3: `+ {n-3} more` link koji expand-a ostatak
- Ako nema blockera: `` zelena kljukica + "No active blockers"

**Zona 4 — Quick Actions (uvijek vidljivi):**
```jsx
<Link to="/evidence-ledger">+ Add Evidence</Link>
<Link to="/assessment">▶ Run Assessment</Link>
<Link to="/strategy-engine">⚡ Strategy</Link>
```

**Zona 5 — Sekundarne informacije (defaultno sklopljene na mobilnom):**
- Readiness sparkline (mini grafikon zadnjih 30 dana)
- Evidence ledger summary: `{total} items · {validated} validated`
- Runway months (ako postoji)
- "Last active X days ago" signal

**Što ukloniti ili premjestiti:**
- `PlatformIntelligencePanel` → premjestiti na `/ai-insights` stranicu, maknuti s dashboarda
- `VentureGuidancePanel` → maknuti s dashboarda (prepun teksta, ne prikazuje akciju)
- Dugačke Phase progress liste → premjestiti u `/assessment` stranicu
- `PostJourneyPanel` → prikazati samo ako `journey_stage === 'POST_JOURNEY'`

### Cilj i željeni rezultat
- Na 1440px ekranu, sve kritično vidljivo bez skrolanja
- Korisnik u <3 sekunde vidi: gdje je, što treba napraviti, koliki mu je score
- Mobile (375px): zona 2, 3, 4 složene vertikalno, svaka potpuno vidljiva
- Dashboard se učitava <2s (nema novih API poziva, samo reorganizacija rendera)

### Što ne smije biti
- Dashboard ne smije dodavati nove API pozive — sve koristiti iz već postojećih hookova
- `PlatformIntelligencePanel` ne smije biti na dashboardu (duplira AI Insights stranicu)
- Smije prikazivati **najviše jednu** "Next Action" sekciju — ne listu akcija
- Readiness score ne smije biti prikazan bez delta vrijednosti (trebamo kontekst promjene)
- Zona 2 ne smije biti prazna — ako nema `next_required_action`, prikazati fallback tekst

### Acceptance criteria
- [ ] Na 1440px, dashboard je vidljiv u cijelosti bez vertikalnog skrolanja
- [ ] Prikazuje se točno jedna "Next Action" s `why_now` tekstom
- [ ] Blockers lista prikazuje max 3 s "show more" toggleom
- [ ] Quick Actions gumbi su vidljivi (Evidence, Assessment, Strategy)
- [ ] Readiness score prikazan s delta (npr. "+5 vs prošlog tjedna")
- [ ] Mobile (375px): sve zone se vide, nema horizontalnog overflow-a
- [ ] PostJourneyPanel se prikazuje SAMO ako `journey_stage === 'POST_JOURNEY'`
- [ ] Dashboard se učitava u <2s (mjereno u Network tabu)

### Definition of Done
- [ ] `UnifiedDashboard.jsx` reorganiziran u 4 zone
- [ ] `PlatformIntelligencePanel` maknut s dashboarda
- [ ] `VentureGuidancePanel` maknut s dashboarda
- [ ] Playwright screenshot test na 1920, 1440, 1366, 375px prolazi
- [ ] Playwright test: u <3s vidi se "Next Action" sadržaj (ne loading spinner)
- [ ] Sve existirajuće Playwright test suite prolaze (249 guard + all-clicks)

---

## TASK-4 — Value Zone: UX clarification (Validation Map)

### Problem
`ValueZonePage.jsx` prikazuje "Value Zone" bez jasnog objašnjenja što to znači. Vizualno je slično Strategy Engine-u. Korisnici ne razumiju razliku. Nije jasno zašto bi koristili ovu stranicu umjesto Strategy Engine-a ili Mind Mape. Nema jasnog CTA za pretpostavke koje nemaju dokaze.

### Rješenje
Clarify svrhu stranice putem:
1. Jasnog naslova + podnaslov koji objašnjava u jednoj rečenici
2. Vizualne diferencijacije od Strategy Engine-a (boja, layout)
3. Svaki claim card prikazuje evidence gap — "Nemaš dokaza za ovu tvrdnju → Dodaj evidence"
4. Filtri: Show All / Validated / Missing Evidence / Invalidated

### Implementacija — logika korak po korak

**Datoteka:** `changepreneurship-enhanced/src/pages/ValueZonePage.jsx`

**1. Header sekcija — dodati onboarding copy:**
```jsx
<div className="bg-indigo-950/30 border border-indigo-500/20 rounded-xl p-4 mb-6">
  <h2 className="text-sm font-semibold text-indigo-300 uppercase tracking-wider">
    Validation Map
  </h2>
  <p className="text-sm text-gray-400 mt-1">
    This page shows whether your evidence supports your value proposition claims.
    Claims without evidence are hypotheses — not facts.
  </p>
</div>
```

**2. Filter bar — iznad liste claim-ova:**
```jsx
const FILTERS = ['all', 'validated', 'missing_evidence', 'invalidated']
const [activeFilter, setActiveFilter] = useState('all')
```
Filter logika: `missing_evidence` = evidenceCount === 0, `validated` = tier >= PARTIAL_VALIDATION, `invalidated` = assumption status === INVALIDATED.

**3. Svaki claim card — dodati evidence gap indicator:**
```jsx
// Prikazati broj evidence itema za svaki claim
// Ako evidenceCount === 0:
<div className="bg-red-950/20 border border-red-500/20 rounded-lg p-3 mt-2">
  <p className="text-xs text-red-400">
    ⚠ No evidence — this is a hypothesis
  </p>
  <Link to="/evidence-ledger" className="text-xs text-cyan-400 hover:text-cyan-300">
    Add evidence →
  </Link>
</div>

// Ako evidenceCount > 0 ali tier < STRONG_VALIDATION:
<p className="text-xs text-yellow-400">
  Partial validation — needs stronger evidence
</p>
```

**4. Badge clarification — claim_label mora biti vidljiv:**
Svaki evidence item koji je linkovan sa claimom treba prikazivati `claim_label` prominentno (ne samo kao mali badge).

**5. Distinction from Strategy Engine — vizualna diferencijacija:**
- Koristiti indigo/violet paletu (Strategy Engine koristi plavo-zelenu)
- Prikazati "Claim → Evidence" flow (ne "Decision → Action" flow)
- Tagline u headeru: *"What do you know vs. what do you believe?"*

### Cilj i željeni rezultat
- Korisnik koji dođe na ovu stranicu za 5 sekundi razumije: "Ovo mi pokazuje što je dokazano, a što nije"
- Claims bez dokaza su vizualno istaknuti (crveni border, CTA za dodavanje)
- Filter "Missing Evidence" odmah pokazuje što treba raditi
- Jasna razlika između Value Zone (što znaš) i Strategy Engine (što trebaš napraviti)

### Što ne smije biti
- Stranica ne smije biti duplikat Strategy Engine-a
- Claim ne smije biti prikazan kao "Validated" ako nema niti jednog evidence itema (bez obzira na AI generiran sadržaj)
- AI Research tier (`AI_RESEARCH`) nikada ne smije biti prikazan kao "Validated" — uvijek "AI Research — not market validation"
- Ne smije biti prazna stranica za nove korisnike — prikazati "No claims yet. Complete Phase 2 to generate your value proposition."

### Acceptance criteria
- [ ] Header prikazuje "Validation Map" title i jednu rečenicu opisa
- [ ] Filter bar radi: All / Validated / Missing Evidence / Invalidated
- [ ] Claims bez dokaza imaju crveni indicator + "Add evidence →" link
- [ ] Claims s `AI_RESEARCH` tierom prikazuju upozorenje "AI Research — not market validation"
- [ ] Stranica nema prazan content za novog korisnika (prikazuje onboarding card)
- [ ] `data-testid="claim-evidence-item"` prisutan na svakom evidence itemu (guard test)

### Definition of Done
- [ ] Onboarding banner dodan
- [ ] Filter bar implementiran i funkcionalan
- [ ] Evidence gap indicator na svakom claim cardu
- [ ] Vizualna diferencijacija od Strategy Engine-a (indigo paleta)
- [ ] Playwright test: filtrirati "Missing Evidence" → vidi CTA za dodavanje evidence-a
- [ ] Guard tests: 249 passing, 0 failing

---

## TASK-5 — Venture Environment: fix + UI clarification

### Problem
1. **BUG (fixan u kodu):** `phase6.py` koristio `vr.venture_name` i `vr.idea_description` koji ne postoje na `VentureRecord` modelu → 500 error. Replacano s `vr.idea_raw`.
2. **UI problem:** Stranica ne objašnjava što je "Venture Environment" niti zašto postoji. Korisnik ne zna što su "12 component modules".
3. **UX problem:** Module kartice nemaju jasne upute što napraviti ako je status `MISSING`.

### Rješenje
1. Potvrditi da je backend fix deployiran (rebuild)
2. Dodati onboarding kopiju na stranicu
3. Poboljšati module kartice s jasnim "šta nedostaje i kako to popraviti" uputama

### Implementacija — logika korak po korak

**Datoteka:** `changepreneurship-enhanced/src/pages/VentureEnvironmentPage.jsx`

**1. Onboarding banner:**
```jsx
<div className="bg-amber-950/20 border border-amber-500/20 rounded-xl p-4 mb-6">
  <h2 className="text-sm font-semibold text-amber-300">
    Venture Operating Environment
  </h2>
  <p className="text-sm text-gray-400 mt-1">
    This is your operational workspace — documents, systems, metrics, and
    infrastructure you've built. Required before Phase 7 (external readiness).
  </p>
  <p className="text-xs text-gray-500 mt-2">
    CEO Document §6 — "Entrepreneur must have documented systems and operational
    capacity before external fundraising."
  </p>
</div>
```

**2. Module kartica — poboljšano za MISSING status:**
```jsx
// Svaka module kartica dobiva "Why missing" i konkretnu akciju:
{module.status === 'MISSING' && (
  <div className="mt-2 text-xs text-red-400">
    {module.missing_because || 'Complete required phases to unlock this module.'}
  </div>
)}
{module.action && module.status !== 'COMPLETE' && (
  <Link
    to={module.action.url}
    className="mt-2 inline-flex items-center gap-1 text-xs text-cyan-400 hover:text-cyan-300"
  >
    {module.action.label} <ArrowRight className="h-3 w-3" />
  </Link>
)}
```

**3. Status badge boje:**
- `COMPLETE` → zeleni border + zeleni badge
- `APPROVED` → emerald bold border
- `PARTIAL` → žuti border
- `MISSING` → crveni border + crveni badge
- `BLOCKED` → sivi border + lock ikona

**4. Progress indicator — koliko od 12 modula je Complete:**
```jsx
const completeCount = modules.filter(m => m.status === 'COMPLETE' || m.status === 'APPROVED').length
// Prikazati: "{completeCount}/12 modules complete"
```

**5. Confirm backend fix:**
Rebuild backend i verificirati da `GET /api/v1/venture-environment/workspace` vraća 200.

### Cilj i željeni rezultat
- Korisnik koji dođe na stranicu odmah razumije: "Ovo je infrastruktura mog venturea"
- MISSING moduli prikazuju jasno što treba napraviti i link za to
- Nema 500 errora
- Progress indikator motivira korisnika (npr. "7/12 modules complete")

### Što ne smije biti
- Stranica ne smije biti kopija Venture Profile-a
- Module status ne smije biti uvijek "MISSING" za korisnike koji su prošli Phase 6
- Ne smije se prikazivati "venture_name" tekst koji ne postoji na VentureRecord modelu
- Backend ne smije vraćati 500 za korisnike koji nemaju VentureRecord (prikazati empty state)

### Acceptance criteria
- [ ] `GET /api/v1/venture-environment/workspace` vraća 200 (ne 500)
- [ ] Onboarding banner prikazan na vrhu stranice
- [ ] MISSING moduli prikazuju `missing_because` tekst i akcijski link
- [ ] Status badge boje su konzistentne (zelena/žuta/crvena)
- [ ] Progress counter prikazuje koliko od 12 modula je Complete
- [ ] Novi korisnik (bez VentureRecord) vidi empty state, ne blank/error page

### Definition of Done
- [ ] Backend rebuild s fixom `vr.idea_raw`
- [ ] Frontend onboarding banner implementiran
- [ ] Module status badge boje konzistentne
- [ ] Playwright test: navigirati na `/venture-environment`, viditi sadržaj bez 500
- [ ] All-clicks test prolazi za venture-environment (AQ-1 + AQ-2)

---

## TASK-6 — Strategy Engine: UI clarity + reliable loading

### Problem
1. **BUG (fixan):** Krivi importi u `venture_cockpit.py` (`src.models.evidence_ledger` i `src.models.actions`) uzrokovali 500 error. Fixano na `src.models.ecosystem` i `src.models.user_action`.
2. **UI problem:** Korisnik koji otvori Strategy Engine ne razumije odmah što gleda — nema jasnog naslova, nema objašnjenja zašto je određeni mode preporučen.
3. **UX problem:** `evidence_with_claims` sekcija je zakopana daleko ispod, korisnik je ne vidi.

### Rješenje
1. Potvrditi backend fix (rebuild + test)
2. Dodati "Decision Cockpit" header s kratkimm objašnjenjem
3. Poboljšati "Strategic Mode" badge — uvijek vidljiv na vrhu s 3 razloga zašto
4. Evidence panel — premjestiti "Claims" iznad "Sentences"

### Implementacija — logika korak po korak

**Datoteka:** `changepreneurship-enhanced/src/pages/StrategyEnginePage.jsx`

**1. Header s jasnom namjenom:**
```jsx
<div className="mb-6">
  <h1 className="text-2xl font-bold text-white">Strategy Engine</h1>
  <p className="text-sm text-gray-400 mt-1">
    Synthesises your evidence, phase gates, and venture state into a
    recommended next decision. Updated when you add evidence or complete phases.
  </p>
</div>
```

**2. Strategic Mode card — prikazati na vrhu, uvijek vidljiv:**
```jsx
<div data-testid="strategic-mode-card" className="bg-blue-950/30 border border-blue-500/20 rounded-xl p-5 mb-6">
  <div className="flex items-center justify-between">
    <div>
      <p className="text-xs text-blue-400 uppercase tracking-wider">Strategic Mode</p>
      <p className="text-2xl font-bold text-white mt-1">{data.strategic_mode_label}</p>
    </div>
    <Badge>{data.journey_stage}</Badge>
  </div>
  {/* "Why this mode?" — expandable */}
  <details className="mt-4">
    <summary className="text-sm text-gray-400 cursor-pointer hover:text-white">
      Why this mode?
    </summary>
    <ul className="mt-2 space-y-1">
      {data.why_this_mode?.slice(0, 3).map((reason, i) => (
        <li key={i} className="text-sm text-gray-300 flex gap-2">
          <span className="text-blue-400">→</span> {reason}
        </li>
      ))}
    </ul>
  </details>
</div>
```

`why_this_mode` niz se gradi na backendu iz: aktivnih blockera, evidence sente, gate statusa. Ako ne postoji u API odgovoru, sagraditi ga na frontendu iz dostupnih podataka (`state.blockers`, `state.phase_gates`).

**3. Next Action — uvijek prvi ispod Strategic Mode:**
```jsx
{data.next_action && (
  <div data-testid="strategy-next-action" className="...">
    <p className="font-semibold text-white">{data.next_action.title}</p>
    <p className="text-sm text-gray-400 mt-1">{data.next_action.why_now}</p>
    <p className="text-xs text-gray-500 mt-2">
      Expected effect: {data.next_action.expected_effect}
    </p>
    <Link to={data.next_action.url}>Do this now →</Link>
  </div>
)}
```

**4. Evidence claims — premjestiti iznad Evidence Sentences:**
`EvidencePanel` s `withClaims` prop prikazivati PRIJE `evidence_sentences` liste.

**5. Sensitivity section — collapsible, ispod svega:**
Premjestiti "What changes if..." sekciju u `<details>` accordion na dnu stranice. Nije kritična informacija za initial view.

### Cilj i željeni rezultat
- Korisnik koji otvori Strategy Engine u 5 sekundi vidi: koji mode je preporučen, zašto, i što treba napraviti
- Nema 500 errora (bug fixan)
- Evidence claims su vidljivi bez dugog skrolanja
- "Why this mode?" objašnjava logiku korisnicima koji ne razumiju domensku terminologiju

### Što ne smije biti
- AI ne smije generirati strateški mode — uvijek iz determinističke logike (VentureStateService)
- "Why this mode?" ne smije sadržavati halucinirani sadržaj — samo činjenice iz state objekta
- Evidence claims ne smiju prikazivati `AI_RESEARCH` tier kao "validated evidence"
- Strategy Engine ne smije biti kopija Value Zone/Mind Mape

### Acceptance criteria
- [ ] `GET /api/v1/venture/strategy` vraća 200 (ne 500)
- [ ] Header s opisom stranice vidljiv pri učitavanju
- [ ] Strategic Mode card vidljiv odmah (ne na dnu stranice)
- [ ] "Why this mode?" accordion prikazuje 3 razloga bazirana na state podacima
- [ ] Next Action sekcija ima `data-testid="strategy-next-action"`
- [ ] Evidence claims (`claim-evidence-item`) vidljivi bez dugog skrolanja
- [ ] Nema duplikata "Next Action" panela na stranici

### Definition of Done
- [ ] Backend rebuild s importfix-om
- [ ] `GET /api/v1/venture/strategy` potvrđen kao 200
- [ ] Header i Strategic Mode card implementirani
- [ ] Playwright all-clicks test prolazi za strategy-engine (AQ-1, AQ-2-2)
- [ ] Guard tests: 249 passing, 0 failing
- [ ] Screenshot test na 1440px pokazuje Strategic Mode card vidljiv bez skrolanja

---

## Prioritetni redoslijed dostave

| # | Task | Prioritet | Procijenjeno |
|---|------|-----------|--------------|
| 1 | TASK-1 Assumptions save fix | P0 — blocker | 1–2h |
| 2 | TASK-2 LLM fallback chain | P0 — critical | 3–4h |
| 3 | TASK-5 Venture Environment fix + UI | P1 | 2h |
| 4 | TASK-6 Strategy Engine clarity | P1 | 2h |
| 5 | TASK-3 Dashboard cockpit redesign | P1 | 4–6h |
| 6 | TASK-4 Value Zone clarification | P2 | 2h |

TASK-1 i TASK-2 su blokirajući bugovi i moraju ići prvi. TASK-5 i TASK-6 su u bloku jer se backend fix mora deployati. TASK-3 je najveći zahvat i može ići paralelno sa TASK-4 nakon bugova.


