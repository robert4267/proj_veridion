# Se poate construi un set de date cu numerele de TVA ale firmelor din UK, din web-ul deschis?

Toate cifrele măsurate de mai jos vin din `results/summary.json`, regenerat cu `python -m vatfind.run_all` (sau `make all`), sau dintr-un fișier din `experiments/`, citat lângă cifră. Excepțiile sunt marcate: cifrele din enunț (4,2 milioane de firme, 2,18 milioane de înregistrări de TVA, clientul cu 40.000 de furnizori) și presupunerile de cost din Partea 3. Intervalele sunt Wilson 95%. Eșantioanele sunt mici, așa că intervalele sunt late, și le dau ca atare.

## 1. Răspunsul scurt

Parțial. Pe furnizorii din achizițiile publice (cadrul A, n = 30) am găsit un număr de TVA valid la HMRC și al firmei căutate la 6 din 30 (20,0%, IC 9,5–37,3%), iar pe firme alese aleator din sectoarele unui producător (cadrul B, ponderat) în jur de 5%, pe o singură firmă. Precizia e fragilă: 1 din cele 8 numere valide aparținea altei entități din grup (rata naivă de false positive: 12,5%, IC 2,2–47,1%). Scăderea mare e între „site găsit” și „TVA pe site”, iar datele mele nu pot separa cât din ea e a site-urilor și cât a fetcher-ului: pe audit, prima trecere a găsit doar 1 din cele 3 numere găsite de oricare trecere (IC 6,1–79,2%). Ideea cade la atribuire (numere de grup, pagini cu entități surori) și la verificarea HMRC la scară.

## 2. Partea 1: Cercetare

### Ce nu era evident

HMRC confirmă că un număr există și cui e înregistrat, dar nu-ți dă numărul unei firme. Problema reală e deci atribuirea fără ground truth: un număr valid pe pagina unei firme nu e automat al ei. Al doilea lucru neevident e numitorul. Enunțul dă circa 4,2 milioane de firme active și circa 2,18 milioane de înregistrări de TVA, inclusiv persoane fizice. În snapshot-ul CH din 01.11.2026 am numărat 4.621.848 de firme active fără conturi DORMANT (`experiments/00_env.md`), deci cifra din enunț e o altă tăietură, pe care n-am reprodus-o. Un „negăsit” poate însemna că firma nu e înregistrată în scopuri de TVA, nu că am ratat-o eu. Nu pot ști câte firme din eșantion au număr de TVA, deci nu pot calcula un recall adevărat.

### Jurnalul, în ordine

**Sursă:** mediul cloud în care a rulat prima versiune (v1).
**Mă așteptam:** să ajung la Companies House, HMRC și Common Crawl.
**Am rulat:** `python scripts/env_check.py` din mediul cloud.
**A ieșit:** toate cele 7 verificări au căzut cu `ProxyError` (`experiments/00_env.md`, rularea 1).
**Concluzie:** v1 n-a produs nicio cifră din cauza rețelei, nu a ideii. Tot restul a rulat de pe laptop.

**Sursă:** API-ul HMRC „Check a UK VAT number”.
**Mă așteptam:** v1.0 fără token să fie retras, iar v2.0 să ceară OAuth (predicția mea, scrisă înainte de rulare, cu 70% încredere, în `00_env.md`).
**Am rulat:** `env_check.py --test-vrn 553557881` pe sandbox.
**A ieșit:** v1.0 dă 404, și cu token. v2.0 dă 401 fără token și 200 cu token `client_credentials`. Documentația spune „Version 1 was removed on 17 February 2025”. Accesul de producție „should take around 2 weeks”, iar API-ul există „for the sole purpose of allowing traders to do due diligence” (`00_env.md`).
**Concluzie:** predicția a ieșit. Pentru pilot n-am cerut acces de producție (decizia 28 din `experiments/decizii.md`), iar numerele le-am verificat pe formularul public gov.uk.

**Sursă:** VRN-urile mock din sandbox-ul HMRC, ca test pentru ponderile checksum-ului.
**Mă așteptam:** să confirme ponderile.
**Am rulat:** `checksum_scheme()` pe cele 40 de numere din lista oficială de test.
**A ieșit:** 39 din 40 pică, unul trece. Cam atât ar trece și din numere aleatoare, circa 2 din 97 (`00_env.md`, decizia 8).
**Concluzie:** sandbox-ul nu poate valida ponderile. Le-am validat pe numerele confirmate în producție (mai jos: 10 din 10).

