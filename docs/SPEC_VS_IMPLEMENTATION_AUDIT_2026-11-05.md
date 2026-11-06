# Dokument naspram stvarne implementacije — 5. novembar 2026.

Analiziran checkout: `4ef8679812bb3096c941c3996a62f2f30d4f49f1`.
Glavni izvor: `FULL - CHANGEPRENEURSHIP PLATFORM (1).txt`, svih 14 sekcija, 22.856 redova. Za čitanje je napravljena privremena kopija bez suvišnih razmaka i praznih redova; sadržaj nije skraćen. Reference § u ovom izveštaju označavaju odeljke originalnog dokumenta.

Tokom završne provere pojavila se nezavisna lokalna izmena `Dockerfile`-a (`brotli` 1.2.0 → 1.2.1). Audit je nije napravio niti menjao; ne rešava ovde navedene probleme. Hash-evi ključnih pregledanih fajlova zabeleženi su uz dokaze.

## Zaključak

Postoji značajna implementacija vođenog venture-building sistema: sedam faza, procena spremnosti, dokazi, blokade, Venture State, 44 komponente, matrica osnivača, odobravanje akcija, evidencija izvršavanja, billing i privatnost. To je više od upitnika ili generatora poslovnog plana.

**Implementacija ipak ne ispunjava ceo dokument i ovaj checkout ne može da se smatra potvrđenim produkcionim proizvodom.** Najvažnije razlike su greške u usmeravanju ozbiljnih rizika, nepovezani tokovi verifikacije i spoljnog izvršavanja, delimična implementacija pune taksonomije i novi VA modul koji prikazuje neizmerene rezultate kao proverene. Novi VA modul takođe uvodi probleme autentikacije, zavisnosti i integracije sa frontend-om.

Ne navodim procenat završenosti: broj ekrana, servisa ili testova nije pouzdana mera ispunjenosti ovakvog dokumenta. Posebno razlikujem implementiran kod, reprodukovanu grešku, nedostajući tok i ponašanje koje zahteva proveru u ciljnom okruženju.

## Metod i granice dokaza

- Pročitan je ceo dokument u podeljenom pregledu, uključujući kritične §3.4, §4.5, §13.1 i §13.2. Pregledane su i projektne instrukcije i registar naknadno potvrđenih zahteva u `docs/PRODUCT_RELEASE_PLAN.md`.
- Provereni su frontend pozivi i obrada odgovora, registracija API ruta, poslovna pravila, modeli, čuvanje stanja, radnici i Docker konfiguracija. Nalazi se oslanjaju na trenutni kod; stari audit izveštaji nisu tretirani kao nov rezultat testiranja.
- Izvršeno je **20 izolovanih provera** stvarnog Python koda i ugovora izvornog koda. To nisu 20 nezavisnih sistemskih grešaka: više provera dokazuje različite primere istog problema. Rezultati i ponovljiva skripta nalaze se u [evidence/spec-audit/2026-11-05](evidence/spec-audit/2026-11-05/).
- Provere ne pokreću aplikaciju, bazu, skenere, instalacije, mrežne pozive ili self-heal. Neuspeh komandnog alata je simuliran; ORM tip za čisti routing test je zamenjen minimalnim tipom. Izvršava se stvarna logika pravila. Na host Python-u 3.9 anotacije su odložene samo u memoriji radi kompatibilnosti sa novijim sintaksnim tipovima projekta.
- Ovde nema dostupnog Node runtime-a, instaliranog frontend dependency graph-a ni backend pytest/Flask/SQLAlchemy okruženja. Zato nisu potvrđeni kompletan build, pytest, browser E2E, PostgreSQL konkurentnost, restore, stvarni AI, plaćanja ili isporuka spoljnim primaocima. To nije dokaz da svaki od tih tokova ne radi; to je granica ove verifikacije.
- Ovo je pregled svih produktnih oblasti i važnih tokova, a ne tvrdnja da je svaki red izvornog koda formalno verifikovan. Menjani su samo audit dokumenti i prateći dokazi.

