# jpy-signal

- `signal.txt` - tonovi centralnih banaka (GOVOR), pise ga zakazani zadatak.
- `podaci.txt` - javni podaci koje panelima ne uspeva da skinu sami: nemacki prinosi 2g i 10g (Bundesbank)
  , ECB CISS stres i britanski prinosi/Bank Rate (BoE). Pise ih GitHub Actions (`.github/workflows/podaci.yml`, skripta `skripta/preuzmi.py`)
  radnim danima i subotom u 06:30 i 16:30 UTC. Format reda: `KLJUC;YYYY-MM-DD;vrednost` (tacka kao decimalni znak).
  Ne sadrzi nikakve kljuceve. Ako izvor ne uspe, stari redovi ostaju, a u zaglavlju (#STATUS) pise sta nije uspelo.