**Sursă:** Find a Tender (OCDS), pentru un cadru de furnizori reali.
**Mă așteptam:** ca majoritatea furnizorilor să aibă număr de Companies House (`GB-COH`).
**Am rulat:** 52 de pagini, 5.200 de release-uri, între 10.11.2026 și 26.11.2026 (`scripts/count_fts_identifiers.py`).
**A ieșit:** din 3.975 de furnizori distincți, 2.035 au `GB-COH` (51%), 1.544 au doar `GB-PPON` (39%) și 396 n-au niciun identificator (10%) (`experiments/01_frames.md`). Cei 2.035 de furnizori cu `GB-COH` dau 2.011 CRN-uri distincte, pentru că aceeași firmă apare uneori sub chei diferite (alt identificator primar sau alt nume).
**Concluzie:** cadrul A acoperă doar furnizorii care își publică numărul CH. Îl descriu exact așa, nu ca „furnizorii sectorului public”.

**Sursă:** indexul CDX Common Crawl.
**Mă așteptam:** să răspundă stabil.
**Am rulat:** `env_check.py` de patru ori la pasul 0, apoi `scripts/cc_probe.py` pe 46 de domenii.
**A ieșit:** la pasul 0 a reușit o rulare din patru, restul au dat 502 sau 504. În experimentul 03a prima încercare a dat 5xx la 14 din 46 de domenii. Cu retry (0, 10, 30, 90 s) au răspuns 44 din 46 (`results/summary.json`, `common_crawl_03a`).
**Concluzie:** CDX-ul se poate folosi doar cu retry și cache.

**Sursă:** Common Crawl ca înlocuitor al citirii live (experimentul 03a).
**Mă așteptam:** capturi pentru circa 70% din domeniile de pe A și 40% de pe B, același VRN la 4–6 din 8 și 0–2 numere noi (predicția din `experiments/03a_common_crawl.md`, scrisă înainte de rulare).
**Am rulat:** CC-MAIN-2026-47, cel mult 6 pagini HTML pe domeniu, citite cu Range.
**A ieșit:** pe A, 23 din 29 de domenii au capturi (79,3%, IC 61,6–90,2%). Pe B, 6 din 17 (35,3%, IC 17,3–58,7%). Același VRN ca la citirea live pentru 5 din 7 firme pe A (71,4%, IC 35,9–91,8%) și 0 din 1 pe B, 0 numere noi.
**Concluzie:** pe furnizorii din achizițiile publice (A) înlocuiește parțial citirea live (5 din 7); pe firmele aleatoare (B) aproape deloc, pentru că 65% din domenii n-au capturi. Pe A costă 3,4 cereri și 125 KB pe firmă în medie. Numere noi n-a adus.

**Sursă:** directorul Peppol, ca sursă directă de numere (participanții cu schema 9932 sunt VRN-uri UK).
**Mă așteptam:** să pot pagina cei 23.385 de participanți GB.
**Am rulat:** `scripts/peppol_probe.py`, care citește doar robots.txt și documentația.
**A ieșit:** robots.txt spune „The search interface and bulk export paths are not intended for crawling” și interzice `/search/` și `/export/`. Iar `/search/` e chiar API-ul REST. Documentația limitează o interogare la 1.000 de rezultate (`experiments/03b_peppol.md`).
**Concluzie:** m-am oprit fără să interoghez nimic. E o sursă pe care n-aș folosi-o fără permisiunea OpenPeppol.

### Ce am învățat din pagini, firmă cu firmă (pilotul)

- Site de grup cu entități surori (Sureserve). Pagina de birouri listează peste 6 entități surori, fiecare cu CRN și număr de TVA, dar nu și firma căutată. Un extractor naiv ar fi luat numărul valid al unei surori.
- Număr de TVA al altei entități din grup (Dell). Numărul de pe site e valid, dar HMRC îl arată pe numele altei entități din grupul Dell. E singurul false positive din rata naivă.
- CRN fără zerourile de la început. Apare la 5 firme (de ex. „Reg. No. 24869” pentru 00024869). Căutarea CRN-ului pe pagină trebuie să accepte ambele forme.
- Adrese vechi pe site (Knowles). Sediul afișat pe site e vechi, iar CH și HMRC dau alt cod poștal. Adresa de pe site nu e o dovadă bună de potrivire.
- Potrivire falsă de regex („privatnosti”). Un regex `VAT…` fără limite de cuvânt a prins „vat” din cuvântul sârbesc „privatnosti”. Acum există un singur extractor, `src/vatfind/extract.py`, folosit de ambele scripturi, care cere „VAT” ca cuvânt întreg. În 03a n-a dat nicio potrivire falsă.
- Brand absorbit de cumpărător (Natural HR). Domeniul trimite la pagina de login a firmei care a cumpărat-o.
- PDF-urile nu se citesc. Termenii și condițiile sunt adesea PDF. Fetcher-ul le descarcă, dar nu le parsează, deci acolo am putut rata numere.
- Site-uri care refuză fetcher-ul (403, 429, timeout): 3 pe A și 4 pe B. Le raportez separat, nu ca „negăsit”.

