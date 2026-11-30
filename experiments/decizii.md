# Jurnal de decizii

Deciziile de metodă, în ordine, cu obiecția și motivul. Numerele sunt cele la care trimite README-ul; lipsesc numerele unor corecturi mărunte de cod, care nu schimbă metoda sau cifrele.


| # | decizia | obiecția | dovezi | rezultat |
|---|---|---|---|---|
| 1 | `env_check.py`: verificările sunt independente | O excepție după descărcare pierdea toate rezultatele, scrise abia la final | Codul | Fiecare verificare rulează protejată și se scrie în JSONL imediat |
| 2 | Common Crawl: verific doar indexul | Pasul 3 are nevoie și de arhivă, care e alt host | Index și arhivă sunt servite separat | Am adăugat o cerere cu Range pentru o înregistrare WARC reală |
| 3 | Ponderile checksum-ului le confirm pe VRN-urile de test din sandbox | VRN-urile mock nu sunt garantat valide | Documentația nu garantează că sunt reale | Sandbox-ul rămâne pentru autentificare și forma răspunsului. Ponderile se verifică pe VRN-uri confirmate în producție |
| 6 | Cadrele de eșantionare | Tot CH-ul nu seamănă cu furnizorii unui producător | Clientul cumpără din anumite sectoare | Cadrul A: furnizori din Find a Tender. Cadrul B: firme CH active, aleatoare, din codurile SIC de la care cumpără un producător, fără firme dormant, stratificate pe categoria de conturi. Lista SIC e în `01_frames.md` |
| 7 | Common Crawl: o singură cerere la CDX | Au venit 504 și 502, deci arhiva n-a fost testată | `data/env/` | 4 încercări cu pauze (0/10/30/90 s). Nu declar Common Crawl „blocat” pe baza unor 5xx |
| 8 | Verificarea empirică a deciziei 3 | — | Din 40 de VRN-uri mock, 39 pică checksum-ul, cât ar da numere aleatoare | Decizia 3 rămâne |
| 9 | Cum verific numerele fără acces de producție la HMRC | Accesul la API durează circa 2 săptămâni și blochează pilotul | Pagina API v2.0 | Verific pe gov.uk/check-uk-vat-number, câte un număr. Nu automatizez formularul: e prea aproape de enumerare |
| 12 | Regulile de eligibilitate pentru cadrul B | „Active” e ambiguu, unele firme n-au SIC, codurile generice n-au regulă | `data/env/ch_snapshot_profile.json` | Exclud, în ordine: altă stare decât „Active”, conturi DORMANT, fără SIC principal, SIC 99999/74990 |
| 13 | Firmele fără conturi depuse în cadrul B | 27% din eligibile n-au depus conturi (probabil firme noi) | `frame_b.meta.json` | Rămân, ca strat separat, raportat separat |
| 14 | Sectoarele și straturile din B | — | `data/frame_b.meta.json` | Diviziuni SIC 10–33, 35–39, 43, 46, 49–53, 62–63, 69–74, 77–78, 80–82. 4 straturi, câte 50 de firme |
| 15 | Cadrul A fără filtru de sector | Se poate argumenta că și A ar trebui filtrat | A e definit de faptul că firma vinde sectorului public | Pe A aplic doar regulile r1–r4 |
| 16 | Alocarea pe straturi în A | Alocarea egală ar ascunde proporția reală de firme mari | `frame_a.meta.json` | A e aleator simplu. B rămâne cu alocare egală, iar cifrele agregate pe B se ponderează |
| 17 | Ponderea `GB-PPON` măsurată doar pe prima pagină | Decide cine intră în A | `count_fts_identifiers.py` | Recalculat pe toate cele 52 de pagini |
| 19 | Cât seamănă B cu furnizorii clientului | Producția e doar 22 din 200 în B | `01_frames.md` | A și B sunt prezentate ca două limite, nu ca populația clientului |
| 20 | Furnizorii fără `GB-COH` (49%) rămân în afara lui A | Potrivirea pe nume i-ar acoperi, dar complică metoda | `01_frames.md` | A rămâne „furnizori care își publică numărul CH” |
| 21 | Pilotul: 60 de firme | 5 ore e mult dacă scăderea principală se vede mai devreme | — | Rândurile alternează A/B, cu regulă de oprire după 40, scrisă dinainte |
| 22 | Sursa pentru pasul 3 | Depinde de unde se pierde pâlnia | `00_env.md` | Amânat până după pilot |
| 23 | Cum se face căutarea în pilot | Regulile trebuie să fie aceleași pe toate rândurile, iar fiecare rând să aibă dovadă | — | Regulă fixă: 2 căutări și cel mult 6 pagini pe firmă, cu URL-uri ca dovadă |
| 24 | Auditul pilotului | Un audit în care auditorul vede răspunsul măsoară doar precizia | — | Audit orb pe 10 rânduri (înlocuit de decizia 26) |
| 25 | Predicția înainte de pilot | O predicție scrisă după ce a început căutarea nu valorează nimic | — | Pilotul nu are predicție, iar `02_pilot.md` o spune |
| 26 | Auditul orb pe 10 firme | Fără un auditor uman separat se poate măsura doar acordul între două treceri | — | A doua trecere independentă pe cele 10 firme, raportată ca acord, nu ca recall |
| 27 | Cum verific numerele la HMRC | Riscul de enumerare vine din volum și din numere ghicite | — | Doar numerele găsite pe pagini (`02_to_verify.csv`), câte unul, în browser, cu pauze de cel puțin 10 s |
| 28 | Cererea de acces de producție la HMRC | Cere acceptarea termenilor și date personale | — | Nu o fac. Volumul pilotului nu are nevoie de ea |
| 29 | Sursa pentru pasul 3, după pilot | Scăderea mare e între „site găsit” și „TVA pe site” | `02_pilot.md` | Două experimente mici, cu predicție scrisă înainte: 03a Common Crawl, 03b Peppol |
| 30 | Forma finală, varianta simplă | Un crawler la scară nu ajută dacă site-urile nu arată numărul | — | Fără crawler. `python -m vatfind.run_all` reface offline toate cifrele din README |
| 33 | Reproducerea pe un checkout curat | Pe o clonă nouă `run_all` cădea: datele erau toate ignorate de git | Clonă nouă | Versionez cele 8 fișiere mici citite de `run_all`, fără nume sau adrese HMRC. Un test cere ca sumarul regenerat să fie identic |
| 35 | „Blocajul nu e crawl-ul”, în răspunsul scurt | A doua trecere a găsit 2 numere ratate de prima (AMETEK, B. Braun) | `pass2_agreement` | Răspunsul scurt spune acum că nu pot separa cât din scădere e a site-urilor și cât a citirii |
| 37 | `normalise()` tăia prefixele străine (DE169285327 devenea 169285327) | Un număr german ar fi trecut drept VRN UK | `tests/test_vatnum.py` | Orice literă în afară de prefixul GB sau XI respinge numărul |
| 43 | `normalise()` accepta orice 12 cifre ca formă de sucursală | Numerele de telefon sunt peste tot pe pagini | `tests/test_vatnum.py` | 12 cifre doar cu prefix GB/XI. Un șir care începe cu „+” e respins |
| 48 | Acordul VRN de 8/10 | 7 din cele 8 acorduri sunt firme unde nicio trecere n-a găsit un număr | `summary.json` | Raportez și acordul doar pe firmele unde una a găsit un număr: 1/3 |
| 52 | Două scripturi foloseau două regexuri diferite pentru TVA | `pilot_fetch` rata forme ca „GB 169 285 327” | `src/vatfind/extract.py` | Un singur extractor. Rerulat pe cele 22 de extrase salvate: niciun VRN nou pentru firmele căutate. Paginile întregi nu sunt păstrate, iar limita e în README |
| 54 | Costul Common Crawl din Partea 3 | Media pe firmele cu site era aplicată tuturor firmelor din B | `README.md` | Scalată cu ponderea firmelor cu site (53,4%): circa 2,1 milioane de cereri și 19 GB |
| 55 | Experiment 03c: conturile iXBRL ca sursă de numere | Indiciul din enunț despre identificatori adiacenți | `03c_ixbrl.md` | Predicția e scrisă înainte de descărcare |
| 56 | `same_entity` era o judecată caz cu caz | Pragul de potrivire pe nume trebuie să fie o regulă | `src/vatfind/names.py` | Regula e scrisă în cod și dă aceleași 8 etichete ca foaia pilotului |
| 59 | `same_entity` ignora forma juridică | „ACME PLC” și „ACME LIMITED” sunt entități diferite | `tests/test_names.py` | Forma juridică intră în comparație. HMRC fără formă juridică față de CH cu formă: „review”. Cele 8 etichete rămân aceleași |