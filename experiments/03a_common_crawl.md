# 03a. Common Crawl ca înlocuitor al citirii live

Decizia: `decizii.md`, rândul 29.

## Predicție (scrisă înainte de rulare, 26.11.2026)

- CDX-ul va da din nou 502/504 la o parte din interogări (în `00_env.md` a reușit o rulare din patru). Cu retry, mă aștept să obțin un răspuns pentru cel puțin 80% din domenii.
- Pe A (site-uri mai mari) cam 70% din domenii au cel puțin o captură în CC-MAIN-2026-47. Pe B cam 40%, pentru că site-urile mici sunt crawlate rar.
- Din cele 8 VRN-uri găsite live în trecerea principală, CC găsește același număr la 4–6. Ratează la site-urile fără captură pe pagina care conține numărul.
- Numere noi, pe care trecerea live nu le-a găsit: 0–2.
- Costul: în jur de 1 interogare CDX și 4–6 citiri Range pe firmă, cam 100–300 KB comprimați pe firmă. E mai ieftin decât citirea live, dar nu mai complet.

## Cum rulez

`python scripts/cc_probe.py`

## Rezultat (rulare 26.11.2026, 13:58 UTC)

Date brute: `data/cc/cc_probe_20261126T135813Z.jsonl` (ignorat de git). Intrarea sunt cele 46 de firme din pilot cu site găsit (29 pe A, 17 pe B), inclusiv cele 10 ale auditului, cu rezultatele primei treceri. User-Agent-ul e cel din `env_check`. `CONTACT_EMAIL` nu e completat în `.env`, deci cererile au plecat cu „contact: unset”. Pauza între cereri a fost de cel puțin 1,1 s.

| | A (n = 29) | B (n = 17) |
|---|---|---|
| CDX a răspuns (după retry) | 28 | 16 |
| CDX fără răspuns | 1 (paycomplete.com: 504, 502, apoi 400) | 1 (brightstartmilk.com: 504, 502, 502, 502) |
| domenii cu cel puțin o captură HTML 200 | 23 (79%, IC 62–90%) | 6 (35%, IC 17–59%) |
| domenii din care am citit cel puțin o pagină aleasă | 22 | 3 |
| firme cu VRN găsit live | 7 | 1 |
| CC a găsit același VRN | 5 din 7 | 0 din 1 |
| CC a găsit alt VRN sau unul ratat live | 0 | 0 |
| cereri pe firmă (medie / mediană / max) | 3,4 / 3 / 8 | 2,1 / 1 / 5 |
| bytes pe firmă (medie / mediană / max) | 125 KB / 73 KB / 688 KB | 20 KB / 0 / 181 KB |

În total: 134 de cereri și 4,1 MB pentru 46 de firme. Statusurile CDX pe toate încercările: 200 ×29, 404 ×15 (fără capturi), 502 ×13, 504 ×9, 400 ×1. Prima încercare a dat 5xx la 14 din 46 de domenii.

Cele 3 VRN-uri ratate de CC:
- **Handrail (B):** domeniul nu are nicio captură în CC-MAIN-2026-47.
- **Dell (A):** 18 capturi pe dell.com, dar niciuna nu e home, contact, terms, privacy sau about. Pagina vendor-info, unde e numărul, nu e printre ele.
- **Knowles (A):** numărul e pe subdomeniul pch.knowlesfleet.com, iar interogarea s-a făcut pe knowlesfleet.com/*. Din domeniul principal s-a citit doar pagina de contact.

Toate potrivirile regexului au trecut checksum-ul și toate sunt VRN-uri deja găsite live. Regexul nou (cu limite de cuvânt, „VAT” case-sensitive) n-a dat nicio potrivire falsă. Pe zensar.com, unde regexul vechi prindea „privatnosti”, n-a dat nimic.

Numere noi de verificat la HMRC: **0**. `03_to_verify.csv` are doar antetul.

### Comparat cu predicția

- CDX cu răspuns pentru cel puțin 80% din domenii: **da**, 44/46 (96%), dar doar datorită retry-ului: 30% din primele încercări au dat 5xx.
- Capturi pe A în jur de 70%: **aproape**, 79%. Pe B în jur de 40%: **aproape**, 35%.
- Același VRN la 4–6 din 8: **da**, 5/8.
- Numere noi 0–2: **da**, 0.
- Costul, 1 interogare CDX și 4–6 citiri pe firmă, 100–300 KB: **mai mic decât am prezis**. A: 3,4 cereri și 125 KB în medie. B: 2,1 cereri și 20 KB, pentru că majoritatea n-au capturi.

### Concluzie

Pe A, Common Crawl dă aproape același rezultat ca citirea live (5 din 7 numere), fără să atingă site-urile firmelor. Pe B ajută puțin, pentru că 65% din domenii nu au nicio captură în crawl-ul curent. CC nu aduce numere noi, deci nu rezolvă scăderea de la „site găsit” la „TVA pe site”. Poate doar înlocui citirea live pe site-urile mari. Instabilitatea CDX rămâne: fără retry, 30% din interogări ar fi eșuat.