### Sursele, pe scurt

| sursă | stare | de ce |
|---|---|---|
| Companies House, snapshot lunar | folosită | cadrele A și B, CRN, stare, conturi, SIC |
| Find a Tender (OCDS) | folosită | cadrul A: furnizori reali, cu `GB-COH` |
| Căutare web + site-ul firmei | folosită | singura sursă care a dat numere în pilot |
| HMRC, formularul public gov.uk | folosită | verificarea fiecărui număr raportat |
| HMRC API v2.0 | testată doar în sandbox | producția cere aprobare (circa 2 săptămâni) și are scopul declarat „due diligence” |
| Common Crawl | testată (03a) | aceleași numere ca live pe A, acoperire slabă pe B, CDX instabil |
| Peppol | exclusă | robots.txt interzice API-ul și exportul |
| EORI (GB + VRN + 000) | netestată | ar confirma un VRN cunoscut, nu găsește unul nou |
| Conturile iXBRL din CH | netestată | ipoteză: unele conturi conțin numărul de TVA [NEVERIFICAT] |
| Plățile publicate de autoritățile publice (spend > £500) | netestată | listează furnizori, rar cu număr de TVA [NEVERIFICAT] |
| Agregatoare (vat-lookup.co.uk etc.) | exclusă | proveniență necunoscută. Am văzut numere acolo, dar nu le-am numărat |

## 3. Partea 2: PoC

### Eșantionul și de ce

Am folosit două cadre, pentru că un singur eșantion ar fi dat o cifră ușor de răstălmăcit (`experiments/01_frames.md`).

- Cadrul A: furnizorii din Find a Tender, cu `GB-COH`, care se leagă de CH și sunt eligibili după aceleași reguli r1–r4: 1.919 firme, din care am ales 200 aleator simplu (seed 20261126). L-am ales ca aproximare a furnizorilor care vând în achizițiile publice, deci firme cu o relație comercială formală, dar n-am dovadă că seamănă cu baza clientului. A nu are filtru de sector (decizia 15 din `experiments/decizii.md`) și conține doar furnizori care își publică numărul CH. Biasul: sectorul public cere mai multă conformitate, deci A e probabil o limită superioară.
- Cadrul B: firme CH active, fără conturi DORMANT, cu cod SIC în sectoarele de la care cumpără un producător: 1.852.453 de firme. Am ales câte 50 pe fiecare din cele 4 straturi după categoria de conturi (micro, small, medium_large, no_accounts_yet). Cifrele agregate pe B sunt ponderate cu populația straturilor. Biasul: SIC-ul e autodeclarat și adesea vechi, iar B e dominat de meserii, consultanță și IT. Persoanele fizice și parteneriatele fără număr CH nu sunt în niciun cadru.

Pilotul: primele 30 de firme din fiecare cadru, alternând A și B, adică 60 de firme (`experiments/02_pilot.md`).

### Metoda

Pentru fiecare firmă, cel mult 2 căutări web (nume + cod poștal, apoi nume scurt + „Ltd” + oraș, cu registrele și agregatoarele blocate) și cel mult 6 pagini din site, cu robots.txt respectat (`scripts/pilot_fetch.py`). Pe pagini se caută CRN-ul și un număr de TVA, iar fiecare potrivire se salvează cu URL, oră și context (`experiments/02_evidence/`). Fiecare număr găsit trece prin `normalise` și `checksum_scheme`, apoi prin checker-ul HMRC de pe gov.uk, verificat pe checker-ul gov.uk, câte unul, cu pauze de cel puțin 10 secunde (decizia 27). `same_entity` = y dacă numele de la HMRC e firma căutată, n dacă e altă entitate.

Efortul măsurat: pe A, 1,8 căutări și 4,67 pagini pe firmă. Pe B, 1,93 căutări și 1,7 pagini, pentru că multe firme n-au site (`summary.json`, `live_pass_effort`).

### Pâlnia

Treptele se numără independent: la Dell și Medic Mind site-ul arată TVA, dar nu CRN-ul firmei. „Site necitit” înseamnă că am găsit site-ul, dar fetcher-ul a primit 403, 429 sau timeout.

