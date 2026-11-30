# Verificarea manuală la HMRC

Până vine accesul de producție la API, fiecare număr găsit îl verific pe https://www.gov.uk/check-uk-vat-number.

Pași: 1) introduc VRN-ul fără "GB"; 2) notez în `data/verify/hmrc_manual_checks.csv` ora UTC, rezultatul, numele și codul poștal exact cum le afișează HMRC; 3) salvez pagina de rezultat (Ctrl+S sau screenshot) în `data/verify/evidence/` cu numele `<vrn>_<YYYYMMDDTHHMMSSZ>`, și pun numele fișierului în `evidence_file`.

Reguli: verific un număr o singură dată, apoi reverific doar ca test de stabilitate; nu verific numere care n-au fost găsite pe o pagină (fără ghicit sau enumerare); timpul pe verificare îl notez în `notes` la primele 10, ca să am o cifră pentru costul manual din Partea 3.

În repo intră doar agregatele (câte valide sau invalide, câte nume se potrivesc), nu numele și adresele.
