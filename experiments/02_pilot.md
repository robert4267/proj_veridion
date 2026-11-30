# 02. Pilotul

Scop: înainte să scriu cod de descoperire, văd pe 60 de firme unde se pierde pâlnia.

Condiția de trecere: tabelul-pâlnie pe fiecare cadru (are site → site-ul dovedește că e al firmei, prin CRN → arată un număr de TVA → HMRC îl confirmă → e aceeași entitate). Cea mai mare scădere decide ce construiesc.

Pe A, straturile micro și no_accounts_yet au 4 și 1 firme, deci pe A nu raportez nimic pe strat, doar pe tot cadrul.

Regula de oprire (26.11.2026; înlocuită de decizia 23, se fac toate cele 60 de rânduri): rândurile alternează A, B, A, B. Fac rândurile în ordine. După primele 40 (20 pe A, 20 pe B) mă uit la pâlnie: dacă pe ambele cadre cea mai mare scădere e la aceeași treaptă și e cu cel puțin 20 de puncte procentuale mai mare decât următoarea, mă opresc. Altfel continui până la 60.

## Predicție

Nu există o predicție scrisă înainte de pilot (decizia 25).

## Cum completez fiecare rând (protocolul inițial, manual; înlocuit de decizia 23)

1. Caut site-ul firmei: întâi nume + cod poștal într-un motor de căutare obișnuit, manual. În `how_found` scriu ce a mers (search, domeniu ghicit, link din altă sursă).
2. Pe site caut numărul de companie (de obicei în footer, la Terms, Privacy sau Contact) → `crn_on_site` = y dacă e exact CRN-ul din rând.
3. Caut numărul de TVA pe aceleași pagini, plus Terms of Sale și facturi/PDF-uri publice. În `page_type`: footer / terms / contact / invoice-pdf / other. Copiez numărul exact cum apare, în `vrn_as_shown`.
4. Îl verific pe https://www.gov.uk/check-uk-vat-number și completez `hmrc_result` (valid / invalid). Numele și codul poștal afișate de HMRC le notez doar în `data/verify/hmrc_manual_checks.csv` (ignorat de git, pot fi date personale ale unui comerciant persoană fizică), nu în foaia de pilot. Foaia păstrează doar `hmrc_result` și `same_entity`.
5. `same_entity`: y dacă numele HMRC e firma (sau o denumire comercială evidentă a ei), n dacă e altă firmă (de ex. firma-mamă, grupul de TVA, un client), unsure altfel. În `notes` scriu motivul.
6. Notez minutele pe firmă. Mă opresc la 5 minute pe firmă: ce nu găsesc în 5 minute e "negăsit".

## Auditul orb (a doua trecere independentă)

Pe cele 10 firme din `02_audit.csv` se face a doua trecere (aceeași metodă, rulare separată), care nu vede rezultatele primei treceri (ținute în `data/pilot/pass1_holdout.csv`), cu aceleași limite (2 căutări, 6 pagini pe firmă). Apoi comparăm site-ul, CRN-ul de pe site și VRN-ul. Rezultatul e **acordul între două treceri** cu aceeași metodă, cu IC Wilson pe n=10, deci larg. Nu e recall față de un om (decizia 26).

## Prima trecere (26.11.2026)

