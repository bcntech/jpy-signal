#!/usr/bin/env python3
"""Jutarnja procena jacine po instrumentu (jedinice kao u JForex panelima, ali pojednostavljeno).

Upotreba:  python3 skripta/procena.py cene1.json [cene2.json ...]
cene*.json: izlaz Twelve Data get_time_series (1day), kljucevi su simboli (EUR/USD, ...).
Cita podaci.txt i signal.txt iz repozitorijuma. Ne koristi nikakve kljuceve.
"""
import datetime as dt
import json
import math
import os
import re
import sys
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import napredno  # noqa: E402
import pracenje  # noqa: E402

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
PAIRS = ["EUR/USD", "GBP/USD", "USD/JPY", "USD/CHF", "AUD/JPY", "XAU/USD",
         "EUR/JPY", "GBP/JPY", "AUD/CAD", "GBP/AUD", "USD/MXN", "USD/NOK", "NZD/USD"]
BR_IDEJA = 5
GOVOR_DANA = 3.0
# rezervne kamate (%), samo ako nema ni u signal.txt ni u podaci.txt (RATE_AUD/CAD/NOK se citaju same); proveri CHF i MXN povremeno
KAMATA_DEF = {"AUD": 4.85, "CAD": 2.75, "CHF": 0.0, "XAU": 0.0, "MXN": 6.25, "NOK": 4.5}  # provereno 22.12.2026
YLD = {"USD": "US2Y", "EUR": "DE2Y", "GBP": "UK5Y", "JPY": "JP2Y", "CAD": "CA2Y", "NOK": "NO3Y", "AUD": "AU6M", "CHF": "CH10Y"}   # CH: 2g se objavljuje mesecno, 10g dnevno
AU_SKALA = 1.72   # 6m kamata se pomera slabije od 2g prinosa


def lv(z, cap):
    """sigma -> jedinice: zasicenje na 2 sigme, korak 2/cap, od 0.25 sigme najmanje 1."""
    a = abs(z)
    s = int(round(min(a, 2.0) / (2.0 / cap)))
    if a >= 0.25 and s == 0:
        s = 1
    return int(math.copysign(s, z)) if s else 0


