# jpy-signal

- `signal.txt` - tonovi centralnih banaka (GOVOR), pise ga zakazani zadatak.
- `podaci.txt` - javni makro podaci (prinosi, ECB stres, FRED serije), pise ga GitHub Actions
  (`.github/workflows/podaci.yml`, skripta `skripta/preuzmi.py`) radnim danima 06:30 i 16:30 UTC.
  Ne sadrzi nikakve kljuceve. Ako izvor ne uspe, stari redovi ostaju, a u zaglavlju (#STATUS) pise sta nije uspelo.
