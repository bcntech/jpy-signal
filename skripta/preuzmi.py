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
BUDGET = 200   # sekundi ukupno; posle toga se preostali izvori preskacu


RAW = {}


CACHE = {}


def get(url, tries=None, timeout=None):
    if url in CACHE:
        return CACHE[url]
    txt = _get(url, tries, timeout)
    CACHE[url] = txt
    return txt


def _get(url, tries=None, timeout=None):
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
                raw = r.read()
                if url.endswith(".zip"):
                    import io
                    import zipfile
                    zf = zipfile.ZipFile(io.BytesIO(raw))
                    raw = zf.read(zf.namelist()[0])
                txt = raw.decode("utf-8", "replace")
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


def parse_boe(txt):
    """Bank of England IADB CSV: 'DD Mon YYYY,vrednost'."""
    out = {}
    if "<html" in txt[:500].lower() or "<!doctype" in txt[:500].lower():
        raise ValueError("HTML umesto podataka")
    for line in txt.splitlines():
        p = line.strip().split(",")
        if len(p) < 2:
            continue
        try:
            d = dt.datetime.strptime(p[0].strip(), "%d %b %Y").strftime("%Y-%m-%d")
            out[d] = float(p[1])
        except ValueError:
            continue
    return out


def boe(code):
    y = dt.datetime.now(dt.timezone.utc).year - 1
    return ("https://www.bankofengland.co.uk/boeapps/database/_iadb-fromshowcolumns.asp?csv.x=yes&Datefrom=01/Jan/%d"
            "&Dateto=now&SeriesCodes=%s&CSVF=TN&UsingCodes=Y&VPD=Y&VFD=N" % (y, code), parse_boe)


# Kad Banka Engleske pauzira (praznici), nastavak daje Riksbank (Svedska) za iste drzavne obveznice.
# Nivo se malo razlikuje, pa se na poslednju BoE vrednost dodaje samo PROMENA iz Riksbank serije.
RIKSBANK = {"UK5Y": "GBGVB5Y", "UK10Y": "GBGVB10Y"}


def nastavi_uk(key, boe_d):
    last = max(boe_d)
    if (dt.datetime.now(dt.timezone.utc).date() - dt.date.fromisoformat(last)).days <= 1:
        return {}
    od = (dt.date.fromisoformat(last) - dt.timedelta(days=10)).isoformat()
    do = dt.datetime.now(dt.timezone.utc).date().isoformat()
    j = json.loads(get("https://api.riksbank.se/swea/v1/Observations/%s/%s/%s" % (RIKSBANK[key], od, do)))
    r = {x["date"]: float(x["value"]) for x in j}
    if last not in r:
        raise ValueError("nema zajednickog datuma " + last)
    return {d: round(boe_d[last] + v - r[last], 4) for d, v in r.items() if d > last}


SNB_RSS = "https://www.snb.ch/public/en/rss/interestRates"


def parse_snb(tenor):
    """SNB nova tabela rendeiduebd (stara rendoblid stoji od 07/2025): Date;CHF;10J;vrednost. Objava jednom mesecno.
    Za 10g se dodaje dnevna vrednost iz SNB RSS-a."""
    def f(txt):
        out = {}
        for line in txt.splitlines():
            q = [x.strip() for x in line.replace('"', "").split(";")]
            if len(q) == 4 and DATE_RE.match(q[0]) and q[1] == "CHF" and q[2] == tenor + "J":
                v = num(q[3])
                if v is not None:
                    out[q[0]] = v
        if tenor == "10":
            try:
                for v, d in re.findall(r"CH: (-?[0-9.]+) R10 ([0-9]{4}-[0-9]{2}-[0-9]{2}) SNB Yield", get(SNB_RSS)):
                    out[d] = float(v)
            except Exception as e:  # noqa
                print("  SNB RSS nije uspeo:", type(e).__name__, flush=True)
        return out
    return f


def snb(tenor):
    y = dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=560)
    return ("https://data.snb.ch/api/cube/rendeiduebd/data/csv/en?fromDate=" + y.strftime("%Y-%m-%d")
            + "&dimSel=D0(CHF),D1(2J,10J)", parse_snb(tenor))


def parse_treasury(col):
    def f(txt):
        if "<html" in txt[:500].lower() or "<!doctype" in txt[:500].lower():
            raise ValueError("HTML umesto podataka")
        lines = txt.splitlines()
        hdr = [h.strip().strip('"') for h in lines[0].split(",")]
        if col not in hdr:
            raise ValueError("nema kolone " + col)
        ci = hdr.index(col)
        out = {}
        for line in lines[1:]:
            p = [x.strip().strip('"') for x in line.split(",")]
            if len(p) > ci and re.match(r"^\d\d/\d\d/\d{4}$", p[0]):
                v = num(p[ci])
                if v is not None:
                    out[p[0][6:10] + "-" + p[0][0:2] + "-" + p[0][3:5]] = v
        return out
    return f