# --- KALIBRACIJA (2017-04 do 2026-12, 10 parova; grana "kalibracija") ---
# 1 jedinica = 0.15 sigme nedeljnog pomeraja cene za RAZL, RIZIK, NAFTA i BAKAR.
# VEZA (23.12.2026) = tezina iz ZAJEDNICKE regresije sva cetiri segmenta (2023-2026), da se isto ne broji dvaput.
# Segment se koristi samo ako mu je znak isti u sve 4 godine i tezina bar 0.10, inace 0.
# Provera na nevidjenim 2025-26 (tezine iz 2023-24): veza sa kretanjem 0.36, ranije 0.25. Ovo OBJASNJAVA kretanje, ne predvidja ga.
UNIT = 0.15
# Kad nijedna valuta para nema svoj prinos, RAZL gleda americki 2g prinos.
VALUTE = ["XAU", "EUR", "GBP", "AUD", "NZD", "USD", "CAD", "CHF", "NOK", "MXN", "JPY"]
VEZA_RAZL = {"XAU/EUR": 0.17, "XAU/GBP": 0.0, "XAU/AUD": 0.17, "XAU/NZD": 0.12, "XAU/USD": 0.27, "XAU/CAD": 0.22, "XAU/CHF": 0.13, "XAU/NOK": 0.0, "XAU/MXN": 0.2, "XAU/JPY": 0.0, "EUR/GBP": 0.24, "EUR/AUD": 0.28, "EUR/NZD": 0.0, "EUR/USD": 0.42, "EUR/CAD": 0.38, "EUR/CHF": 0.28, "EUR/NOK": 0.28, "EUR/MXN": 0.0, "EUR/JPY": 0.38, "GBP/AUD": 0.29, "GBP/NZD": 0.13, "GBP/USD": 0.33, "GBP/CAD": 0.38, "GBP/CHF": 0.19, "GBP/NOK": 0.36, "GBP/MXN": 0.0, "GBP/JPY": 0.34, "AUD/NZD": 0.29, "AUD/USD": 0.33, "AUD/CAD": 0.32, "AUD/CHF": 0.21, "AUD/NOK": 0.35, "AUD/MXN": 0.0, "AUD/JPY": 0.27, "NZD/USD": 0.36, "NZD/CAD": 0.3, "NZD/CHF": 0.0, "NZD/NOK": 0.24, "NZD/MXN": -0.34, "NZD/JPY": 0.13, "USD/CAD": 0.5, "USD/CHF": 0.43, "USD/NOK": 0.43, "USD/MXN": 0.0, "USD/JPY": 0.52, "CAD/CHF": 0.33, "CAD/NOK": 0.41, "CAD/MXN": 0.0, "CAD/JPY": 0.45, "CHF/NOK": 0.21, "CHF/MXN": 0.0, "CHF/JPY": 0.31, "NOK/MXN": 0.0, "NOK/JPY": 0.35, "MXN/JPY": 0.0}
VEZA_RIZIK = {"XAU/EUR": 0.0, "XAU/GBP": 0.0, "XAU/AUD": -0.15, "XAU/NZD": 0.0, "XAU/USD": 0.0, "XAU/CAD": 0.0, "XAU/CHF": 0.0, "XAU/NOK": 0.0, "XAU/MXN": 0.0, "XAU/JPY": 0.0, "EUR/GBP": -0.14, "EUR/AUD": -0.47, "EUR/NZD": -0.36, "EUR/USD": 0.22, "EUR/CAD": -0.1, "EUR/CHF": 0.0, "EUR/NOK": -0.3, "EUR/MXN": -0.27, "EUR/JPY": 0.0, "GBP/AUD": -0.32, "GBP/NZD": -0.21, "GBP/USD": 0.34, "GBP/CAD": 0.0, "GBP/CHF": 0.22, "GBP/NOK": -0.17, "GBP/MXN": -0.2, "GBP/JPY": 0.23, "AUD/NZD": 0.24, "AUD/USD": 0.48, "AUD/CAD": 0.42, "AUD/CHF": 0.43, "AUD/NOK": 0.0, "AUD/MXN": 0.0, "AUD/JPY": 0.42, "NZD/USD": 0.42, "NZD/CAD": 0.24, "NZD/CHF": 0.34, "NZD/NOK": 0.0, "NZD/MXN": 0.0, "NZD/JPY": 0.34, "USD/CAD": -0.31, "USD/CHF": 0.0, "USD/NOK": -0.33, "USD/MXN": -0.31, "USD/JPY": 0.0, "CAD/CHF": 0.0, "CAD/NOK": -0.21, "CAD/MXN": -0.18, "CAD/JPY": 0.22, "CHF/NOK": -0.29, "CHF/MXN": -0.23, "CHF/JPY": 0.11, "NOK/MXN": 0.0, "NOK/JPY": 0.31, "MXN/JPY": 0.24}
VEZA_NAFTA = {"EUR/AUD": -0.24, "EUR/USD": -0.26, "EUR/CAD": -0.35, "EUR/NOK": -0.41, "GBP/AUD": -0.18, "GBP/USD": -0.23, "GBP/CAD": -0.27, "GBP/NOK": -0.35, "AUD/NZD": 0.19, "AUD/JPY": 0.14, "NZD/CAD": -0.16, "NZD/NOK": -0.31, "CAD/CHF": 0.31, "CAD/NOK": -0.16, "CAD/JPY": 0.15, "CHF/NOK": -0.34, "NOK/JPY": 0.23}
VEZA_BAKAR = {"XAU/EUR": 0.34, "XAU/GBP": 0.31, "XAU/AUD": 0.27, "XAU/NZD": 0.25, "XAU/USD": 0.38, "XAU/CAD": 0.34, "XAU/CHF": 0.38, "XAU/JPY": 0.38, "EUR/AUD": -0.15, "EUR/CAD": 0.1, "EUR/CHF": 0.17, "EUR/JPY": 0.21, "GBP/AUD": -0.16, "GBP/NZD": -0.11, "GBP/JPY": 0.12, "AUD/USD": 0.22, "AUD/CAD": 0.25, "AUD/CHF": 0.21, "AUD/JPY": 0.22, "NZD/CAD": 0.18, "NZD/CHF": 0.16, "NZD/JPY": 0.22, "USD/CAD": -0.1, "USD/NOK": -0.14, "USD/MXN": -0.15, "CAD/NOK": -0.11, "CAD/MXN": -0.13, "CHF/NOK": -0.12, "NOK/JPY": 0.15, "MXN/JPY": 0.16, "CHF/MXN": -0.13}
# Za ove segmente veza sa buducom cenom nije izmerena/dokazana, pa imaju isti skroman opseg (procena).
CAP_CENA, CAP_KAMATA, CAP_COT, CAP_GOVOR, CAP_VEZA = 3, 3, 3, 4, 6
# POVRATAK je POSEBAN broj (ne ulazi u zbir): FER do 4 + PREJAKO do 2
CAP_FER, CAP_OKRET = 4, 2
PREJAKO = 1.5    # 20-dnevni pomeraj u sigmama za upozorenje
PRAG_IDEJE = 5
RISK_NORM = 2.02


def beograd(utc):
    """'YYYY-MM-DD HH:MM' UTC -> datum u Beogradu"""
    t = dt.datetime.strptime(utc, "%Y-%m-%d %H:%M").replace(tzinfo=dt.timezone.utc)
    return t.astimezone(ZoneInfo("Europe/Belgrade")).date()


