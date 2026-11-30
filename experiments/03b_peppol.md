# 03b. Directorul Peppol ca sursă directă de numere de TVA

Decizia: `decizii.md`, rândul 29.

## Predicție (scrisă înainte de rulare, 26.11.2026)

- Termenii și robots.txt permit căutarea prin API-ul REST, dar s-ar putea să limiteze paginarea (un număr maxim de rezultate pe interogare). Dacă se poate pagina, cele 23.385 de participanți GB se citesc în câteva sute de cereri.
- Schemele: 0088 (GLN) și 9932 (TVA UK) domină. Cam 40% din participanți au 9932, iar restul sunt mai ales 0088, apoi 0060 (DUNS) și 0195. Unii participanți au mai multe identificatori.
- Peste 95% din VRN-urile din 9932 trec checksum-ul. Restul sunt greșeli de introducere.
- Potrivirea exactă pe numele normalizat cu o firmă CH activă: 40–60% din participanții 9932. Numele din Peppol sunt deseori comerciale sau cu „Ltd” scris altfel.
- În cadrele A sau B: aproape nimic, 0–5 firme. Cadrele au 400 de firme din milioane, iar Peppol GB e folosit mai ales de furnizorii sectorului public (NHS), deci, dacă apare ceva, apare pe A.
- Concluzia pe care o aștept: Peppol e o sursă exactă, dar îngustă. Acoperă sub 1% din firmele CH active.

## Cum rulez

`python scripts/peppol_probe.py`

## Rezultat: oprit la verificarea termenilor (26.11.2026, 13:58 UTC)

Conform regulii stabilite dinainte, primul pas a fost citirea robots.txt și a documentației. `scripts/peppol_probe.py` face doar acest pas, iar dovada e în `data/peppol/peppol_terms_check.json`.

- **robots.txt** (HTTP 200) începe cu „The search interface and bulk export paths are not intended for crawling.” Pentru `User-agent: *` interzice `/search/`, `/export/`, `/export1/` și pagina de căutare. API-ul REST e chiar `/search/1.0/json`.
- **Documentația API-ului** spune că o interogare nu poate întoarce mai mult de 1000 de rezultate (combinațiile `resultPageIndex`/`resultPageCount` peste 1000 dau 400) și că limita de ritm e 2 interogări pe secundă. Paginarea celor 23.385 de participanți GB într-o singură interogare nu e deci posibilă nici tehnic.
- Directorul are și un export complet zilnic, documentat cu limită de descărcări, dar și `/export/` e interzis în robots.txt.

**Rezultat: paginarea în bloc nu e permisă, așa că m-am oprit.** N-am făcut nicio cerere la `/search/` în acest experiment. Singura cerere de până acum a fost numărătoarea din `env_check` (pasul 0, 23.385 de participanți GB). Numărătoarea pe scheme, checksum-ul pe 9932, potrivirea cu CH și eșantionul de 20 nu s-au făcut, deci `03_to_verify.csv` nu conține rânduri din Peppol.

Comparat cu predicția: am prezis că termenii permit căutarea, dar ar putea limita paginarea. Limita de 1000 există, iar în plus robots.txt interzice explicit calea API-ului pentru acces automat. Restul predicțiilor nu se pot evalua.

Ce rămâne deschis (n-am făcut nimic din asta):
- interogări punctuale, câte o firmă, după `participant=iso6523-actorid-upis::9932:<vrn>` sau după nume, la verificarea unui furnizor anume (nu ca sursă în bloc);
- cerere de permisiune la OpenPeppol pentru export.
