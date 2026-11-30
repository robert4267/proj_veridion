# 03c. Conturile iXBRL din Companies House ca sursă de numere de TVA

Decizia: `decizii.md`, rândul 55. Testează indiciul din enunț despre identificatori adiacenți: conturile depuse la CH conțin numărul de TVA?

## Predicție (scrisă înainte de descărcare și de rulare, 27.11.2026)

- Un fișier zilnic de conturi (`Accounts_Bulk_Data-2026-11-27.zip`, 151.773.253 bytes după `Content-Length`) are câteva mii de fișiere iXBRL/HTML, între 5.000 și 20.000.
- Cuvântul „VAT” apare în 5–15% din fișiere, aproape mereu în note („VAT recoverable”, „Taxation and social security including VAT”), nu ca număr de înregistrare. Conturile micro și „filleted” au foarte puțin text.
- „VAT” urmat la mică distanță de un număr de 9 cifre sau cu prefix GB: sub 1% din fișiere.
- Dintre acești candidați, mai puțin de jumătate trec checksum-ul, pentru că mulți vor fi sume sau alte numere.
- Concluzia pe care o aștept: conturile iXBRL nu sunt o sursă utilă la scară. Pot cel mult confirma un număr găsit în altă parte.

## Cum rulez

`python scripts/ixbrl_probe.py data/raw/Accounts_Bulk_Data-2026-11-27.zip`

## Rezultat

_după rulare_