## 1. Konkretne greške, po prioritetu

### A01 — Kritično: dijagnostičke rute nemaju proveru validne sesije

**Očekivanje:** privatni podaci i spoljne/operativne akcije dostupni su samo odgovarajućem korisniku uz potrebna odobrenja (§7, §12, §13.2).

**Kod:** [system_diagnostics.py](../changepreneurship-backend/src/routes/system_diagnostics.py) registruje rute za status, rezultate, host resurse, skeniranje i self-heal bez `verify_session_token()` ili administratorske provere. Blueprint je bezuslovno registrovan u `src/main.py:97,233`. Globalni `api_policy.py:143` proverava samo prisustvo tokena; `utils/auth.py:6` izričito ne proverava identitet pri čitanju tokena.

**Posledica:** proizvoljan neprazan bearer prolazi globalni guard, nakon čega dijagnostička ruta nema dalju autentikaciju. Time su dostupni pokretanje procesa, čitanje zajedničkih izveštaja i host telemetrije, a u self-heal režimu i pokušaj izmene frontend izvora preko ESLint `--fix`. Ovo je dokazano pregledom toka i izolovanim izvršavanjem stvarnog guarda sa nevalidnim tokenom, ne HTTP napadom na server.

**Popravka:** validacija sesije plus posebna operaterska autorizacija pre bilo kakvog rada; operativne alate izdvojiti iz običnog founder API-ja. Testirati odsutan, nevalidan, istekao i običan korisnički token. Postojeći `test_system_diagnostics.py:8` uključuje `TESTING=True` i očekuje anonimni uspeh, što prikriva ovu granicu.

### A02 — Blokada čistog startupa: obavezan `psutil` nije u dependency manifestima

[speed_profilers.py:20](../changepreneurship-backend/src/services/scanner_engine/speed_profilers.py) bezuslovno importuje `psutil`; do tog importa se dolazi pri učitavanju `main.py`, preko diagnostics/orchestrator modula. Paket nije naveden u `requirements*.txt` ni `constraints*.txt`.

Dockerfile instalira zaključane zahteve u čist image. Prema tom import lancu, image bez dodatno prisutnog paketa ne može da učita aplikaciju. Puni Docker build nije pokrenut ovde; **nedostatak zavisnosti i bezuslovni import jesu potvrđeni**, a ne nova zabeležena produkciona havarija.

**Popravka:** uskladiti manifest/constraints i dokazati čist build i startup. Opcioni dijagnostički modul ne treba da obori osnovnu aplikaciju zbog odsutnog profilera.

### A03 — Visoko: ozbiljni nivoi rizika ispadaju iz routing pravila

Dokument zahteva da finansijska i lična stabilnost imaju prednost nad normalnim napredovanjem (§3.4, §4.2–4.5).

[path_decision_engine.py:398](../changepreneurship-backend/src/services/path_decision_engine.py) obrađuje ličnu stabilnost `==5`, finansije `==4`, zatim oba `==3`. Izostaju **finansije `==5`** i **lična stabilnost `==4`**. To su stvarne vrednosti koje Phase 1 emituje, ne nevažeći test ulazi.

Izolovano izvršavanje:

| Ulaz | Rezultat stvarnog engine-a | Očekivani smisao |
|---|---|---|
| Bez prihoda + visok dug + izdržavana lica; stvarni `FINANCIAL_CRISIS`, nivo 5 | `CONTINUE`, `allowed_actions=['all_actions']`, bez blokiranih akcija | Finansijska stabilizacija/podrška, bez rizičnog nastavka |
| Lična nestabilnost nivoa 4, bez drugih problema | `CONTINUE`, `all_actions` | Ograničen, rasterećen tok sa jasnim uslovima oporavka |