Cadrul A, neponderat, n = 30:

| treaptă | k/30 | % | IC Wilson 95% |
|---|---|---|---|
| site găsit | 29 | 96,7% | 83,3–99,4% |
| din care site necitit | 3 | 10,0% | 3,5–25,6% |
| CRN pe site | 14 | 46,7% | 30,2–63,9% |
| TVA pe site | 7 | 23,3% | 11,8–40,9% |
| valid la HMRC | 7 | 23,3% | 11,8–40,9% |
| aceeași entitate | 6 | 20,0% | 9,5–37,3% |

Pe cele 26 de site-uri citite, CRN-ul apare la 14 (53,8%, IC 35,5–71,2%).

Cadrul B, pe straturi (n prea mic pentru intervale pe strat):

| strat | n | site | necitit | CRN | TVA | HMRC valid | aceeași entitate |
|---|---|---|---|---|---|---|---|
| micro | 8 | 3 | 1 | 1 | 1 | 1 | 1 |
| small | 8 | 6 | 2 | 2 | 0 | 0 | 0 |
| medium_large | 8 | 5 | 1 | 2 | 0 | 0 | 0 |
| no_accounts_yet | 6 | 3 | 0 | 0 | 0 | 0 | 0 |

Ponderat pe B: site găsit 53,4%, site necitit 13,3%, CRN pe site 13,7%, TVA pe site 5,0%, valid 5,0%, aceeași entitate 5,0%. Cifra de 5% vine dintr-o singură firmă (Handrail, micro). O dau ca ordin de mărime, nu ca măsurătoare.

Scăderea mare e pe ambele cadre între „site găsit” și „TVA pe site”, cu rezerva din răspunsul scurt: „TVA pe site” înseamnă „găsit de fetcher în cel mult 6 pagini”. Când numărul a fost găsit, HMRC l-a confirmat de fiecare dată: 8/8 (IC 67,6–100%, `hmrc_valid_when_vat_on_site`).

### Metrici

| metrică | valoare | n | IC Wilson 95% | sursă |
|---|---|---|---|---|
| false positive naiv (valid la HMRC, altă entitate), A+B | 1/8 = 12,5% | 8 | 2,2–47,1% | `pilot_funnel.false_positive_same_entity_n` |
| VRN-uri confirmate care trec checksum-ul | 10/10 | 10 | 72,2–100% | `checksum` |
| acord între treceri: site găsit | 9/10 | 10 | 59,6–98,2% | `pass2_agreement` |
| acord: CRN pe site | 8/10 | 10 | 49,0–94,3% | `pass2_agreement` |
| acord: VRN | 8/10 | 10 | 49,0–94,3% | `pass2_agreement` |
| acord: toate trei | 7/10 | 10 | 39,7–89,2% | `pass2_agreement` |
| acord pe VRN, doar unde o trecere a găsit unul | 1/3 | 3 | 6,1–79,2% | `pass2_agreement.vrn_positive_agreement` |

Rata de false positive e naivă: e pe cele 8 numere valide din trecerea principală (7 pe A, 1 pe B), înainte de filtrul `same_entity`. FP-ul după filtru nu e măsurat independent: regula e acum cod (`src/vatfind/names.py`), dar pentru cele 8 etichete nu există un ground truth independent cu care să o compar. Rata ar fi greșită dacă grupurile cu numere comune sunt mai frecvente în populație decât în cele 60 de firme. Sureserve arată că se întâmplă: dacă socotesc și pagina ei drept candidat naiv (un extractor ar fi luat numărul unei surori), rata devine 2/9 (22,2%, IC 6,3–54,7%, calculat de mână cu `vatfind.stats.wilson`). Medic Mind l-am marcat y: numărul e tipărit lângă CRN-ul unei firme surori, dar HMRC numește chiar firma căutată.

Checksum-ul: cele 10 VRN-uri distincte confirmate de HMRC trec toate, 6 pe `mod97` și 4 pe `mod9755`. Un număr aleator trece cu probabilitatea de circa 2/97, deci 10 din 10 confirmă ambele scheme, inclusiv offsetul 55. n = 10 rămâne mic.

Acordul între treceri: aceeași metodă, rulare separată, pe cele 10 firme ale auditului. Măsoară cât de stabil e procesul, nu recall-ul față de un om. Acordul VRN de 8/10 arată bine doar pentru că la 7 firme nicio trecere n-a găsit un număr. Pe cele 3 firme unde una a găsit, acordul e 1/3. A doua trecere a găsit 2 numere valide pe care prima le ratase: AMETEK (prima primise HTTP 429) și B. Braun (pagina de imprint).

