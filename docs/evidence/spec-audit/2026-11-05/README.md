# Izolovani audit dokazi — 2026-11-05

Glavni izveštaj: [specifikacija naspram implementacije](../../../SPEC_VS_IMPLEMENTATION_AUDIT_2026-11-05.md).

Pokretanje iz korena repozitorijuma:

```sh
python3 docs/evidence/spec-audit/2026-11-05/probes.py .
```

`results.json` sadrži rezultat izvršavanja: 20 očekivanih primera problema reprodukovano, exit 0. Uspeh skripte znači da su problemi i dalje prisutni; nije prolaz aplikacionih acceptance testova. Više provera pripada istom sistemskom nalazu.

Skripta koristi standardnu biblioteku i stvarne čiste module projekta. Blokira subprocess i socket izvršavanje, simulira neuspešne scanner runnere i minimalni ORM tip. Auth funkciju izvršava izdvojenu iz stvarnog AST-a, uz lažni request/app kontekst. `psutil` je stubovan samo za import; njegove API funkcije nisu pozivane. Na starijem Python-u odložene anotacije se uključuju samo u memoriji.

Nije pokrenut Flask, Docker, baza, browser, provider, plaćanje, instalacija ili self-heal. Nema potvrde celog runtime-a. Posle popravki odgovarajući probe treba zameniti pozitivnim regresionim testom kroz pravi sloj aplikacije; ova skripta namerno očekuje trenutne greške.

`source_manifest.json` beleži SHA-256 dokumenta i ključnih pregledanih fajlova radi utvrđivanja naknadnih promena. Izveštaj je lokalni artefakt; nije deployment ili odobrenje promocije grane.