`phase1_rule_engine.py:147` pravilno proizvodi finansijski hard stop; greška nastaje u drugom engine-u koji ga tumači. **Ovo nije dokaz univerzalnog zaobilaženja svih izvršnih blokada:** `VentureStateService._get_routing_decision` i fazni/action guardovi imaju zasebne zaštite. Jeste potvrđena opasna nedoslednost odgovora i preporuke.

**Popravka:** jedinstveno tumačenje nivoa 0–5, očuvanje najstrožeg blokera i testovi kroz pravi API i canonical state, ne samo pojedinačne funkcije.

### A04 — Visoko: neocenjena tržišna spremnost ruši routing

Phase 1 namerno ostavlja `market_validity_level=None` dok ne postoje dokazi iz kasnijih faza. `FounderReadinessProfile.to_dict()` prenosi tu vrednost; `resolve_persisted_venture_readiness()` ne dodaje lažni rezultat kada izveštaj ne postoji.

Ali [path_decision_engine.py:548](../changepreneurship-backend/src/services/path_decision_engine.py) radi `int(founder_profile.get('market_validity_level', 0))`. Prisutan ključ sa `None` daje `TypeError`. Reprodukovano u stvarnom engine-u. Ako nijedna ranija grana ne vrati odluku, `/routing/evaluate` hvata grešku i vraća 500 (`routes/routing.py:167`).

**Popravka:** neocenjeno stanje obraditi eksplicitno, bez poistovećivanja sa zdravom ili neuspešnom procenom; proveriti sve nullable dimenzije kroz kompletan tok.

### A05 — Visoko: novi VA frontend ne poštuje ugovor API servisa

Dve odvojene greške u [VADashboardPage.jsx](../changepreneurship-enhanced/src/pages/VADashboardPage.jsx):

1. Pozivi od `:51` šalju `/api/v1/...`; `services/api.js:13` već podrazumeva `/api`, a `:266` samo spaja stringove. Dobija se **`/api/api/v1/...`**.
2. Servis na `api.js:215` vraća `{success, data}`, dok stranica koristi `setReport(latestRes)`, `resRes.metrics`, `newReport.health_score` i `result.report` kao da dobija sirov payload. Greške su takođe povratne vrednosti, ne obavezno izuzeci, pa `.catch()` nije dovoljna provera.

Zato popravljanje samo URL-a nije dovoljno. UI može prikazati završetak i `undefined` rezultat nakon neuspelog zahteva. Postojeći `va-dashboard.test.js` proverava stringove, uključujući pogrešan prefiks, umesto ponašanja integracije.

**Popravka:** koristiti postojeći obrazac `/v1/...`, proveriti `success`, čitati `data` i testirati uspeh, HTTP grešku i nedostupnost.

### A06 — Visoko: dijagnostika prikazuje neizmerene i neuspele provere kao uspešne

Ovo direktno narušava zahtev za iskrenim dokazima, bez izmišljenih rezultata (§1, §4, §6, §7). Treba razlikovati ovaj operativni modul od stvarnih founder score pravila: nalaz se odnosi na **VA diagnostics**.

U [code_scanners.py](../changepreneurship-backend/src/services/scanner_engine/code_scanners.py) izolovano je potvrđeno da sledeći skeneri vraćaju `PASSED` kada runner vrati grešku `-2` i ne izvrši alat:

- mypy (`:385`): odsustvo `error:` u praznom stdout-u tretira kao uspeh;
- jscpd (`:414`): bezuslovno piše 1,68% duplikacije i uspeh;
- hadolint (`:480`): kratak tekst greške prolazi kao uspešan rezultat;
- Trivy (`:556`): nečitljiv/prazan JSON postaje nula ranjivosti;
- gitleaks (`:647`): odsutan rezultat postaje nula curenja; do 11 nalaza takođe prolazi bez dokazivanja da su lažni;
- npm/pnpm audit (`:712`): bezuslovni uspeh uprkos izlaznom kodu.