### Ce nu prind cifrele

- n = 30 pe cadru, o singură rulare principală. IC-urile sunt late, iar B se sprijină pe o firmă.
- Recall-ul adevărat nu se poate măsura: nu știu câte firme din eșantion sunt înregistrate în scopuri de TVA.
- Verificările HMRC s-au făcut pe 26.11.2026, între 13:35 și 13:48 (ora afișată de HMRC), fără bifa de dovadă, deci fără o referință de consultare salvată (`02_pilot.md`).
- PDF-urile, paginile încărcate din JavaScript și site-urile care au refuzat fetcher-ul nu au fost citite.
- `same_entity` e o regulă scrisă, în `src/vatfind/names.py`. Compar numele HMRC cu numele CH după normalizare: majuscule, punctuația devine spațiu, & devine AND, THE dispare, iar o coadă „T/A …” (trading as) se taie, deci contează numele legal. Forma juridică rămâne în comparație, cu LTD = LIMITED și P.L.C. = PLC, dar PLC, LIMITED și LLP rămân diferite. Rezultatul e y la același nume și aceeași formă, „review” când HMRC nu arată nicio formă juridică și CH arată una (de pildă „JOHN SMITH” față de „JOHN SMITH LIMITED”, care poate fi o persoană fizică), și n în rest, inclusiv la un nume gol sau la o entitate din același grup (Dell). Aplicată pe cele 8 numere, regula dă aceleași etichete ca foaia, deci rata naivă rămâne 1/8.
- Paginile din pilot nu sunt păstrate întregi. `pilot_fetch` a salvat doar extrase de ±150 de caractere în jurul potrivirilor, deci un extractor nou nu poate fi rerulat pe ele. Pe cele 22 de extrase, extractorul nou nu găsește niciun VRN nou pentru firmele căutate (decizia 52).

## 4. Partea 3: Cu resurse reale

### Cât ar ieși

Extrapolarea simplă (limitele Wilson pe strat × populația stratului, însumate): pe populația B de 1.852.453 de firme, circa 91.756 de numere atribuite corect, cu limite între 16.455 și 739.262 (0,9–39,9%). Limitele însumate pe straturi nu sunt un IC 95% pentru total. Sunt conservatoare, cu acoperire mai mare de 95%. Estimarea punctuală vine dintr-o singură firmă (Handrail, micro: 734.050 × 1/8). Spune doar că rata e sub două firme din cinci. Pe populația A de 1.919 firme: circa 384 (182–716).

Pentru clientul din enunț: 40.000 de furnizori, două treimi fără număr, adică circa 26.700. Nu știu cu care cadru seamănă, așa că dau ambele limite. Dacă seamănă cu A (20,0%, IC 9,5–37,3%), ar ieși cam 2.500–10.000 de numere. Dacă seamănă cu B (5%, limite 0,9–39,9%), cam 240–10.700, cu estimarea punctuală în jur de 1.300. Probabil mai puține în ambele cazuri: treimea pe care clientul o are deja e, cel mai probabil, cea ușoară. Persoanele fizice și parteneriatele din lista clientului nu sunt acoperite de niciun cadru.

### Costul per număr găsit

Din pâlnia măsurată (`live_pass_effort`): pe A găsesc un număr atribuit corect la fiecare 5 firme, deci 9 căutări și circa 23 de pagini per număr găsit. Pe B, la fiecare 30 de firme (o singură firmă găsită, deci cifra e fragilă), adică circa 58 de căutări și 51 de pagini.

Presupuneri, ca să pot pune bani: un API de căutare web comercial la circa 5 USD pe 1.000 de interogări [NEVERIFICAT], fetch și stocare neglijabile la scara asta și 2 minute de review uman per număr, la un cost de 20 USD pe oră [NEVERIFICAT, presupunere]. Verificarea HMRC nu costă bani, dar se face pe fiecare candidat, nu doar pe numerele bune (pe A, 7 candidați la 30 de firme), iar limita ei de ritm e necunoscută.

| | căutări / număr | cost căutare / număr | review / număr | total aproximativ |
|---|---|---|---|---|
| tip A | 9 | 0,045 USD | 0,67 USD | sub 1 USD |
| tip B | 58 | 0,29 USD | 0,67 USD | circa 1 USD, dar cu IC foarte larg |

