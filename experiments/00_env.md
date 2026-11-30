# 00. Mediul: pot ajunge la surse de pe mașina mea?

**De ce contează:** v1 n-a produs nicio cifră pentru că a rulat într-un mediu din care HMRC, Companies House și Common Crawl erau blocate. Înainte de orice design, verific că pot ajunge la ele de pe laptop.

**Condiția de trecere (gate):** sandbox-ul HMRC răspunde cu HTTP 200 la un VRN de test, iar snapshot-ul Companies House e descărcat și am numărul de rânduri.

## Predicție (scrisă înainte de rulare)

- De pe laptop, toate sursele de rețea vor răspunde: descărcarea Companies House, indexul Common Crawl, Find a Tender și Peppol. În v1 au fost blocate de restricțiile mediului cloud, nu de site-uri.
- Singura verificare care va pica e lookup-ul HMRC fără token: 401 sau 403.
- HMRC v2.0 va cere token OAuth `client_credentials`, iar accesul liber, fără token, din v1.0 e retras. Încredere: circa 70%. O spun din memorie, pentru că n-am putut deschide documentația v2.0. Dacă un apel v1.0 fără token merge, am greșit și v1.0 încă e activ.

## Ce am rulat

1. 26.11.2026, dintr-un mediu cloud: `python scripts/env_check.py`. Toate cele 7 verificări au căzut cu `ProxyError` (rețea blocată). E confirmarea cauzei pentru care v1 a rămas fără date, așa că restul rulează de pe laptop.
2. 26.11.2026, 09:34:50 UTC, laptop, scriptul vechi: `python scripts/env_check.py --download-ch`. Dovada: `data/env/env_check_20261126T093450Z.json`.
3. 26.11.2026, 09:35:04 UTC, laptop, scriptul corectat: `python scripts/env_check.py --download-ch`. Dovada: `data/env/env_check_20261126T093504Z.jsonl`. Predicția  e în istoric înaintea acestor rezultate.
4. 26.11.2026, 09:42:40 UTC, laptop: `python scripts/env_check.py` (cu retry pe CDX). Common Crawl: CDX [502, 200], 26 de capturi, citire cu Range din arhivă: HTTP 206, înregistrare WARC validă (`robots.txt`, nu o pagină HTML). Dovada: `data/env/env_check_20261126T094240Z.jsonl`.
5. 26.11.2026, 09:44:43 UTC, laptop: `python scripts/env_check.py --test-vrn 553557881`. HMRC sandbox: token 200 (`scope: default`, `expires_in: 14400`). v2.0 cu token: **200**, cu `target.name`, `target.vatNumber`, `target.address` (`line1`, `postcode`, `countryCode`) și `processingDate`. v1.0 dă 404 și cu token. Common Crawl: CDX [504, 504, 504, 504]. Dovada: `data/env/env_check_20261126T094443Z.jsonl`.
6. 26.11.2026, laptop: `python scripts/profile_snapshot.py`. Dovada: `data/env/ch_snapshot_profile.json`.

## Ce a ieșit

| verificare | rularea 3 (09:35, fără token) | rularea 4 (09:42) | rularea 5 (09:44, cu token, VRN 553557881) | stare finală |
|---|---|---|---|---|
| ch_bulk_page | 200 | 200 | 200 | merge; snapshot 01.11.2026 complet |
| ch_api | sărit | sărit | sărit | netestat, n-am cheie (opțional) |
| hmrc_sandbox | v1.0: 404, v2.0: 401 | v1.0: 404, v2.0: 401 (fără token) | v1.0: 404 (și cu token), v2.0: **200** | v2.0 merge cu token `client_credentials`; v1.0 nu mai există |
| common_crawl | CDX 502 | CDX [502, 200], WARC 206 | CDX [504×4] | indexul e instabil (1 reușită din 4 rulări pe laptop); arhiva răspunde la Range, dar testul a citit un `robots.txt`, nu o pagină HTML |
| find_a_tender_ocds | 200 | 200 | 200 | merge |
| peppol_directory | 200 | 200 | 200 | merge; 23.385 participanți cu `country=GB` |
| vies_rest | 200 | 200 | 200 | merge |

Snapshot CH: `BasicCompanyDataAsOneFile-2026-11-01.zip`, 494.554.856 bytes (egal cu `Content-Length`), 5.711.780 rânduri de date, 55 de coloane. Ambele rulări dau același număr. Enunțul vorbește de circa 4,2 milioane de firme active, deci probabil snapshot-ul conține și firme în alte stări (lichidare, radiere în curs etc.). Distribuția pe stări o măsor în `data/env/ch_snapshot_profile.json`, înainte de pasul 1.