def treasury(col):
    y = dt.datetime.now(dt.timezone.utc).year
    return ("https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/%d/all"
            "?type=daily_treasury_yield_curve&field_tdr_date_value=%d&page&_format=csv" % (y, y), parse_treasury(col))


def parse_vix(txt):
    """Cboe VIX_History.csv: DATE(MM/DD/YYYY),OPEN,HIGH,LOW,CLOSE"""
    if "<html" in txt[:500].lower():
        raise ValueError("HTML umesto podataka")
    out = {}
    for line in txt.splitlines():
        p = line.strip().split(",")
        if len(p) >= 5 and re.match(r"^\d\d/\d\d/\d{4}$", p[0]):
            v = num(p[4])
            if v is not None:
                out[p[0][6:10] + "-" + p[0][0:2] + "-" + p[0][3:5]] = v
    return out


def parse_cot(prefix):
    """CFTC legacy futures-only: kolone 3 = datum (YYYY-MM-DD), 9 i 10 = non-commercial long/short.
    Vrednost = net pozicija (long - short), isto kao u panelu."""
    def f(txt):
        if "<html" in txt[:500].lower():
            raise ValueError("HTML umesto podataka")
        out = {}
        for line in txt.splitlines():
            if not line.startswith('"' + prefix):
                continue
            p = [x.strip().strip('"') for x in re.split(r',(?=(?:[^"]*"[^"]*")*[^"]*$)', line)]
            if len(p) > 9 and DATE_RE.match(p[2]):
                lg, sh = num(p[8]), num(p[9])
                if lg is not None and sh is not None:
                    out[p[2]] = lg - sh
        if not out:
            raise ValueError("nema reda " + prefix)
        return out
    return f


def cot(prefix):
    y = dt.datetime.now(dt.timezone.utc).year
    return [("https://www.cftc.gov/files/dea/history/deacot%d.zip" % y, parse_cot(prefix)),
            ("https://www.cftc.gov/dea/newcot/deafut.txt", parse_cot(prefix))]


MOF = "https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/"


def parse_mof(txt):
    """Japan MoF: Date,1Y,2Y,...  (istorija do kraja proslog meseca + poseban fajl za tekuci mesec)"""
    out = {}
    for t in (txt, get(MOF + "jgbcme.csv")):
        for line in t.splitlines():
            q = line.split(",")
            m = re.match(r"^(\d{4})/(\d{1,2})/(\d{1,2})$", q[0].strip())
            if m and len(q) > 2:
                v = num(q[2])
                if v is not None:
                    out["%s-%02d-%02d" % (m.group(1), int(m.group(2)), int(m.group(3)))] = v
    return out


def parse_rba(series_id):
    """RBA tabela F1 (dnevna): kolona se trazi po 'Series ID', datum je DD-Mon-YYYY"""
    def f(txt):
        ci, out = None, {}
        for line in txt.splitlines():
            q = line.strip().split(",")
            if q[0] == "Series ID" and series_id in q:
                ci = q.index(series_id)
            elif ci is not None and len(q) > ci and re.match(r"^\d\d-[A-Z][a-z]{2}-\d{4}$", q[0]):
                v = num(q[ci])
                if v is not None:
                    out[dt.datetime.strptime(q[0], "%d-%b-%Y").strftime("%Y-%m-%d")] = v
        if ci is None:
            raise ValueError("nema serije " + series_id)
        return out
    return f


RBA_F1 = "https://www.rba.gov.au/statistics/tables/csv/f1-data.csv"


def boc(sid):
    return ("https://www.bankofcanada.ca/valet/observations/" + sid + "/csv?start_date=2025-06-01", parse_generic)


def norges(path):
    return ("https://data.norges-bank.no/api/data/" + path + "?format=csv&startPeriod=2025-06-01&locale=en", parse_generic)


def stooq(sym):
    return ("https://stooq.com/q/d/l/?s=" + sym + "&i=d", parse_stooq)