Pe firmă, căutarea costă circa 0,009 USD pe A (1,8 căutări) și 0,01 USD pe B. Dacă presupunerea de 2 minute ține, review-ul uman domină, nu crawl-ul: pentru cei circa 26.700 de furnizori ai clientului, cu rata de pe A, înseamnă în jur de 5.300 de numere și circa 180 de ore de review. Cu Common Crawl în loc de citirea live, paginile costă în medie 3,4 cereri (CDX + Range) și 125 KB pe firmă cu site pe A, și 2,1 cereri și 20 KB pe B, unde 65% din domenii nu au nicio captură (`common_crawl_03a`). Mediile sunt pe firmele cu site găsit, deci le scalez cu ponderea lor: pe B, 53,4% (ponderat). Pentru cele 1.852.453 de firme din B: 1.852.453 × 0,534 ≈ 989.000 de firme cu site, × 2,1 ≈ 2,1 milioane de cereri (CDX + Range) și × 20 KB ≈ 19 GB citiți. La asta se adaugă căutarea web, de care e nevoie oricum ca să afli domeniul, și retry-urile: indexul a dat 5xx la prima încercare la 30% din interogări.

### Ce s-ar schimba cu resurse

- Crawl budget și proxy-uri: recuperează site-urile necitite (10% pe A, 13,3% ponderat pe B) și PDF-urile. Cât crește rata „TVA pe site” nu știu: auditul arată că citirea pierde numere (1 din 3 găsite), dar n = 3.
- Echipă de adnotare: după părerea mea, partea care contează cel mai mult. Scade false positive-urile prin review pe grupuri și entități surori, și dă un eșantion de audit măsurat pe lună.
- Date comerciale (bureau-uri de credit, furnizori de date B2B): probabil singura cale spre o acoperire mare pe B. N-am testat.
- Surse care ar putea crește randamentul, toate de testat: facturile și PDF-urile publice, conturile iXBRL din Companies House (ipoteză [NEVERIFICAT]) și rețelele de e-facturare, cu permisiune.

### Ce cade primul

1. Verificarea HMRC. Formularul web nu se automatizează, iar API-ul v2 cere aprobare de producție, are limite de ritm pe care nu le-am măsurat [NEVERIFICAT] și un scop declarat („due diligence”) care nu se potrivește ușor cu revânzarea.
2. Atribuirea. La scară vor fi mult mai multe pagini de grup ca Sureserve și numere de grup ca la Dell. Coada de review crește odată cu ele.
3. CDX-ul Common Crawl dă 5xx la prima încercare la 30% din interogări (14 din 46). La milioane de domenii trebuie folosit indexul columnar.

### Ce aș monitoriza

- Rata de invalidare la reverificarea lunară: numere care devin invalide la HMRC. Prag de alertă inițial, de calibrat: peste 2% într-o lună oprește publicarea până la review. 2% e o alegere a mea, nu o cifră măsurată. Rata reală de dezînregistrare o aflu abia după primele reverificări.
- Rata `same_entity = n` pe un eșantion de audit lunar, cu IC. Prag inițial, de calibrat: dacă limita de jos a IC-ului trece de 10%, opresc publicarea. L-am pus sub rata naivă măsurată (12,5%), pentru că după filtrul `same_entity` rata ar trebui să fie mai mică.
- Ponderea numerelor găsite pe pagini care listează mai multe entități.
- Rata de 5xx la CDX și rata de site-uri necitite.
- Rata de candidați care pică checksum-ul. Dacă crește brusc, s-a stricat extracția.

## 5. Subiecte de dezbatere

### (1) Checksum-ul îndreptat spre checker-ul HMRC

Checksum-ul lasă circa 2 combinații valide din 97, adică vreo 20 de milioane de numere de 9 cifre. Față de circa 2,18 milioane de înregistrări (cifra din enunț), cam unul din 9 numere care trec checksum-ul e înregistrat. De aceea checksum-ul e bun ca pre-filtru, dar nu dovedește nimic. Să le trimiți pe toate la HMRC ar însemna enumerarea serviciului. N-am făcut-o și n-aș face-o. E contrar scopului declarat („due diligence on VAT-registered businesses”) și pune pe serviciu o sarcină pe care nu e făcut s-o ducă. Nici n-ar rezolva problema: enumerarea îți spune că un număr există și pe ce nume e înregistrat, nu ce firmă CH este, deci ai avea tot o potrivire pe nume, la o scară mult mai mare. Se poate obiecta că datele sunt publice, număr cu număr. Cred că volumul și intenția schimbă natura folosirii. În pilot am verificat doar numere găsite pe pagini, câte unul.

### (2) Cum țin setul de date la zi

