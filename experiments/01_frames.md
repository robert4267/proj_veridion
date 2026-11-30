# 01. Cadrele de eșantionare

**Condiția de trecere (gate):** `data/frame_a.csv`, `data/frame_b.csv` și paragraful de mai jos cu motivarea.

## Decizia (26.11.2026)

- **Cadrul A:** furnizori din atribuirile Find a Tender cu identificator `GB-COH`, legați de snapshot-ul CH, doar firme active.
- **Cadrul B:** firme CH active, alese aleator cu seed fix, restrânse la codurile SIC de mai jos, fără firme dormant, stratificate pe categoria de conturi.
- Contracts Finder: luat în calcul și respins.

## Reguli de eligibilitate pentru cadrul B (26.11.2026)

Aplicate în ordine de `scripts/frame_b_rules.py` (funcția `frame_b_reason()`, pe care o refolosește și eșantionarea). SIC înseamnă codul SIC principal (`SICCode.SicText_1`, cele 5 cifre dinainte de " - ").

1. **r1_not_active:** `CompanyStatus` diferit de "Active".
2. **r2_dormant_accounts:** `Accounts.AccountCategory` = "DORMANT".
3. **r3_no_primary_sic:** SIC principal gol sau "None Supplied".
4. **r4_non_trading_sic:** SIC principal 99999 sau 74990.
5. Codurile generice (82990, 70229) rămân, fără regulă.
6. **r5_out_of_sector** (opțional, `--sic-prefixes`): se aplică după r4, cu lista de sectoare de mai jos.

Rezultat pe snapshot-ul din 01.11.2026 (`data/env/frame_b_rules.json`):

| pas | eliminate | rămân |
|---|---|---|
| start | | 5.711.779 |
| r1_not_active | 532.523 (din care 417.325 "Active - Proposal to Strike off") | 5.179.256 |
| r2_dormant_accounts | 557.408 | 4.621.848 |
| r3_no_primary_sic | 213.012 | 4.408.836 |
| r4_non_trading_sic | 42.797 | 4.366.039 |
| **eligibile** | | **4.366.039** |

Start = 5.711.780 rânduri minus 1 rând scurt sărit. Eligibile pe categoria de conturi (pentru stratificare): MICRO ENTITY 1.662.771; TOTAL EXEMPTION FULL 1.197.498; NO ACCOUNTS FILED 1.162.591; UNAUDITED ABRIDGED 146.493; FULL 68.676; SMALL 60.056; AUDIT EXEMPTION SUBSIDIARY 33.067; GROUP 25.395; MEDIUM 6.105; TOTAL EXEMPTION SMALL 1.380; AUDITED ABRIDGED 1.055; ACCOUNTS TYPE NOT AVAILABLE 613; FILING EXEMPTION SUBSIDIARY 334; PARTIAL EXEMPTION 5.

De ce, pe reguli:

- r1: firmele cu "Proposal to Strike off" sau în lichidare/administrare se închid; dacă le las, umflă "negăsit" cu firme care oricum nu mai sunt furnizori.
- r2: o firmă cu conturi DORMANT n-a avut activitate, deci aproape sigur nu e înregistrată în scopuri de TVA.
- r3: fără cod SIC principal, filtrul pe sector nu se poate aplica.
- r4: 99999 (dormant) și 74990 (non-trading) sunt declarații ale firmei că nu face comerț.
- Codurile generice (82990, 70229) rămân: un producător chiar cumpără servicii de suport și consultanță.
- "NO ACCOUNTS FILED" (1.162.591 eligibile, 27%) rămân, fără regulă nouă: sunt mai ales firme noi, care n-au ajuns încă la primele conturi, și și ele pot fi furnizori. Fiind stratificat pe categoria de conturi, rezultatul lor se raportează separat, deci nu strică cifrele celorlalte straturi.

## Lista SIC pentru cadrul B și de ce

Aleasă pe 26.11.2026.

Diviziuni SIC 2007 (primele 2 cifre ale codului SIC principal), aplicate ca regula r5 (`SECTOR_PREFIXES` în `scripts/frame_b_rules.py`):

- 10–33: producție (inclusiv 33, repararea și instalarea de mașini)
- 35–39: energie, apă, deșeuri
- 43: construcții specializate (instalații electrice, sanitare, montaj)
- 46: comerț en-gros
- 49–53: transport, depozitare, logistică, poștă
- 62–63: servicii IT
- 69–74: juridic, contabilitate, consultanță, inginerie, cercetare-dezvoltare, publicitate, alte servicii profesionale
- 77–78: închiriere și leasing, personal temporar
- 80–82: pază, curățenie și administrarea clădirilor, servicii de suport pentru firme

Excluse: retail (47), comerț auto (45), HoReCa (55–56), imobiliare (68), finanțe (64–66), sănătate, educație, servicii personale, administrație publică, construcții generale (41–42).

De ce _(ciornă)_: sectoarele sunt cele de la care un producător mijlociu cumpără materii prime, componente, energie, transport, mentenanță și servicii B2B; am scos retailul, HoReCa, imobiliarele și finanțele pentru că nu sunt furnizori tipici pe facturi de achiziții.

Straturi (funcția `stratum()`), după `Accounts.AccountCategory`:

- **micro:** MICRO ENTITY
- **small:** TOTAL EXEMPTION FULL, TOTAL EXEMPTION SMALL, UNAUDITED ABRIDGED, AUDITED ABRIDGED, SMALL, PARTIAL EXEMPTION
- **medium_large:** FULL, MEDIUM, GROUP, AUDIT EXEMPTION SUBSIDIARY, FILING EXEMPTION SUBSIDIARY
- **no_accounts_yet:** NO ACCOUNTS FILED, ACCOUNTS TYPE NOT AVAILABLE