- Căutare: o unealtă de căutare web. Căutarea 1: nume + cod poștal. Căutarea 2 (doar dacă prima n-a dat site-ul firmei): nume scurt + „Ltd” + oraș, cu registrele și agregatoarele blocate (Endole, Companies House, Bringo etc.), aceeași listă la toate firmele. Interogările exacte sunt în `notes`.
- Pagini: `scripts/pilot_fetch.py`, cel mult 6 pagini pe firmă (home, apoi contact, terms, privacy, about și alte pagini legale legate din home), cu robots.txt respectat. Caută CRN-ul și un număr de TVA în textul paginii (HTML fără taguri). Pentru fiecare potrivire salvează un extras de ±150 de caractere, cu URL-ul și ora UTC, în `02_evidence/<crn>.txt`.
- Limite cunoscute: PDF-urile se descarcă, dar nu se citesc. Site-urile care își încarcă linkurile din JavaScript dau doar pagina home. Site-urile care au răspuns 403/429 sau n-au răspuns deloc sunt marcate „PROBLEM” în `notes`, cu `crn_on_site`/`vat_on_site` = na.
- Un număr de TVA apărut doar pe un agregator (de ex. vat-lookup.co.uk) nu se numără. E notat în `notes`.
- Cele 10 firme ale auditului au rezultatele doar în `data/pilot/` (ignorat de git), inclusiv numerele lor de verificat (`data/pilot/to_verify_holdout.csv`).

## Rezultat

60 de firme (30 pe A, 30 pe B): cele 50 din `02_pilot.csv` plus cele 10 ale auditului, cu rezultatele primei treceri din `data/pilot/pass1_holdout.csv`. Toate numerele de TVA găsite (8 în trecerea principală, plus 2 noi din a doua trecere) au fost verificate pe gov.uk în 26.11.2026, între 13:35 și 13:48 (ora afișată de HMRC), câte unul, fără bifa de dovadă. Toate au ieșit valide. Numele și adresele HMRC sunt doar în `data/verify/` (ignorat de git).

Treptele se numără independent, nu în lanț: la Dell și Medic Mind site-ul arată TVA, dar nu CRN-ul firmei. „Site cu problemă” (403/429, timeout, conexiune eșuată) e un rând separat. Acolo CRN/TVA sunt „na”: nu le-am putut citi, deci nu le număr ca „negăsit”.

### Cadrul A (neponderat, n = 30)

| treaptă | k/30 | % | IC Wilson 95% |
|---|---|---|---|
| site găsit | 29 | 97% | 83–99% |
| din care site cu problemă (necitit) | 3 | 10% | 3–26% |
| CRN pe site | 14 | 47% | 30–64% |
| TVA pe site | 7 | 23% | 12–41% |
| HMRC valid | 7 | 23% | 12–41% |
| aceeași entitate | 6 | 20% | 10–37% |

Fără cele 3 site-uri cu problemă, CRN-ul apare pe 14 din 26 de site-uri citite (54%, IC 35–71%).

### Cadrul B, pe strat (n mic, doar numere)

| strat | n | site găsit | site cu problemă | CRN pe site | TVA pe site | HMRC valid | aceeași entitate |
|---|---|---|---|---|---|---|---|
| micro | 8 | 3 | 1 | 1 | 1 | 1 | 1 |
| small | 8 | 6 | 2 | 2 | 0 | 0 | 0 |
| medium_large | 8 | 5 | 1 | 2 | 0 | 0 | 0 |
| no_accounts_yet | 6 | 3 | 0 | 0 | 0 | 0 | 0 |
| total B neponderat | 30 | 17 | 4 | 5 | 1 | 1 | 1 |

**Total B ponderat** cu populația straturilor (micro 734.050, small 592.463, medium_large 59.146, no_accounts_yet 466.794): site găsit 53%, site cu problemă 13%, CRN pe site 14%, TVA pe site 5%, HMRC valid 5%, aceeași entitate 5%. Cifra ponderată se sprijină pe 30 de firme, iar treapta de TVA pe o singură firmă (Handrail, micro), deci e doar orientativă.

### Unde se pierde pâlnia

Pe ambele cadre cea mai mare scădere e de la „site găsit” la „TVA pe site”: pe A de la 97% la 23%, pe B (ponderat) de la 53% la 5%. Pe B se pierd multe firme și la prima treaptă: 47% n-au site propriu găsit. Când numărul de TVA e pe site, HMRC îl confirmă de fiecare dată (8/8 în trecerea principală, IC 68–100%).