- Reverific periodic fiecare număr la HMRC. Rata de invalidare e semnalul de prospețime.
- Snapshot-ul CH lunar dă firmele noi, dizolvate sau intrate în lichidare. O firmă radiată își pierde numărul din setul de date.
- Re-crawl pe paginile unde am găsit numărul. Dacă numărul dispare sau se schimbă, intră la review.

Firmele noi apar fără număr de TVA o vreme, iar înregistrarea nu are un flux public pe care să-l urmăresc, deci asta rămâne o gaură. Reverificarea depinde și ea de HMRC, adică de primul punct din „Ce cade primul”.

### (3) Cum știu că e greșit la scară, fără ground truth

Nu pot măsura recall-ul. Pot măsura precizia. Concret: un eșantion de audit aleator în fiecare lună, cu IC Wilson. Invarianți: fiecare număr trece checksum-ul, e valid la HMRC, iar numele HMRC se potrivește cu firma. Pe lângă asta, rata de invalidare la reverificare. Cel mai bun test pe care nu l-am putut face: rularea oarbă pe treimea pe care clientul o are deja. Ar da un recall real pe furnizorii lui.

### (4) Surse pe care nu m-aș simți confortabil să le folosesc într-un produs vândut

- Verificările HMRC, ca serviciu de revânzare. Scopul declarat e „sole purpose ... due diligence”. Să folosesc checker-ul ca să construiesc un produs vândut e o zonă gri pe care aș clarifica-o întâi cu HMRC.
- Peppol. robots.txt interzice explicit căutarea și exportul automat.
- Paginile de rezultate ale motoarelor de căutare, citite direct (scraping). Termenii lor îl interzic. În pilot am folosit o unealtă de căutare web, nu am citit direct paginile de rezultate.
- Agregatoarele de TVA fără proveniență: nu știu de unde au numerele.
- Datele persoanelor fizice. Un comerciant persoană fizică are adresa de acasă în înregistrarea de TVA. Asta e dată personală sub GDPR. De aceea numele și adresele HMRC stau doar în `data/`, care nu e versionat. Aș vinde numărul și potrivirea, nu adresa.

## 6. Dincolo de UK

### Germania, comparată cu UK

În Germania numărul de TVA (USt-IdNr, `DE` + 9 cifre) trebuie afișat în Impressum, dacă firma are unul, conform §5 DDG [NEVERIFICAT, din memorie]. Dacă e așa, treapta „TVA pe site”, unde se pierd cele mai multe firme în UK, ar fi mult mai plină. N-am comparat Germania pe date. N-am avut timp pentru un al doilea eșantion și am ales să nu-l fac, în spiritul regulii mele de lucru, „fără overkill”. Tot ce scriu aici e deci din documentație și din memorie, nu măsurat. Impressum-ul conține de obicei și numărul din registrul comercial (HRB), deci atribuirea se mută de la potrivirea pe nume la încrederea în sursă: o pagină Impressum cu HRB-ul și USt-IdNr-ul aceleiași firme.

Verificarea e mai grea decât în UK. VIES confirmă un număr german, dar, din ce știu, nu întoarce numele și adresa pentru DE [NEVERIFICAT]. Confirmarea calificată a numelui și adresei trece prin serviciul BZSt, care cere numărul de TVA al celui care întreabă [NEVERIFICAT]. Pipeline-ul supraviețuiește. Doar treapta de verificare se schimbă, iar discovery-ul devine mai ușor.

### O țară unde numărul abia trebuie „descoperit”: România

În România codul de TVA e CUI/CIF-ul cu prefixul RO, iar ANAF are o căutare publică și un web service după CUI [NEVERIFICAT, n-am testat aici]. Registrul e deschis, deci problema de discovery practic dispare. Rămâne doar întrebarea dacă firma e înregistrată în scopuri de TVA, iar ANAF răspunde la ea. Pentru prioritatea pe piețe, părerea mea e că valoarea unui produs ca acesta e mică acolo, pentru că clientul își poate căuta singur numerele.

### Unde e cu adevărat greu

Unde nici site-urile nu afișează numărul, nici registrul nu e deschis, iar verificarea nu dă numele, problema e dublă, discovery și verificare. N-am testat nicio țară de felul acesta și nu numesc una din memorie. Pe baza a ce am văzut, UK e greu la discovery și ușor la verificare, iar Germania invers.

## 7. Cum am lucrat

Pașii din `experiments/` au predicție, rezultat și decizie (pilotul nu are predicție, decizia 25), iar toate deciziile sunt în `experiments/decizii.md`, în ordine, cu motivul lor. Deciziile de bază: cele două cadre (deciziile 6 și 12), verificarea HMRC prin checker-ul web, număr cu număr, în loc să aștept accesul la API (decizia 9), și regula „varianta simplă, fără overkill” (deciziile 13, 14, 30).