Drugi adapteri, npr. squawk, gosec, OSV i go-licenses, vraćaju tvrdnje o uspehu bez pokretanja tih alata. Provera neprimenljivog Go koda treba da bude `NOT_APPLICABLE/SKIPPED`, a ne potvrda bezbednosti Python/React zavisnosti.

[speed_profilers.py:200](../changepreneurship-backend/src/services/scanner_engine/speed_profilers.py) vraća konstante: Lighthouse 98, LCP 480 ms, CLS 0,012; PostgreSQL 4,12 ms; Docker RAM 28,5%; OpenTelemetry 100%, itd. Te funkcije ne vrše navedena merenja. Stvarna `psutil` telemetrija je zaseban deo i ne čini ove konstante izmerenim rezultatima.

[ai_evaluation.py:20](../changepreneurship-backend/src/services/scanner_engine/ai_evaluation.py) je fiksna tabela latencija, memorije, cena i ocena pet AI opcija. Nije benchmark njihovog izvršavanja. Ne proveravam ovde da li su navedene cene danas tačne; problem je predstavljanje statičnih procena kao evaluacije.

Frontend dodatno koristi `report?.health_score || 86` i bez odgovora prikazuje security 100%; za score ≥85 piše **“Robust & production-ready”** (`VADashboardPage.jsx:135,216`). Čak se i validna nula zamenjuje sa 86.

**Popravka:** neuspeh/odsutan alat mora biti `FAILED/UNAVAILABLE`, merenja moraju imati izvor, vreme i stvarni rezultat; statičke procene odvojiti i označiti. Ukloniti podrazumevani produkcioni uspeh.

### A07 — Visoko: self-heal i Docker dijagnostika ne odgovaraju deklarisanom ponašanju

`scan_prettier`, `scan_ruff`, `scan_hadolint` i `scan_gitleaks` mogu upisati `status='applied'` bez odgovarajuće popravke. Prettier koristi `--check`, Ruff `check` bez `--fix`; ESLint pokušava `--fix`, ali rezultat pokušaja nije osnova za oznaku primenjene popravke. Zato broj `actions_taken` nije pouzdan broj izvršenih ispravki.

`self_improve` u [orchestrator.py:40](../changepreneurship-backend/src/services/scanner_engine/orchestrator.py) ne sprovodi zaseban ciklus poboljšavanja: ista dijagnostika i fiksna lista preporuka, sa `auto_heal=False`.

U image-u moduli se nalaze u `/app/src/services/scanner_engine`. `_repo_root()` penje se četiri nivoa i dobija `/`, pa kod pokušava pisanje u `/.benchmarks` i `/tools/scanner_engine`. Docker radi kao `appuser` i ne kopira frontend/tools/Playwright tree koji skeneri očekuju. Sama dopuna `psutil` ne rešava ovo. To je potvrđena neusaglašenost putanja i image konfiguracije; nije izvršen Docker scenario.

**Popravka:** eksplicitni read-only source target i zaseban writable direktorijum rezultata; izdvojen operaterski worker; beležiti samo zaista primenjene i ponovo proverene izmene.

## 2. Dokument traži širi proizvod nego što je povezano u kodu

### B01 — Provera izuzetne spremnosti ima formulu, ali nema ulazni tok

§4.6 traži verifikovano ubrzavanje na osnovu pet komponenti. `overperformance_verification.py:11` ima stvarne težine 25/20/20/25/10 i uslov spoljnog dokaza. Ali `routes/routing.py:54` priprema samo `completion_time_seconds`. `path_decision_engine.py:892` očekuje `overperformance_components`, za koji nije nađen proizvođač u `src`.

Zato je verifikovani `GENUINE_READINESS` put kroz ovu API rutu nedostižan: nema načina da korisnik stvarnim radom popuni tražene komponente kroz prikazani tok. Direktan unit test sa ručno unetih pet skorova ne dokazuje integraciju. Ovo ne znači da nijedno drugo pravilo nikad ne ubrzava korisnika.

