# Pregătirea mediului (pasul 0)

Pașii de mai jos îi faci tu, cu conturile tale. Cheile ajung doar în `.env`, care e în `.gitignore`. Nu le lipi în cod, în chat sau în commit-uri.

## 1. Python și proiectul

Din PowerShell, în folderul proiectului (rădăcina repo-ului, unde e `pyproject.toml`):

```powershell
python --version              # trebuie >= 3.10
python -m venv .venv
.\.venv\Scripts\python -m pip install -e ".[dev]"
copy .env.example .env
```

Folosește mereu `.\.venv\Scripts\python`, nu `Activate.ps1`. Sub politica de execuție `Restricted` din Windows, `Activate.ps1` nu rulează, iar `pip install` de după ar instala în Python-ul global. Restul comenzilor din acest fișier se dau la fel: `.\.venv\Scripts\python scripts/env_check.py ...`.

Completează `CONTACT_EMAIL` în `.env`. Ajunge în header-ul User-Agent al `env_check.py`, `cc_probe.py` și `peppol_probe.py`, ca să știe un operator de site cine face cererile. `pilot_fetch.py` are un User-Agent fix, fără contact.

## 2. Aplicație pe HMRC Developer Hub (sandbox)

1. Intră pe https://developer.service.hmrc.gov.uk/developer/registration și fă-ți cont (e gratuit, verificarea e prin email).
2. După login: **Applications → Add an application to the sandbox**. Numele poate fi `vatfind-research`.
3. La **API subscriptions**, abonează aplicația la **Check a UK VAT number**. Notează ce versiune îți oferă (1.0 sau 2.0). E întrebarea deschisă nr. 2.
4. La **Client credentials**: copiază `Client ID` în `HMRC_SANDBOX_CLIENT_ID` și generează un `Client secret` în `HMRC_SANDBOX_CLIENT_SECRET`. Secretul se vede o singură dată.
5. În documentația API-ului (pagina "Check a UK VAT number" → secțiunea de test data / sandbox) caută VRN-urile de test. Notează 2–3 dintre ele, cu sursa. Le folosim doar ca să vedem că autentificarea, versiunea și forma răspunsului merg. Nu confirmă checksum-ul: VRN-urile mock nu sunt garantat valide. Ponderile se verifică în pilot, pe VRN-urile confirmate de HMRC în producție.

Aplicația de **producție** o cerem mai târziu, înainte de rularea reală. HMRC o aprobă manual și poate dura câteva zile, deci merită depusă imediat ce sandbox-ul merge.

## 3. Cheie Companies House API (opțional)

Snapshot-ul lunar nu are nevoie de cheie. Cheia ajută doar la verificări punctuale (o firmă după număr).

1. https://developer.company-information.service.gov.uk/ → **Register** / **Sign in** (contul Companies House).
2. **Your applications → Create an application**, mediul `Live`.
3. **Create new key → REST**. Copiaz-o în `CH_API_KEY`.

## 4. Rularea verificării

```powershell
.\.venv\Scripts\python scripts/env_check.py --test-vrn 553557881   # primul VRN mock din lista oficială HMRC (test-data/vrn.csv)
.\.venv\Scripts\python scripts/env_check.py --download-ch     # descarcă snapshot-ul (~500 MB) și numără rândurile
```

Rezultatul brut se adaugă în `data/env/env_check_<data>.jsonl`, câte o linie pe verificare. Tabelul afișat la final se copiază în `experiments/00_env.md`.