Profilul snapshot-ului (`data/env/ch_snapshot_profile.json`): 5.179.256 rânduri cu starea "Active", 417.325 "Active - Proposal to Strike off", 107.871 "Liquidation"; 623.597 cu conturi DORMANT; 231.826 fără cod SIC principal; 1 rând scurt sărit. Firme "Active" care nu au conturi DORMANT: 4.621.848. Cifra de 4,2 milioane din enunț nu se potrivește exact cu niciuna dintre aceste tăieturi. N-o mai urmăresc: pentru eșantion contează doar definiția mea de «activ», scrisă în `01_frames.md`.

## Întrebări deschise rezolvate aici

- Nr. 1 (checksum): nu se rezolvă aici. VRN-urile mock din sandbox nu sunt garantat valide ca checksum, deci nu dovedesc nimic. Testul real vine în pilot: fiecare VRN confirmat de HMRC în producție trebuie să treacă prin `checksum_scheme()`. Până atunci ponderile rămân [NEVERIFICAT].
- Nr. 2 (versiunea API HMRC și autentificarea): rezolvat în mare parte. Pagina API-ului (https://developer.service.hmrc.gov.uk/api-documentation/docs/api/service/vat-registered-companies-api/2.0, citită pe 26.11.2026, actualizată de HMRC pe 23.11.2026) spune: "Version 1 was removed on 17 February 2025" și că versiunea 2 a mutat API-ul în spatele autentificării. Asta explică 404 pe v1.0 și 401 pe v2.0. La abonare, Developer Hub oferă doar "2.0 (Beta)" și pune API-ul la "APIs for accessing secure data". Rularea 5 o confirmă: token `client_credentials` (`scope: default`, `expires_in: 14400`), apoi lookup v2.0 cu 200 și răspunsul `target.name`, `target.vatNumber`, `target.address.{line1, postcode, countryCode}`, `processingDate`. Rezolvat.

## Ce am aflat din documentația HMRC și nu era în plan

- **Accesul de producție durează.** Docs: înregistrarea pentru v2 "should take around 2 weeks", iar credențialele de producție vin după testarea în sandbox și acceptarea "Terms of Use 2.0". Pilotul are nevoie de verificări reale, deci cererea de producție trebuie depusă cât mai devreme. Pasul acesta poate întârzia tot proiectul.
- **Scopul declarat al API-ului.** Docs: API-ul există "for the sole purpose of allowing traders to do due diligence on VAT-registered businesses". Un produs care revinde rezultatele verificărilor intră în discuție cu formularea asta. Merge în dezbaterea despre surse și în Partea 3. Termenii exacți (Terms of Use 2.0) încă nu i-am citit (întrebarea deschisă nr. 3).
- **VRN-urile mock din sandbox nu respectă checksum-ul.** Lista oficială (https://github.com/hmrc/vat-registered-companies-api/blob/main/public/api/conf/2.0/test-data/vrn.csv) are 40 de numere: 22 cu 9 cifre și 18 cu 12. Trecute prin `checksum_scheme()`, 39 din 40 pică și unul trece (`mod9755`). E cam ce ai aștepta de la numere aleatoare (circa 2 din 97 trec). Confirmă obiecția: VRN-urile din sandbox nu pot valida ponderile.

## Ce rămâne deschis după pasul 0

- Common Crawl: am dovedit doar că arhiva răspunde la Range, pe o înregistrare `robots.txt`. Că pot citi și decoda pagini HTML se testează în pasul 3 (scriptul cere acum o captură `text/html`).
- Populația pentru Partea 3: costul per firmă se scalează după o cifră de populație. Folosesc cifrele din snapshot-ul din 01.11.2026 (de ex. 4.621.848 de firme active, fără conturi DORMANT), nu cele 4,2 milioane din enunț, pe care nu le pot reproduce. Definiția exactă o aleg în `01_frames.md`.

## Comparat cu predicția

Predicția a ieșit: sursele de rețea au răspuns de pe laptop, iar lookup-ul HMRC fără token a fost refuzat (vezi rezultatele de mai sus).

## Decizie

Gate-ul e trecut: sandbox-ul HMRC răspunde 200 la un VRN de test cu token v2.0, iar snapshot-ul CH e complet (5.711.780 de rânduri). Common Crawl nu făcea parte din gate. Rezultatul lui: indexul CDX e accesibil, dar instabil (o rulare din patru a reușit, celelalte au dat 502/504), iar arhiva răspunde la cereri cu Range. Pentru pasul 3 asta înseamnă că interogările CDX trebuie făcute rar, cu retry și cache, sau că folosesc indexul columnar (Parquet) în loc de serverul CDX. Hotărăsc la pasul 3.