### B02 — Početni snapshot slabo razlikuje preopterećen postojeći posao

§2.2, §3.4 i scenario F u §4.5 traže operativno rasterećenje za osnivača koji već ima potražnju. Onboarding ima samo none/<5/5–15/15+ sati (`OnboardingPage.jsx:67`); `first_snapshot_service.py:396` za `side_hustle` bira market research, nezavisno od preopterećenosti.

Pregled i izolovana provera pokazuju da validirana side-hustle ideja sa problemom i publikom, bez runway-a, uz tekst o 80 sati rada nedeljno, može dobiti `founder_readiness=HIGH` i Phase 3 market research. Postoji finansijsko upozorenje, ali nema operativne trijaže. Pun Phase 1 engine ima overload pravila; praznina je početna orijentacija i prelazak na njih.

### B03 — 22 dimenzije nisu isto što i 22 kompletne procene rizika

`macro_dimension_scoring.py:102` za dodatne dimenzije boduje popunjenost zapisa: stanje, vlasnik, broj evidence/metric stavki. `:137,208,242` ograničava rezultat na neblokirajuće upozorenje. Kod to korektno označava kao **coverage, LOW confidence**, ne kao nezavisnu validaciju.

To je delimično ispunjenje §4.1–4.3. Popunjen zapis o operacijama, tehnologiji ili feasibility ne znači da su te oblasti bezbedne ili izvodljive. Potrebna je jasna razlika između pokrivenosti dokumentacijom, prijavljenog stanja i rizika koji menja dozvoljene akcije. Postojeće pravne, finansijske i fazne blokade treba sačuvati.

§4.1 takođe izričito traži internu punu mikro-taksonomiju od 46.958 redova, sa zavisnostima i pravilima. U runtime izvorima nije pronađen njen kompletan unos/model/evaluator; postoje ručna pitanja, dimenzijska pravila, sector taxonomy i knowledge catalog. To je velika otvorena oblast, uz ograničenje da ova provera ne potvrđuje sadržaj zasebnih spoljnih izvora koji nisu u checkout-u. Ne treba svih 46.958 stavki prikazivati korisniku; dokument upravo traži internu primenu.

### B04 — Kompenzacija slabosti beleži tvrdnje, ali nema potvrđen završetak

§4.4 traži da proverena kompenzacija promeni dozvoljeni put, a neproverena ostane tvrdnja. `phase1_rule_engine.py:885` proizvodi `REQUIRES_EVIDENCE` i `level_reduced_by=0`. Nije pronađen povezan tok dokazivanja i prelaska u stvarno pokrivenu slabost.

Zaštitni deo je dobar: tvrdnja „imam mentora/cofounder-a” ne briše blokade. Nedostaje dokaz da osnivač sa stvarno proverenom podrškom može da završi taj proces i dobije odgovarajuću promenu rute.

### B05 — Spoljno izvršavanje je uže od vizije automatizovanog cofounder-a

`models/user_action.py:125` dozvoljava live tipove samo iza konfiguracije; stvarni SMTP tipovi i sandbox imaju izvršne granice. Ostali tokovi mogu završiti kao `MANUAL_SEND_REQUIRED`, `CONNECTION_REQUIRED` ili `DRAFT_ONLY`. To je pošteno i bezbednije od lažne potvrde slanja, ali ne ispunjava automatski širu viziju §11, §13 i §14.

`mentor_source_router.py:33` MicroMentor označava `manual_or_future_integration`; `micromentor_integration.py:149` zahteva kompatibilan endpoint i token. Postoji adapter koji proverava odgovore i bez konfiguracije odbija rad. To ne dokazuje stvarni OAuth, podržan pristup platformi, kontaktiranje mentora i preuzimanje odgovora. Priprema poruke, prihvatanje na SMTP serveru, čitanje i koristan odgovor su četiri različita događaja.

