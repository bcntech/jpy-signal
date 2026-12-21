#!/usr/bin/env python3
"""Dnevno preuzimanje javnih makro podataka u podaci.txt (bez ikakvih kljuceva).

Format reda:  KLJUC;YYYY-MM-DD;vrednost
Zaglavlje (#) sadrzi vreme azuriranja i status svakog izvora.
Ako izvor ne uspe, stari redovi tog kljuca ostaju (nikad se ne brise).
"""
import datetime as dt
import json
import os
import re
import sys
import time
import urllib.request

KEEP = 400          # koliko poslednjih opazanja se cuva po kljucu
UA = {"User-Agent": "Mozilla/5.0 (podaci-skripta)"}
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "podaci.txt")

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


T0 = time.time()
BUDGET = 400   # sekundi ukupno; posle toga se preostali izvori preskacu


RAW = {}


def get(url, tries=None, timeout=None):
    if tries is None:
        tries = 1 if "fred.stlouisfed" in url else 2
    if timeout is None:
        timeout = 30 if "fred.stlouisfed" in url else 25
    last = None
    for i in range(tries):
        if time.time() - T0 > BUDGET:
            raise TimeoutError("budzet vremena potrosen")
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                txt = r.read().decode("utf-8", "replace")
                ln = txt.splitlines()
                RAW[url] = "\n".join(ln[:6] + ["..."] + ln[-3:])
                return txt
        except Exception as e:  # noqa
            last = e
            print("  greska:", url[:70], str(e)[:60], flush=True)
            time.sleep(2)
    raise last


def num(tok):
    tok = tok.strip().strip('"')
    if tok in ("", ".", "NA", "NaN", "null", "-"):
        return None
    try:
        return float(tok)
    except ValueError:
        return None


def parse_generic(txt):
    """CSV sa datumom YYYY-MM-DD u nekoj koloni i brojem posle njega."""
    out = {}
    if "<html" in txt[:500].lower() or "<!doctype" in txt[:500].lower():
        raise ValueError("HTML umesto podataka")
    for line in txt.splitlines():
        if ";" in line:   # Bundesbank: separator ; a decimalni zarez (3,03)
            toks = [t.replace(",", ".") for t in line.split(";")]
        else:
            toks = line.split(",")
        for i, t in enumerate(toks):
            t = t.strip().strip('"')
            if DATE_RE.match(t):
                for t2 in toks[i + 1:]:
                    v = num(t2)
                    if v is not None:
                        out[t] = v
                        break
                break
    return out


def parse_stooq(txt):
    out = {}
    if "Date,Open" not in txt[:200]:
        raise ValueError("nije Stooq CSV")
    for line in txt.splitlines()[1:]:
        p = line.split(",")
        if len(p) >= 5 and DATE_RE.match(p[0]):
            v = num(p[4])
            if v is not None:
                out[p[0]] = v
    return out


def parse_dbnomics(txt):
    j = json.loads(txt)
    docs = j["series"]["docs"][0]
    out = {}
    for p, v in zip(docs["period"], docs["value"]):
        if v is not None and v != "NA" and DATE_RE.match(p):
            out[p] = float(v)
    return out


def fred(sid):
    return ("https://fred.stlouisfed.org/graph/fredgraph.csv?cosd=2025-06-01&id=" + sid, parse_generic)


def bbk(key):
    return ("https://api.statistiken.bundesbank.de/rest/data/BBSSY/" + key + "?format=csv&startPeriod=2025-06-01", parse_generic)


def bbk_dl(key):
    return ("https://www.bundesbank.de/statistic-rmi/StatisticDownload?tsId=BBSSY." + key
            + "&its_csvFormat=en&its_fileFormat=csv&mode=its", parse_generic)


def ecb(path):
    return ("https://data-api.ecb.europa.eu/service/data/" + path + "?format=csvdata&startPeriod=2025-06-01", parse_generic)


def dbn(path):
    return ("https://api.db.nomics.world/v22/series/" + path + "?observations=1", parse_dbnomics)


def stooq(sym):
    return ("https://stooq.com/q/d/l/?s=" + sym + "&i=d", parse_stooq)