## Regula de raportare

Cadrul A e eșantion aleator simplu, deci cifrele pe A se raportează neponderat. Cadrul B are alocare egală pe straturi, deci orice cifră agregată pe B se ponderează cu populația fiecărui strat (din `data/frame_b.meta.json`) și se marchează ca ponderată. Cifrele pe strat se raportează separat.

## Ce bias are fiecare cadru

- A: furnizorii sectorului public tind să fie mai mari și mai conformi, deci acoperirea măsurată pe A e probabil o limită superioară.
- A acoperă doar fereastra de publicări citită (de la 10.11.2026 la 26.11.2026, din `frame_a.meta.json`), deci reflectă ce s-a licitat atunci, nu toți furnizorii sectorului public.
- B: SIC-ul e autodeclarat la înregistrare și adesea vechi, deci filtrul de sector e aproximativ.
- B nu seamănă cu baza de furnizori a unui producător: filtrul pe sector lasă mai ales meserii (43), consultanță (70), IT (62) și servicii de suport (82); producția (10–33) e doar 22 din 200. E populația reală din acele diviziuni, nu o eroare. În concluzii prezint A și B ca două limite. Mixul real al clientului nu-l cunosc.
- A pierde furnizorii fără număr CH: 49% din furnizorii distincți din fereastra citită (vezi mai jos).
- 70100 (sedii centrale/holding-uri) rămâne: 9 firme în B și 3 în A. Le urmăresc separat în pilot și în PoC, pentru că probabil apar ca «negăsit» sau sub numele altei entități (grup de TVA). Sunt un test mic pentru problema grupurilor de TVA.

## Ce am rulat / ce a ieșit

### Cadrul B (`python scripts/build_frame_b.py data/raw/BasicCompanyDataAsOneFile-2026-11-01.zip`)

| pas | eliminate | rămân |
|---|---|---|
| start | | 5.711.779 |
| r1_not_active | 532.523 | 5.179.256 |
| r2_dormant_accounts | 557.408 | 4.621.848 |
| r3_no_primary_sic | 213.012 | 4.408.836 |
| r4_non_trading_sic | 42.797 | 4.366.039 |
| r5_out_of_sector | 2.513.586 | **1.852.453** |

| strat | populație | eșantion |
|---|---|---|
| micro | 734.050 | 50 |
| small | 592.463 | 50 |
| medium_large | 59.146 | 50 |
| no_accounts_yet | 466.794 | 50 |

Seed 20261126, eșantionare reservoir pe strat. Ieșiri: `data/frame_b.csv` (200 de rânduri), `data/frame_b.meta.json`.

### Cadrul A (`python scripts/build_frame_a.py data/raw/BasicCompanyDataAsOneFile-2026-11-01.zip`)

Structura Find a Tender: API-ul OCDS (`/api/1.0/ocdsReleasePackages`) dă pachete de câte 100 de release-uri, cele mai noi primele, cu paginare prin cursor în `links.next`. Furnizorii sunt în `releases[].parties[]` cu `roles` care conțin "supplier". Identificatorul e în `identifier` sau `additionalIdentifiers`: schema `GB-COH` (număr CH) sau `GB-PPON` (identificatorul nou al achizițiilor publice). Doar furnizorii cu `GB-COH` se pot lega de CH. Pe toate cele 52 de pagini (5.200 de release-uri, `data/env/fts_identifier_counts.json`): din 4.916 apariții de furnizori, 2.467 au `GB-COH`, 1.943 doar `GB-PPON` și 506 niciunul; pe furnizori distincți (N = 3.975): 2.035 cu `GB-COH` (51%), 1.544 doar `GB-PPON` (39%), 396 fără identificator (10%).

| pas | număr |
|---|---|
| pagini citite (1 cerere/secundă, salvate în `data/raw/fts/`) | 52 |
| release-uri | 5.200 (10.11.2026 – 26.11.2026) |
| CRN-uri distincte de furnizori (`GB-COH`) | 2.011 |
| găsite în snapshot-ul CH | 2.001 |
| eligibile după r1–r4 (fără filtru de sector) | **1.919** |

| strat | populație eligibilă | eșantion (aleator simplu, 200) |
|---|---|---|
| micro | 142 | 16 |
| small | 778 | 82 |
| medium_large | 958 | 97 |
| no_accounts_yet | 41 | 5 |

Seed 20261126. Ieșiri: `data/frame_a.csv` (200 de rânduri, cu `fts_release_count`), `data/frame_a.meta.json`.

Observație: pe A, jumătate din firme sunt medium_large (958 din 1.919), față de 3% în populația cadrului B (59.146 din 1.852.453). Furnizorii fără `GB-COH` nu intră în A: 1.940 din 3.975 de furnizori distincți (49%), adică 1.544 doar cu `GB-PPON` și 396 fără identificator. E încă un bias posibil.

### Mixul pe diviziuni SIC (cele 200 de rânduri din fiecare cadru)

| | A | B |
|---|---|---|
| top 10 | 43: 22 · 62: 18 · 70: 14 · 85: 11 · 96: 9 · 41: 9 · 46: 9 · 77: 7 · 86: 7 · 74: 7 | 43: 32 · 70: 24 · 62: 23 · 82: 22 · 46: 16 · 78: 9 · 74: 8 · 63: 8 · 69: 6 · 32: 6 |
| producție (10–33), total | 21 | 22 |
| 70100 (sedii centrale) | 3 | 9 |