def sve_cene(prices):
    """Cene svih kombinacija iz vec skinutih parova (samo zakljucne; bez dodatnih poziva)."""
    u = usd_vrednost(prices)
    out = {}
    for i, a in enumerate(VALUTE):
        for b in VALUTE[i + 1:]:
            k = a + "/" + b
            if k not in prices and a in u and b in u:
                out[k] = [(d, u[a][d] / u[b][d], None, None) for d in sorted(set(u[a]) & set(u[b]))]
    return out


def usd_vrednost(prices):
    """Vrednost svake valute u dolarima, po datumu."""
    p = {k: {r[0]: r[1] for r in v} for k, v in prices.items()}
    u = {}
    for c in ("XAU", "EUR", "GBP", "NZD"):
        if c + "/USD" in p:
            u[c] = p[c + "/USD"]
    for c in ("CHF", "NOK", "MXN", "JPY"):
        if "USD/" + c in p:
            u[c] = {d: 1.0 / v for d, v in p["USD/" + c].items()}
    if "AUD/JPY" in p and "JPY" in u:
        u["AUD"] = {d: v * u["JPY"][d] for d, v in p["AUD/JPY"].items() if d in u["JPY"]}
    if "AUD/CAD" in p and "AUD" in u:
        u["CAD"] = {d: u["AUD"][d] / v for d, v in p["AUD/CAD"].items() if d in u["AUD"]}
    if u:
        u["USD"] = {d: 1.0 for d in next(iter(u.values()))}
    return u


def roba_niz(prices, sym):
    """Cena robe prema korpi valuta (ne u dolarima), da ne ponavlja sam dolar: [(datum, vrednost)]."""
    u = usd_vrednost(prices)
    cc = [c for c in VALUTE if c != "XAU"]
    if sym not in prices or any(c not in u for c in cc):
        return []
    v = []
    for d, c in [(r[0], r[1]) for r in prices[sym]]:
        if all(d in u[x] for x in cc):
            v.append((d, c / math.exp(sum(math.log(u[x][d]) for x in cc) / len(cc))))
    return v


def roba_z(prices, sym):
    v = [x[1] for x in roba_niz(prices, sym)][-60:]
    return price_z(v, 5) if len(v) > 30 else None


def units(z, cap):
    """sigma -> jedinice: 1 jedinica = 2/cap sigme."""
    return max(-cap, min(cap, int(round(z * cap / 2.0))))


def cap_of(r):
    return min(CAP_VEZA, int(round(2.0 * abs(r) / UNIT)))


def linked(z, r):
    if z is None:
        return 0
    z = max(-2.0, min(2.0, z))
    c = cap_of(r)
    return max(-c, min(c, int(round(z * r / UNIT))))


def load_prices(paths):
    out = {}
    for p in paths:
        j = json.load(open(p))
        for sym, v in j.items():
            if isinstance(v, dict) and "values" in v:
                rows = []
                for r in v["values"]:
                    d = dt.date.fromisoformat(r["datetime"][:10])
                    if d.weekday() < 5:
                        rows.append((d, float(r["close"]), float(r["high"]), float(r["low"])))
                rows.sort()
                out[sym] = rows
    return out


def load_series():
    ser = {}
    for line in open(os.path.join(ROOT, "podaci.txt"), encoding="utf-8"):
        if line.startswith("#") or not line.strip():
            continue
        k, d, v = line.strip().split(";")
        ser.setdefault(k, {})[d] = float(v)
    return ser


def load_signal():
    sig = {}
    for line in open(os.path.join(ROOT, "signal.txt"), encoding="utf-8"):
        m = re.match(r"^([A-Z]{3})\s+ton=\s*([+-]?[0-9.]+)\s+vreme=(\S+ \S+)\s+kamata=\s*([0-9.]*)", line)
        if m:
            t = dt.datetime.strptime(m.group(3), "%Y-%m-%d %H:%M").replace(tzinfo=dt.timezone.utc)
            sig[m.group(1)] = (float(m.group(2)), t, float(m.group(4)) if m.group(4) else None)
    return sig


def tone(sig, cur, now):
    if cur not in sig:
        return 0.0
    ton, t, _ = sig[cur]
    age = (now - t).total_seconds() / 86400.0
    return ton * max(0.0, 1.0 - age / GOVOR_DANA)


def rate(sig, cur, ser=None):
    if cur in sig and sig[cur][2] is not None:
        return sig[cur][2], "signal.txt"
    if ser and ser.get("RATE_" + cur):
        return series_vals(ser, "RATE_" + cur)[-1], "podaci.txt"
    if cur in KAMATA_DEF:
        return KAMATA_DEF[cur], "rezerva"
    return None, ""


def zchg(vals, n, win=260):
    """z-skor n-opazanja promene poslednje vrednosti prema istoriji tih promena."""
    if len(vals) < n + 60:
        return None
    ch = [vals[i] - vals[i - n] for i in range(n, len(vals))][-win:]
    mu = sum(ch) / len(ch)
    sd = math.sqrt(sum((c - mu) ** 2 for c in ch) / len(ch))
    if sd < 1e-9:
        return None
    return (ch[-1]) / sd