# kljuc -> lista izvora (probaju se redom, prvi koji da podatke pobedjuje), (min, max) dozvoljeni opseg
SERIES = {
    "DE2Y": ([bbk("D.REN.EUR.A610.000000WT0202.A"), bbk_dl("D.REN.EUR.A610.000000WT0202.A"),
              dbn("ECB/YC/B.U2.EUR.4F.G_N_A.SV_C_YM.SR_2Y")], (-1, 10)),
    "DE10Y": ([bbk("D.REN.EUR.A630.000000WT1010.A"), bbk_dl("D.REN.EUR.A630.000000WT1010.A")], (-1, 10)),
    "CISS": ([ecb("CISS/D.U2.Z0Z.4F.EC.SS_CIN.IDX"), dbn("ECB/CISS/D.U2.Z0Z.4F.EC.SS_CIN.IDX")], (0, 1.5)),
    "SOV_EW": ([ecb("CISS/D.U2.Z0Z.4F.EC.SOV_EW.IDX"), dbn("ECB/CISS/D.U2.Z0Z.4F.EC.SOV_EW.IDX"),
                ecb("CISS/SOV_EW")], (0, 1.5)),
    "SOV_GDPW": ([ecb("CISS/D.U2.Z0Z.4F.EC.SOV_GDPW.IDX"), dbn("ECB/CISS/D.U2.Z0Z.4F.EC.SOV_GDPW.IDX"),
                  ecb("CISS/SOV_GDPW")], (0, 1.5)),
    "SS_BM": ([ecb("CISS/D.U2.Z0Z.4F.EC.SS_BM.IDX"), dbn("ECB/CISS/D.U2.Z0Z.4F.EC.SS_BM.IDX"),
               ecb("CISS/SS_BM")], (0, 1.5)),
    "US2Y": ([fred("DGS2")], (0, 15)),
    "US10Y": ([fred("DGS10")], (0, 15)),
    "ECBASSETSW": ([fred("ECBASSETSW")], (1e5, 1e8)),
    "EPU": ([fred("USEPUINDXD")], (0, 5000)),
    "VIX": ([fred("VIXCLS")], (0, 200)),
    "HYSPREAD": ([fred("BAMLH0A0HYM2")], (0, 50)),
}
YIELDS = {"DE2Y", "DE10Y", "US2Y", "US10Y"}


def clean_yields(d):
    """Izbacuje usamljeni skok (greska izvora): sused-sused <= 0.3, a tacka odstupa > 0.5 od proseka suseda."""
    ks = sorted(d)
    bad = []
    for i in range(1, len(ks) - 1):
        a, b, c = d[ks[i - 1]], d[ks[i]], d[ks[i + 1]]
        if abs(a - c) <= 0.3 and abs(b - (a + c) / 2) > 0.5:
            bad.append(ks[i])
    for k in bad:
        del d[k]
    return bad


def load_old(path):
    old = {}
    if not os.path.exists(path):
        return old
    for line in open(path, encoding="utf-8"):
        if line.startswith("#") or not line.strip():
            continue
        p = line.strip().split(";")
        if len(p) == 3 and DATE_RE.match(p[1]):
            try:
                old.setdefault(p[0], {})[p[1]] = float(p[2])
            except ValueError:
                pass
    return old


def main():
    old = load_old(OUT)
    status = []
    result = {}
    for key, (sources, (lo, hi)) in SERIES.items():
        print("serija", key, "t=%ds" % (time.time() - T0), flush=True)
        got = None
        errs = []
        for idx, (url, parser) in enumerate(sources):
            try:
                d = parser(get(url))
                d = {k: v for k, v in d.items() if lo <= v <= hi}
                if len(d) >= 5:
                    got = (idx, d)
                    break
                errs.append("izvor%d: premalo podataka (%d)" % (idx + 1, len(d)))
            except Exception as e:  # noqa
                errs.append("izvor%d: %s" % (idx + 1, str(e)[:60].replace("\n", " ")))
        merged = dict(old.get(key, {}))
        if got:
            merged.update(got[1])
            note = "OK izvor=%d novih=%d" % (got[0] + 1, len(got[1]))
        else:
            note = "NEUSPELO (ostaju stari podaci) " + " | ".join(errs)
        if key in YIELDS:
            removed = clean_yields(merged)
            if removed:
                note += " izbaceno=" + ",".join(removed[-3:])
        ks = sorted(merged)[-KEEP:]
        merged = {k: merged[k] for k in ks}
        result[key] = merged
        last = ks[-1] if ks else "nema"
        status.append("#STATUS %s %s zadnji=%s" % (key, note, last))

    with open(os.path.join(os.path.dirname(OUT), "uzorci.txt"), "w", encoding="utf-8") as f:
        for u, t in RAW.items():
            f.write("### " + u + "\n" + t[:900] + "\n\n")
    now = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M")
    lines = ["# podaci za JForex panele; format KLJUC;datum;vrednost; azurirano_UTC=" + now] + status
    for key in SERIES:
        for k in sorted(result[key]):
            lines.append("%s;%s;%s" % (key, k, repr(round(result[key][k], 6))))
    tmp = OUT + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")
    os.replace(tmp, OUT)
    print("\n".join(status))


if __name__ == "__main__":
    sys.exit(main())