Najvažniji preostali dokaz za MVP: **jedan realan korisnik → relevantan predlog → pregled i odobrenje → stvarno ovlašćeno izvršenje → pouzdana potvrda/odgovor → promena venture zapisa → sledeći korak**.

### B06 — Dokumenti postoje; pun ciklus odobrene spoljne verzije nije završen

§5.1–5.4 je značajno implementiran: fazni artefakti, statusi, stale signali, šest audience nacrta i export PDF/HTML/Markdown/JSON. `routes/deliverables.py:552` proverava identitet i professional-review gate; `audience_document_service.py` pošteno označava draft.

Ali audience export nije kompletan tok odobrene, redigovane, zamrznute verzije za konkretan spoljašnji auditorijum. Nisu dokazani audience-specifični pragovi dokaza, izbor privatnih delova i odobrenje baš one nepromenljive verzije koja je podeljena. Frontend audience nacrt je u React state-u (`VentureEnvironmentPage.jsx:211,269`), dok server zasebno regeneriše export. PDF/HTML tekstualni investor nacrt nije dokaz postojanja native PowerPoint prezentacije. Ovo je nedovršen produktni ciklus, ne tvrdnja da nema export-a ili da je svaka interna draft datoteka nedozvoljena.

### B07 — Benchmark infrastruktura nije automatsko učenje iz pouzdanog broja osnivača

§4.7 i §6 zahtevaju relevantne kohorte i iskrene uzorke. `BenchmarkIntelligenceService` ima consent i pragove, ali `record_benchmark_outcome` u `routes/progress.py:214` nema route dekorator. U pregledanom `src` nije nađen drugi pozivalac tog ingestion servisa.

Dodatno, servis povećava `sample_size` po događaju (`benchmark_intelligence_service.py:139`), dok poruka govori o broju sličnih osnivača (`:240`). Broj događaja nije nužno broj nezavisnih osnivača. To je latentna greška semantike ako se tok aktivira, **ne dokaz trenutno javnog endpointa koji korisnici mogu zloupotrebiti**. Ostale KPI/outcome implementacije su zasebne i ne treba ih proglasiti odsutnim.

### B08 — Dugoročni follow-up i svežina su delimični

`venture_outcomes.py:98,178` čuva self-report i zakazuje consented **in-app** follow-up; postoje odgovori, notifikacije i metrike neodgovaranja. To nije dokaz spoljnog kontakta sa korisnikom koji je otišao, kakav §6.4 predviđa i godinama kasnije.

`score_freshness_service.py:213` ima stvarnu logiku starenja po dimenziji i evidence tipu, ali ne koristi sektor za trajanje validnosti, što §6.2 traži. Drugde postoji poseban 28-dnevni finansijski re-entry uslov (`reentry_service.py:44`), pa nije tačno da finansijsko osvežavanje uopšte ne postoji.

## 3. Pregled svih oblasti dokumenta

„Postoji” u ovoj tabeli znači implementaciju pronađenu u izvoru, ne svež E2E prolaz.