def level_z(vals, win):
    v = vals[-win:]
    if len(v) < 20:
        return None
    mu = sum(v) / len(v)
    sd = math.sqrt(sum((x - mu) ** 2 for x in v) / len(v))
    return None if sd < 1e-9 else (v[-1] - mu) / sd


def series_vals(ser, key):
    return [v for _, v in sorted(ser.get(key, {}).items())]


def yld_list(ser, key):
    d = ser.get(key, {})
    if key == "AU6M":
        return sorted((k, v * AU_SKALA) for k, v in d.items())
    return sorted(d.items())


def price_z(closes, n):
    rets = [math.log(closes[i] / closes[i - 1]) for i in range(1, len(closes))]
    sd = math.sqrt(sum(r * r for r in rets) / len(rets))
    if len(closes) <= n or sd == 0:
        return 0.0
    return math.log(closes[-1] / closes[-1 - n]) / (sd * math.sqrt(n))


def main():
    now = dt.datetime.now(dt.timezone.utc)
    duge = load_prices(sys.argv[1:])          # sva istorija (fer cena, opklade, dnevnik)
    duge.update(sve_cene(duge))
    prices = {k: v[-60:] for k, v in duge.items()}
    ser = load_series()
    sig = load_signal()
    notes = []
    # stanje rizika iz SPY
    spy = [r[1] for r in prices.get("SPY", [])]
    risk_z = price_z(spy, 10) if len(spy) > 12 else 0.0
    risk_u = lv(risk_z, 3)
    if "SPY" not in prices:
        notes.append("SPY nedostaje - RIZIK 0")
    # starost serija
    for cur, k in YLD.items():
        if k in ser and (now.date() - dt.date.fromisoformat(max(ser[k]))).days > 10:
            notes.append("%s star preko 10 dana, RAZL za %s je 0" % (k, cur))
            del ser[k]
    roba, roba_utc = {"NAFTA": roba_z(prices, "BNO"), "BAKAR": roba_z(prices, "CPER")}, now.strftime("%Y-%m-%d %H:%M")
    if None in roba.values():
        # nema cena robe u ulazu -> poslednja vrednost sa GitHub izvestaja, ako nije starija od 3 dana
        try:
            with open(os.path.join(ROOT, "izvestaj.json"), encoding="utf-8") as f:
                rj = json.load(f)["roba"]
            t0 = dt.datetime.strptime(rj["utc"], "%Y-%m-%d %H:%M").replace(tzinfo=dt.timezone.utc)
            if (now - t0).days < 3:
                roba, roba_utc = {k: rj[k] if v is None else v for k, v in roba.items()}, rj["utc"]
        except (OSError, ValueError, KeyError):
            pass
        for k, v in roba.items():
            if v is None:
                notes.append(k + " nedostaje, red je 0")
    for k in ("US2Y", "US10Y", "DE2Y", "UK5Y", "BOERATE", "JP2Y", "CA2Y", "NO3Y", "AU6M", "CH10Y"):
        if k in ser:
            last = max(ser[k])
            age = (now.date() - dt.date.fromisoformat(last)).days
            # Banka Engleske objavljuje sa kasnjenjem od oko 3 radna dana, to nije greska
            lim = 8 if k in ("UK5Y", "UK10Y", "BOERATE") else 6 if k in ("JP2Y", "CA2Y", "NO3Y", "AU6M", "CH10Y") else 4
            if age > lim:
                notes.append("%s star %d dana" % (k, age))
        else:
            notes.append("%s nema u podaci.txt" % k)
    for k, lim in (("VIX", 5), ("COT_EUR", 10)):
        if k in ser:
            age = (now.date() - dt.date.fromisoformat(max(ser[k]))).days
            if age > lim:
                notes.append("%s star %d dana" % (k, age))
        else:
            notes.append("%s nema u podaci.txt" % k)
    vix_z = level_z(series_vals(ser, "VIX"), 250)
    # zajednicki rizik: SPY 10d (gore = apetit) i VIX nivo (visok = strah), normirano na sigma 1
    risk_all = (risk_z - (vix_z if vix_z is not None else 0.0)) / RISK_NORM
    cotz = {}
    for c in ("EUR", "GBP", "JPY", "CHF", "AUD", "CAD", "NZD", "XAU", "MXN"):
        cotz[c] = level_z(series_vals(ser, "COT_" + c), 52)
    for p, rows in prices.items():
        if p not in ("SPY", "BNO", "CPER") and rows and (now.date() - rows[-1][0]).days > 4:
            notes.append("cena %s stara (%s)" % (p, rows[-1][0]))
    # promene prinosa (5 opazanja) po valuti
    ychg = {}
    for cur, key in YLD.items():
        lst = [v for _, v in yld_list(ser, key)]
        ychg[cur] = zchg(lst, 5)
    us10 = zchg([v for _, v in yld_list(ser, "US10Y")], 5)
    results = []
    izvedene = sorted(a + "/" + b for i, a in enumerate(VALUTE) for b in VALUTE[i + 1:]
                      if a + "/" + b in prices and a + "/" + b not in PAIRS)
    # fer cena: prinosi, berza, nafta i bakar kroz 120 dana
    def dn(lst):
        return [(dt.date.fromisoformat(d), v) for d, v in lst]
    zaj = [[(r[0], math.log(r[1])) for r in duge.get("SPY", [])]]
    zaj += [[(d, math.log(v)) for d, v in roba_niz(duge, x)] for x in ("BNO", "CPER")]
    fer_star = {}
    try:
        with open(os.path.join(ROOT, "izvestaj.json"), encoding="utf-8") as f:
            pj0 = json.load(f)
        t0 = dt.datetime.strptime(pj0["generisano_utc"], "%Y-%m-%d %H:%M").replace(tzinfo=dt.timezone.utc)
        if (now - t0).days < 3:
            fer_star = {k: x["fer"] for k, x in pj0.get("sve", {}).items() if x.get("fer")}
    except (OSError, ValueError, KeyError):
        pass

    def fer_par(pair):
        base, quote = pair.split("/")
        rz = None
        if base == "XAU":
            rz = [(d, -v) for d, v in dn(yld_list(ser, "US10Y"))]
        elif base in YLD and quote in YLD:
            lb, lq = dict(yld_list(ser, YLD[base])), dict(yld_list(ser, YLD[quote]))
            rz = dn((d, lb[d] - lq[d]) for d in sorted(set(lb) & set(lq)))
        elif base in YLD or quote not in YLD:
            rz = dn(yld_list(ser, YLD.get(base, "US2Y")))
        else:
            rz = [(d, -v) for d, v in dn(yld_list(ser, YLD[quote]))]
        if rz and all(zaj):
            f = napredno.fer_cena(duge[pair], [rz] + zaj)
            if f:
                return {"z": round(f[0], 2), "cena": float("%.6g" % f[1])}
        return fer_star.get(pair)
    prosirenja, bez_fer = {}, 0
    for pair in PAIRS + izvedene:
        if pair not in prices or len(prices[pair]) < 30:
            results.append((pair, None, {}, ["nema cena"]))
            continue
        base, quote = pair.split("/")
        closes = [r[1] for r in prices[pair]]
        rows = {}
        # CENA: trend 10d + zamah 3d + proseci 20/50, kao JEDAN segment (mere skoro isto, r 0.4-0.7)
        s20 = sum(closes[-20:]) / 20.0
        s50 = sum(closes[-50:]) / min(50, len(closes[-50:]))
        sma = (1 if closes[-1] > s20 else -1) + (1 if closes[-1] > s50 else -1)
        zc_ = (price_z(closes, 10) / 0.94 + price_z(closes, 3) / 0.98 + sma / 1.79) / 2.52
        rows["CENA"] = units(zc_, CAP_CENA)
        # poseban broj POVRATAK: udaljenost od fer cene + prejak pomeraj za 20 dana (postepeno od 1 do 2 sigme)
        z20 = price_z(closes, 20)
        w = max(0.0, min(1.0, abs(z20) - 1.0))
        okret = int(round(-math.copysign(CAP_OKRET, z20) * w)) if w > 0 else 0
        fer = fer_par(pair)
        if not fer:
            bez_fer += 1
        fer_u = max(-CAP_FER, min(CAP_FER, int(round(fer["z"] * CAP_FER / 2.0)))) if fer else 0
        prosirenja[pair] = {"fer": fer, "prejako": abs(z20) > PREJAKO, "z20": round(z20, 2),
                            "povratak": {"z": fer_u + okret, "FER": fer_u, "PREJAKO": okret, "max": CAP_FER + CAP_OKRET}}
        gv = tone(sig, base, now) - (tone(sig, quote, now) if quote != "USD" or base != "XAU" else 0.0)
        if base == "XAU":
            gv = -tone(sig, quote, now)
        rows["GOVOR"] = max(-4, min(4, int(round(gv))))
        rb, sb = rate(sig, base, ser)
        rq, sq = rate(sig, quote, ser)
        if base != "XAU" and rb is not None and rq is not None:
            rows["KAMATA"] = max(-CAP_KAMATA, min(CAP_KAMATA, int(round((rb - rq) / 1.15))))
        else:
            rows["KAMATA"] = 0
        # RAZL: 5-dnevna promena razlike prinosa x izmerena veza sa tim parom
        z = None
        if base == "XAU":
            z = -us10 if us10 is not None else None
        elif base in YLD and quote in YLD:
            lb = dict(yld_list(ser, YLD[base]))
            lq = dict(yld_list(ser, YLD[quote]))
            z = zchg([lb[d] - lq[d] for d in sorted(set(lb) & set(lq))], 5)
        elif base in YLD:
            z = ychg.get(base)
        elif quote in YLD and ychg.get(quote) is not None:
            z = -ychg[quote]
        elif base not in YLD and quote not in YLD:
            z = ychg.get("USD")
        rows["RAZL"] = linked(z, VEZA_RAZL[pair])
        # RIZIK: SPY i VIX kao JEDAN segment x izmerena veza para sa berzom
        rows["RIZIK"] = linked(risk_all, VEZA_RIZIK[pair])
        # NAFTA i BAKAR: petodnevni pomeraj x izmerena veza (prikazuju se samo gde veza postoji)
        for k, w in (("NAFTA", VEZA_NAFTA), ("BAKAR", VEZA_BAKAR)):
            if pair in w:
                rows[k] = linked(roba[k], w[pair])
        # COT: net pozicija spekulanata (nivo prema 52 nedelje), razlika baza - kotirana
        zb = cotz.get(base)
        zq = cotz.get(quote)
        if zb is not None and zq is not None:
            zc = (zb - zq) / 1.4
        elif zb is not None:
            zc = zb
        elif zq is not None:
            zc = -zq
        else:
            zc = None
        rows["COT"] = units(zc / 1.31, CAP_COT) if zc is not None else 0
        total = sum(rows.values())
        mx = (CAP_CENA + CAP_GOVOR + (CAP_COT if zc is not None else 0) + (0 if base == "XAU" else CAP_KAMATA)
              + cap_of(VEZA_RAZL[pair]) + cap_of(VEZA_RIZIK[pair])
              + cap_of(VEZA_NAFTA.get(pair, 0.0)) + cap_of(VEZA_BAKAR.get(pair, 0.0)))
        sg = 1 if total >= 0 else -1
        pro = sum(v * sg for v in rows.values() if v * sg > 0)
        con = sum(-v * sg for v in rows.values() if v * sg < 0)
        bars = prices[pair]
        if bars[-1][2] is None:
            results.append((pair, total, rows, [], pro, con, closes[-1], None, mx))
            continue
        atr = sum(b[2] - b[3] for b in bars[-15:-1]) / 14.0
        h, l, c = bars[-2][2], bars[-2][3], bars[-2][1]
        pv = (h + l + c) / 3.0
        lev = {"P": pv, "R1": 2 * pv - l, "S1": 2 * pv - h, "ATR": atr}
        results.append((pair, total, rows, [], pro, con, closes[-1], lev, mx))
    sve = [x for x in results if x[1] is not None]
    if bez_fer:
        notes.append("fer cena nedostaje za %d kombinacija" % bez_fer)
    # jacina valuta: prosek protiv svih ostalih valuta; zbir po parovima (osnovna +, kotirana -)
    cur = {}
    cnt = {}
    for r in results:
        if r[1] is None:
            continue
        b, q = r[0].split("/")
        cur[b] = cur.get(b, 0) + r[1]
        cur[q] = cur.get(q, 0) - r[1]
        cnt[b] = cnt.get(b, 0) + 1
        cnt[q] = cnt.get(q, 0) + 1
    results = [x for x in results if x[0] in PAIRS]
    # ispis
    print("PROCENA (nije UKUP iz panela) - %s UTC" % now.strftime("%Y-%m-%d %H:%M"))
    print("Rizik (SPY 10d z %+.2f -> %+d) | VIX z %s" % (risk_z, risk_u, ("%+.2f" % vix_z) if vix_z is not None else "n/a"))
    print("Roba prema korpi valuta, 5 dana: " + ", ".join("%s z %s" % (k, "n/a" if v is None else "%+.2f" % v) for k, v in roba.items()))
    print()
    for r in sorted([x for x in results if x[1] is not None], key=lambda x: -abs(x[1])):
        pair, total, rows = r[0], r[1], r[2]
        arrow = "\u25B2" if total > 0 else ("\u25BC" if total < 0 else "\u25CF")
        side = "BUY" if total > 0 else ("SELL" if total < 0 else "-")
        print("%s %s %+d od %d %s (cena %.5g | za %d, protiv %d)" % (pair, arrow, total, r[8], side, r[6], r[4], r[5]))
        print("   " + " ".join("%s %+d" % (k, v) for k, v in rows.items()))
        px = prosirenja[pair]
        pv = px["povratak"]
        print("   POSEBNO (van zbira) povratak %+d od %d: FER %+d PREJAKO %+d" % (pv["z"], pv["max"], pv["FER"], pv["PREJAKO"])
              + (" | fer cena %.5g" % px["fer"]["cena"] if px["fer"] else "")
              + (" | prejako otislo za 20 dana (z %+.1f)" % px["z20"] if px["prejako"] else "")
              + (" | PROTIV zbira" if pv["z"] * total < 0 and abs(pv["z"]) >= 3 else ""))
    for r in results:
        if r[1] is None:
            print(r[0], "-", ", ".join(r[3]))
    van = [x for x in sorted(sve, key=lambda x: -abs(x[1])) if x[0] not in PAIRS][:5]
    if van:
        print()
        print("Najjace medjusobne kombinacije van liste: " + ", ".join("%s %+d" % (x[0], x[1]) for x in van))
    print()
    print("Ideje nivoa (limit, samo ideja; pivot iz jucerasnjeg dana):")
    ideas = []
    top = [x for x in sorted([x for x in results if x[1] is not None], key=lambda x: -abs(x[1])) if x[1] != 0][:BR_IDEJA]
    for r in top:
        pair, total, lev = r[0], r[1], r[7]
        dp = 2 if "JPY" in pair else (2 if pair == "XAU/USD" else 5)
        if total > 0:
            e = lev["S1"]; sl = e - 0.5 * lev["ATR"]; tp = e + 0.8 * lev["ATR"]; side = "BUY limit"
        else:
            e = lev["R1"]; sl = e + 0.5 * lev["ATR"]; tp = e - 0.8 * lev["ATR"]; side = "SELL limit"
        cur_px = r[6]
        warn = ""
        if (total > 0 and e >= cur_px) or (total < 0 and e <= cur_px):
            e = cur_px
            warn = " (cena je vec iza nivoa, ulaz po trzistu)"
        print("  %s %s ulaz %.*f SL %.*f TP1 %.*f | ATR %.*f%s" % (pair, side, dp, e, dp, sl, dp, tp, dp, lev["ATR"], warn))
        if abs(total) < PRAG_IDEJE:
            warn += " (slab signal, zbir %+d)" % total
            print("     slab signal, zbir %+d" % total)
        ideas.append({"par": pair, "slab": abs(total) < PRAG_IDEJE, "strana": side, "ulaz": round(e, dp), "sl": round(sl, dp),
                      "tp1": round(tp, dp), "napomena": warn.strip(" ()").replace(") (", ", ")})
        sd = math.sqrt(sum(v * v for v in napredno.prinosi(prices[pair], 59).values()) / max(1, len(prices[pair]) - 1))
        ideas[-1]["raspon5"] = round(cur_px * sd * math.sqrt(5), dp)
        ideas[-1]["zbir"] = total
        ideas[-1]["povratak"] = prosirenja[pair]["povratak"]["z"]
    if not top:
        print("  nema")
    opk = napredno.opklade([(r[0], 1 if r[1] > 0 else -1) for r in top], duge)
    if top:
        print("  Stvarno nezavisnih opklada: %.1f od %d. Grupe istih: %s" % (
            opk["nezavisnih"], opk["ideja"], " | ".join(", ".join(g) for g in opk["grupe"])))
        for i in ideas:
            g = next(g for g in opk["grupe"] if i["par"] in g)
            i["isto_kao"] = g[0] if g[0] != i["par"] else None
            i["u_grupi"] = len(g)
    print()
    print("Jacina valuta (prosek po parovima):")
    for c, v in sorted(cur.items(), key=lambda x: -x[1] / cnt[x[0]]):
        print("  %s %+.1f" % (c, v / cnt[c]))
    # ista opklada na USD
    usd = [(r[0], r[1]) for r in results if r[1] is not None and "USD" in r[0].split("/") and r[0] != "XAU/USD"]
    usd_long = [p for p, t in usd if (t < 0 and p.endswith("/USD") or t > 0 and p.startswith("USD/"))]
    xr = [x for x in results if x[0] == "XAU/USD" and x[1] is not None]
    if xr and xr[0][1] < 0:
        usd_long.append("XAU/USD")
    print()
    print("Parovi koji igraju na jak USD: %s" % (", ".join(usd_long) if usd_long else "nijedan"))
    if notes:
        print("Upozorenja: " + "; ".join(notes))
    # GOVOR info
    print("Tonovi: " + ", ".join("%s %+.1f" % (c, tone(sig, c, now)) for c in ("USD", "EUR", "GBP", "JPY")))
    out_json = os.environ.get("IZVESTAJ_JSON")
    if out_json:
        # prethodni izvestaj (isti fajl pre upisa) -> razlika zbira i cene
        pre, pre_utc, juce = {}, None, None
        try:
            with open(out_json, encoding="utf-8") as f:
                pj = json.load(f)
            pre = {x["par"]: x for x in pj.get("parovi", [])}
            pre_utc = pj.get("generisano_utc")
            # "juce" = poslednji izvestaj prethodnog dana (po Beogradu); vazi ceo dan
            juce = pj.get("juce")
            if pre_utc and beograd(pre_utc) < beograd(now.strftime("%Y-%m-%d %H:%M")):
                juce = {"utc": pre_utc, "parovi": {k: {"zbir": x["zbir"], "cena": x["cena"]} for k, x in pre.items()}}
        except (OSError, ValueError):
            pass
        # dnevnik: prvi izvestaj radnog dana, posle 6h po Beogradu
        bg = now.astimezone(ZoneInfo("Europe/Belgrade"))
        novi = []
        if bg.weekday() < 5 and bg.hour >= 6:
            idx = {i["par"]: i for i in ideas}
            for r in results:
                if r[1] is None:
                    continue
                k, i = r[0], idx.get(r[0])
                pr = napredno.prinosi(prices[k], 59)
                novi.append({"datum": bg.date().isoformat(), "bar": prices[k][-1][0].isoformat(), "par": k, "zbir": str(r[1]),
                             "povratak": str(prosirenja[k]["povratak"]["z"]),
                             "spojeno": str(r[1] + prosirenja[k]["povratak"]["z"]), "cena": repr(r[6]),
                             "sd": "%.6f" % math.sqrt(sum(v * v for v in pr.values()) / len(pr)),
                             "ideja": "" if not i else i["strana"].split()[0] + (" trziste" if "iza nivoa" in i["napomena"] else " limit"),
                             "ulaz": i["ulaz"] if i else "", "sl": i["sl"] if i else "", "tp": i["tp1"] if i else "",
                             "ishod5": "", "ideja_ishod": ""})
        tacnost = napredno.dnevnik(os.path.join(ROOT, "dnevnik.csv"), bg.date().isoformat(), novi, duge)
        # pracenje pravila: broj bez GOVORA + FER (bez trgovanja); greska ovde ne sme da obori izvestaj
        prac = None
        try:
            stanje = {r[0]: (r[1] - r[2].get("GOVOR", 0) + prosirenja[r[0]]["povratak"]["FER"], r[7]["ATR"], prosirenja[r[0]]["povratak"]["FER"]) for r in results
                      if r[0] in pracenje.PAROVI and r[1] is not None and r[7] and prosirenja[r[0]]["fer"]}
            u = {c: v[max(v)] for c, v in usd_vrednost(prices).items() if v}
            prac = pracenje.obradi(os.path.join(ROOT, "pracenje.json"), bg, stanje, prices, lambda c: u[c] / u["CHF"],
                                   lambda c: rate(sig, c, ser)[0] or 0.0, pracenje.odluke(os.path.join(ROOT, "kalendar.json"), bg),
                                   pracenje.sitne(os.environ.get("SITNE_JSON"), bg.tzinfo))
            print()
            print(pracenje.tekst(prac))
        except Exception as e:  # noqa
            print("Pracenje nije uspelo:", type(e).__name__, e)
        data = {
            "generisano_utc": now.strftime("%Y-%m-%d %H:%M"),
            "rizik": {"spy_z": round(risk_z, 2), "spy_jedinice": risk_u,
                      "vix_z": None if vix_z is None else round(vix_z, 2)},
            "roba": {"utc": roba_utc, "NAFTA": None if roba["NAFTA"] is None else round(roba["NAFTA"], 2),
                     "BAKAR": None if roba["BAKAR"] is None else round(roba["BAKAR"], 2)},
            "parovi": [{"par": r[0], "zbir": r[1], "cena": r[6], "za": r[4], "protiv": r[5], "max": r[8], "redovi": r[2], **prosirenja[r[0]]}
                       for r in sorted([x for x in results if x[1] is not None], key=lambda x: -abs(x[1]))],
            "prethodno_utc": pre_utc,
            "juce": juce,
            "sve": {x[0]: {"z": x[1], "max": x[8], "cena": x[6], "za": x[4], "protiv": x[5], "r": x[2], **prosirenja[x[0]]} for x in sve},
            "valute": {c: round(v / cnt[c], 1) for c, v in cur.items()},
            "usd_opklada": usd_long,
            "ideje": ideas,
            "opklade": opk,
            "kalendar": napredno.kalendar(os.path.join(ROOT, "kalendar.json"), now),
            "tacnost": tacnost,
            "pracenje": prac,
            "tonovi": {c: round(tone(sig, c, now), 1) for c in ("USD", "EUR", "GBP", "JPY")},
            "upozorenja": notes,
        }
        for x in data["parovi"]:
            if x["par"] in pre:
                x["razlika"] = x["zbir"] - pre[x["par"]]["zbir"]
                x["razlika_cena"] = round(x["cena"] - pre[x["par"]]["cena"], 5)
        with open(out_json, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=1)
        # mali fajl za JForex panele: par;zbir;povratak;FER;PREJAKO;max;fer_cena;prejako(0/1);strana;ulaz;SL;TP1  (ulaz samo za ideje sa stranice)
        idx = {i["par"]: i for i in ideas if not i["slab"]}
        with open(os.path.join(ROOT, "panel.txt"), "w", encoding="utf-8", newline="\n") as f:
            f.write("#utc=%s\n" % data["generisano_utc"])
            for r in results:
                if r[1] is None:
                    continue
                x, i = prosirenja[r[0]], idx.get(r[0])
                v = x["povratak"]
                f.write(";".join(str(k) for k in (r[0], r[1], v["z"], v["FER"], v["PREJAKO"], v["max"], x["fer"]["cena"] if x["fer"] else "",
                                                  int(x["prejako"]), i["strana"].split()[0] if i else "-", i["ulaz"] if i else "-",
                                                  i["sl"] if i else "-", i["tp1"] if i else "-")) + "\n")


if __name__ == "__main__":
    main()