Auditul manual a fost înlocuit de o a doua trecere independentă (decizia 26), raportată ca acord între treceri, nu ca recall.

## 8. Rulare

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -e ".[dev]"
copy .env.example .env        # CONTACT_EMAIL; cheile HMRC sandbox doar pentru env_check
```

Comenzile cheamă direct Python-ul din `.venv`, fără `Activate.ps1`. Sub politica de execuție `Restricted` din Windows, `Activate.ps1` nu rulează, iar un `pip install` dat după el ar instala în Python-ul global.

Cifrele din README, offline, din `data/` (fără rețea):

```powershell
.\.venv\Scripts\python -m vatfind.run_all     # results/summary.json
.\.venv\Scripts\python -m pytest -q
.\.venv\Scripts\python -m ruff check src scripts tests
make all                                       # toate trei; doar unde există make și cu venv-ul activat, altfel comenzile de mai sus
```

Pe un checkout curat merge direct: fișierele mici din `data/` pe care le citește `run_all` sunt versionate (lista e în `.gitignore`), iar un test verifică că sumarul regenerat e identic cu `results/summary.json`. Restul din `data/` nu e versionat (snapshot-ul CH are circa 500 MB, iar `data/verify/hmrc_manual_checks.csv` conține nume și adrese HMRC; din el e versionată doar o copie cu VRN, oră și rezultat). Pentru a reface datele de la zero, pașii sunt în `SETUP.md`, iar scripturile în `scripts/`: `env_check.py`, `build_frame_a.py`, `build_frame_b.py`, `make_pilot_sheet.py`, `pilot_fetch.py`, `count_fts_identifiers.py`, `cc_probe.py`, `peppol_probe.py`, `ixbrl_probe.py`. Ele fac cereri în rețea. `cc_probe.py` lasă cel puțin 1,1 s între cereri și folosește User-Agent-ul din `.env`. `pilot_fetch.py` are propriul User-Agent, fără adresă de contact. În pilot a citit cel mult 6 pagini pe firmă fără pauză între ele; de la runda de debug lasă 1 s între pagini.

Limitări cunoscute ale scripturilor (din testarea black-box, runda 3; niciuna nu schimbă cifrele, toate refuză în loc să scrie ceva greșit):

- `count_fts_identifiers.py` numără doar paginile cu nume numeric `1.json`…`N.json`. Un `0.json` e refuzat cu mesajul „missing: []”, care nu spune că pagina 0 e problema. Alte nume (`page_000.json`, `notes.json`) sunt ignorate fără avertisment, deși `--help` spune `*.json`. O ediție repetată în aceeași pagină e raportată ca „already seen on an earlier page”.
- `make_pilot_sheet.py` cere `frame_a.csv` în UTF-8 (cu sau fără BOM). Un CSV salvat de Excel ca „CSV” simplu (cp1252) e refuzat cu „not UTF-8. Nothing written.” Salvați-l ca „CSV UTF-8”.
- `pilot_fetch.py` caută CRN-ul ca secvență de cifre în text, deci îl poate găsi și în interiorul unui număr de TVA de pe aceeași pagină. Rezultatele pilotului sunt verificate manual, așa că nu afectează cifrele.

Structura: `src/vatfind/vatnum.py` (normalizare și checksum), `src/vatfind/stats.py` (Wilson), `src/vatfind/run_all.py` (sumarul), `experiments/` (fiecare pas, cu predicție, rezultat și decizie), `tests/`.

## 9. Surse

- Companies House, Free Company Data Product: https://download.companieshouse.gov.uk/en_output.html (snapshot 01.11.2026)
- Find a Tender, API OCDS: https://www.find-tender.service.gov.uk/api/1.0/ocdsReleasePackages
- HMRC, Check a UK VAT number: https://www.gov.uk/check-uk-vat-number
- HMRC, VAT Registered Companies API v2.0: https://developer.service.hmrc.gov.uk/api-documentation/docs/api/service/vat-registered-companies-api/2.0
- HMRC, date de test pentru sandbox: https://github.com/hmrc/vat-registered-companies-api/blob/main/public/api/conf/2.0/test-data/vrn.csv
- Common Crawl, indexul CC-MAIN-2026-47: https://index.commoncrawl.org/
- Directorul Peppol: https://directory.peppol.eu/robots.txt și https://directory.peppol.eu/public/menuitem-docs-rest-api