### Rata naivă de fals-pozitive

`same_entity = n` printre candidații valizi la HMRC, în trecerea principală: **1/8 (12,5%, IC Wilson 95% 2–47%, n = 8)**. Cazul e Dell: numărul e valid, dar e înregistrat pe altă entitate din grup, nu pe CRN-ul eșantionat. Un extractor naiv l-ar fi atribuit greșit.

### Checksum-ul (întrebarea deschisă 1)

`checksum_scheme()` rulat local pe toate cele 10 VRN-uri distincte confirmate de HMRC în producție: 10/10 trec. 6 sunt mod97 (804946811, 551510280, 169285327, 705706839, 568338992, 676689461), iar 4 sunt mod9755 (332459015, 311069835, 255222916, 372447780). Un număr aleator trece cu probabilitatea de aproximativ 2/97, deci 10 din 10 nu iese din întâmplare. Ambele scheme, inclusiv offsetul 55, apar în date. Ponderile trec de la [NEVERIFICAT] la verificate pe 10/10 (IC Wilson 72–100%). Am actualizat nota PROVENANCE din `src/vatfind/vatnum.py`.

### A doua trecere pe cele 10 firme ale auditului

Rezultatul e **aceeași metodă, rulare separată**, adică acordul între două rulări, nu recall față de un om. A doua trecere a fost făcută în Chrome și e salvată în `data/pilot/pass2_chrome.jsonl`. Comparația e cu `data/pilot/pass1_holdout.csv`.

| ce comparăm | acord | IC Wilson 95% |
|---|---|---|
| site găsit | 9/10 | 60–98% |
| CRN pe site | 8/10 | 49–94% |
| VRN găsit | 8/10 | 49–94% |
| toate trei | 7/10 | 40–89% |

Diferențele, toate în favoarea celei de-a doua treceri:
- AMETEK: prima trecere a primit HTTP 429. A doua a citit store.ametek.co.uk și a găsit CRN-ul și TVA-ul.
- B. Braun: a doua trecere a găsit pagina de imprint, cu CRN și TVA.
- Bryan Hanlon: prima a zis „site găsit”, a doua „unsure”. Site-ul vechi avea eroare TLS, iar cel nou nu numește firma.

Prima trecere a ratat deci 2 VRN-uri valide pe 10 firme. Acesta e un semnal despre limita fetcher-ului (doar câteva pagini, fără JS, fără retry la 429), nu o măsură de recall.

### Constatări

- **TVA înregistrat pe altă entitate din grup (Dell):** numărul de pe site e valid la HMRC, dar pe altă entitate din grupul Dell decât CRN-ul eșantionat.
- **Pagină de grup cu entități surori (Sureserve):** pagina de birouri listează peste 6 entități surori, fiecare cu CRN și TVA proprii, dar nu și firma eșantionată. Un extractor naiv ar lua TVA-ul valid al unei surori.
- **Medic Mind:** TVA-ul e tipărit lângă CRN-ul unei firme surori, dar HMRC numește chiar firma eșantionată, deci `same_entity = y`. Adresa HMRC diferă de cea din CH.
- **CRN fără zerourile de la început:** apare la 5 firme (2296559, 2569386, 3185631, 24869, 1626869). Căutarea CRN-ului pe site trebuie să accepte și forma fără zerouri.
- **Adrese vechi pe site:** la Knowles, sediul de pe site (CO7 8QG) e vechi, iar CH și HMRC dau CO4 5NE. Adresa de pe site nu e o dovadă bună de potrivire.
- **Potrivire falsă de regex:** un regex `VAT…` fără limită de cuvânt, case-insensitive, prinde „vat” din cuvântul sârbesc „privatnosti” (Zensar). Regexul are nevoie de limite de cuvânt.

### Comparat cu predicția

_(gol)_ Nu există predicție pentru pilot (vezi mai sus), deci n-am cu ce compara.