# kljuc -> lista izvora (probaju se redom, prvi koji da podatke pobedjuje), (min, max) dozvoljeni opseg
SERIES = {
    "DE2Y": ([bbk("D.REN.EUR.A610.000000WT0202.A"), bbk_dl("D.REN.EUR.A610.000000WT0202.A"),
              dbn("ECB/YC/B.U2.EUR.4F.G_N_A.SV_C_YM.SR_2Y")], (-1, 10)),
    "DE10Y": ([bbk("D.REN.EUR.A630.000000WT1010.A"), bbk_dl("D.REN.EUR.A630.000000WT1010.A")], (-1, 10)),
    "UK5Y": ([boe("IUDSNPY")], (-1, 15)),
    "UK10Y": ([boe("IUDMNPY")], (-1, 15)),
    "BOERATE": ([boe("IUDBEDR")], (0, 20)),
    "CH2Y": ([snb("2")], (-2, 10)),
    "CH10Y": ([snb("10")], (-2, 10)),
    "US2Y": ([treasury("2 Yr")], (0, 15)),
    "US10Y": ([treasury("10 Yr")], (0, 15)),
    "JP2Y": ([(MOF + "historical/jgbcme_all.csv", parse_mof)], (-1, 10)),
    "CA2Y": ([boc("BD.CDN.2YR.DQ.YLD")], (-1, 15)),
    "NO3Y": ([norges("GOVT_GENERIC_RATES/B.3Y.GBON")], (-1, 15)),
    "AU6M": ([(RBA_F1, parse_rba("FIRMMBAB180D"))], (-1, 15)),   # 2g prinos RBA daje samo jednom nedeljno
    "RATE_AUD": ([(RBA_F1, parse_rba("FIRMMCRTD"))], (-1, 20)),
    "RATE_CAD": ([boc("V39079")], (-1, 20)),
    "RATE_NOK": ([norges("IR/B.KPRA.SD.R")], (-1, 20)),
    "VIX": ([("https://cdn.cboe.com/api/global/us_indices/daily_prices/VIX_History.csv", parse_vix)], (3, 150)),
    "COT_EUR": (cot("EURO FX - CHICAGO"), (-1e6, 1e6)),
    "COT_GBP": (cot("BRITISH POUND"), (-1e6, 1e6)),
    "COT_JPY": (cot("JAPANESE YEN"), (-1e6, 1e6)),
    "COT_CHF": (cot("SWISS FRANC"), (-1e6, 1e6)),
    "COT_AUD": (cot("AUSTRALIAN DOLLAR"), (-1e6, 1e6)),
    "COT_CAD": (cot("CANADIAN DOLLAR"), (-1e6, 1e6)),
    "COT_NZD": (cot("NZ DOLLAR"), (-1e6, 1e6)),
    "COT_MXN": (cot("MEXICAN PESO"), (-1e6, 1e6)),
    "COT_XAU": (cot("GOLD - COMMODITY EXCHANGE"), (-1e6, 1e6)),
    "CISS": ([ecb("CISS/D.U2.Z0Z.4F.EC.SS_CIN.IDX"), dbn("ECB/CISS/D.U2.Z0Z.4F.EC.SS_CIN.IDX")], (0, 1.5)),
}
YIELDS = {"DE2Y", "DE10Y", "UK5Y", "UK10Y", "CH2Y", "CH10Y", "US2Y", "US10Y", "JP2Y", "CA2Y", "NO3Y", "AU6M"}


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
                if len(d) >= (1 if key.startswith("COT_") else 5):
                    got = (idx, d)
                    break
                errs.append("izvor%d: premalo podataka (%d)" % (idx + 1, len(d)))
            except Exception as e:  # noqa
                errs.append("izvor%d: %s" % (idx + 1, str(e)[:60].replace("\n", " ")))
        merged = dict(old.get(key, {}))
        if got:
            merged.update(got[1])
            note = "OK izvor=%d novih=%d" % (got[0] + 1, len(got[1]))
            if key in RIKSBANK:
                try:
                    nast = nastavi_uk(key, got[1])
                    if nast:
                        merged.update(nast)
                        note += " +Riksbank=%d(od %s)" % (len(nast), min(nast))
                except Exception as e:  # noqa
                    note += " Riksbank:%s" % str(e)[:50].replace("\n", " ")
        else:
            note = "NEUSPELO (ostaju stari podaci) " + " | ".join(errs)
        if key in YIELDS:
            removed = clean_yields(merged)
            if removed:
                note += " izbaceno=" + ",".join(removed[-3:])
        ks = sorted(merged)[-(30 if key.startswith("RATE_") else KEEP):]
        merged = {k: merged[k] for k in ks}
        result[key] = merged
        last = ks[-1] if ks else "nema"
        status.append("#STATUS %s %s zadnji=%s" % (key, note, last))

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