| Dokument | Stvarna implementacija | Ocena u odnosu na zahtev |
|---|---|---|
| §1 Misija i granice | Canonical state, evidence, zadaci, akcije i sedam faza | Dobra arhitektonska osnova; smanjenje neuspeha i petogodišnji ciljevi nisu dokazani rezultati. |
| §2 Korisnici i personalizacija | Onboarding, profile matrix, user-fit/safety i scenariji | Delimično; početni snapshot propušta preopterećen side-hustle slučaj. Prisustvo classifier funkcije ne znači da se ona primenjuje u svakom toku. |
| §3 Put korisnika | Fazni servisi, PhaseGateEvaluator, VentureStateService, change impact, re-entry | Značajno implementirano; postoje konkretne routing greške A03/A04. Form completion i validated completion su odvojeni. |
| §4 Odluke | Deterministička pravila, najstroži composite, prioriteti, blokade i unlock uslovi | Delimično; dve implementacije odluka nisu dosledne, macro coverage nije pun risk engine, kompenzacija i verified-overperformance nisu povezani do kraja. |
| §5 Rezultati i operativni sistem | Sedam artefakata, Builder, 44 komponente, 13 foundations, matrica, cockpit, export | Stvarni zapisi i evaluacije postoje; nisu dokaz da svih 22 modula rade kao povezani agenti/CRM/ERP. Sharing/version tok je uži od dokumenta. |
| §6 Skorovi i benchmarking | Nivoi, freshness, confidence, consented kohorte i longitudinal metrics | Delimično; sektor-specifično starenje, pouzdan ingestion i spoljne višegodišnje provere ostaju otvoreni. |
| §7 Uloga AI | Pravila odvojena od interpretacije; consent, metering, guardrails, approval/audit | Značajne zaštite postoje. Regex zaštita nije dokaz semantičke nepogrešivosti. VA AI tabela nije izvršen benchmark. |
| §8 Monetizacija | Wallet/ledger, trošak ×2,5, cap, quote/approval i Stripe tokovi | Kod postoji; stvarno plaćanje, reconciliation i operativno ponašanje nisu ovde provereni. Uniformna cena je novija odluka, videti ispod. |
| §9 Posebni slučajevi | Re-entry, professional review, stabilizacija, pivot/closure i post-journey | Pronađeni servisi i rute; potrebno povezano scenario testiranje. Ne tvrditi da samo postojanje servisnog fajla rešava svaki slučaj. |
| §10 Metodologije | Knowledge catalog i privatna primena u component evaluacijama | Delimično, po sopstvenoj source coverage logici; indeks pojma nije njegova implementirana metodologija. |
| §11 Mentorstvo | Katalog izvora, rangiranje, priprema, kompatibilan API adapter, SMTP put | Delimično; manual referral nije izvršeno mentor povezivanje niti primljen savet. |
| §12 Podaci i etika | Consent grant/revoke, export, erasure/retention i execution fences | Značajna implementacija; novi diagnostics pravi izuzetak u auth zaštiti. Lokalno uklanjanje tokena ne dokazuje opoziv kod provajdera. |
| §13 Prioriteti i launch kriterijumi | Canonical action lifecycle, approval, evidence, action/outcome zapisi | Ključni realan execution→outcome→updated venture loop nije dokazan ovim checkout pregledom. Build i operativne blokade ostaju. |
| §14 Šira vizija | Neke osnove za agentno pripremanje, koordinaciju i odobravanje | Agent swarm, široka integrisana izvršna radna snaga i buduća robotika nisu isporučeni time što postoji AI klijent ili self-improve dugme. Razdvojiti buduću viziju od prvog release-a. |

## 4. Važne stvari koje jesu stvarno implementirane

Ove delove treba sačuvati i testirati, a ne prepisivati sistem od početka:

- `phase1_rule_engine.py:822` koristi najstroži nivo, ne prosek koji bi sakrio ozbiljan problem. Finansijska kriza i lični hard stop imaju konkretne razloge, dozvoljene radnje i uslove oporavka.
- `phase_gate_evaluator.py:110` proverava stvarne artefakte/dokaze za svih sedam faza i pri grešci zatvara prolaz. Popunjena forma nije automatski validacija.
- `venture_kernel.py:134` prati 13 foundations, izmenjene činjenice, datume i vezu sa dokazima; izričito ne proglašava dozvolu za launch.
- `VentureProfilePage.jsx:617` čita stvarnu founder matrix iz canonical state-a; `venture_state_service.py:175,190,1066` je računa i primenjuje na sledeću akciju. Matrica nije samo dekoracija.
- `UnifiedDashboard.jsx:717` i `venture_cockpit_service.py:49` koriste stvarno stanje, blokere, dokaze i sledeće radnje. To nije samo statičan dashboard.
- `user_action.py` i `user_action_service.py` imaju razliku između predloga, odobrenja, ručnog i stvarnog izvršavanja i outcome-a; live posao ima radnika, receipt/idempotency i proveru policy-ja.
- `llm_client.py:111` blokira nemerene live pozive; AI Insights ima dodatna consent, approval i guardrail ograničenja. Nije opravdano proglasiti kompletan AI tok običnim nezaštićenim wrapper-om.
- `BillingPage.jsx:131`, `routes/credits.py:40` i `credit_service.py:758` povezuju korisnički cap sa proverom pre naplate. Cap nije automatski uključen za svaki nalog; izbor „bez capa” nije isto što i nepostojanje implementacije capa.
- `data_privacy_service.py:182` ima stvarni erasure tok, uz eksplicitno zadržavanje potrebnih finansijskih zapisa; export i invalidacija sesije nisu stubovi. Potrebna je zasebna operativna provera uspešnog brisanja i backup/processor obaveza.

## 5. Razlike dokumenta koje nisu automatski greške koda

1. **Institucionalna cena ×1,75:** dokument §8.4 je navodi, ali naknadna potvrđena odluka u `PRODUCT_RELEASE_PLAN.md:1713` i `credit_service.py:460` koristi jedinstvenih ×2,5. To treba uskladiti u dokumentu, a ne vratiti staru cenu bez odluke. Izvornih „oko 50% jeftinije” takođe nije aritmetički odnos 1,75/2,5.
2. **Mature ERP naspram ERP-inspired venture rada:** §1 ograničava pun ERP/CRM, dok §5.2 traži široke rane poslovne funkcije. Razumno prihvatanje je povezani rani venture sistem sa jasnim handoff-om, ne obavezno kompletan payroll/inventory/accounting proizvod.
3. **AI/scores nisu dokazi poslovne istine:** dobro je što kod više puta koristi draft, low confidence, reported i ready-for-review. To ne treba preimenovati u verified samo radi boljeg marketinškog utiska.
4. **Postojeći istorijski test rezultati:** ostaju datirani dokazi svojih revizija. Oni ne rešavaju nove greške iz aktuelnog HEAD-a i nisu potvrda ovog kompletnog sistema.

## 6. Preporučen redosled rada

1. **Najpre zatvoriti A01/A02 i operativne probleme A07:** validna sesija + operator access, čist startup, izolovana dijagnostika i bez lažnog applied/production-ready statusa.
2. **Ujednačiti odlučivanje:** A03/A04, zatim API/canonical-state scenariji A–F iz §4.5. Posebno nivo 5 finansija, nivo 4 stabilnosti, unknown podaci i kombinovani rizici.
3. **Popraviti VA API ugovor i dokazni integritet:** A05/A06. Ne dodavati nove skenere dok greška izvršavanja može dati zeleno.
4. **Zatvoriti jedan pravi MVP execution loop:** stvarna dozvoljena konekcija, identična odobrena poruka, slanje, pouzdana potvrda/odgovor, promena stanja i smislen sledeći korak. Testirati timeout i neizvestan ishod bez duplog slanja.
5. **Završiti produktne praznine B01–B08:** verifikacija/kompenzacija, puna interna taksonomija, spoljne verzije dokumenata, kohorte i dugoročni follow-up, prema eksplicitno dogovorenoj release granici.
6. **Tek potom prihvatiti release:** čist frontend build/lint, backend suite, browser scenario suite, PostgreSQL migracije/race/restore, stvarni provider/payment testovi i operator readiness u odgovarajućem okruženju.

Ovaj audit nije menjao aplikacioni kod, nije otvarao produkciju niti izvršavao spoljne akcije. Njegov rezultat je pregled koji može da posluži kao osnova za konkretne popravke i acceptance kriterijume.
