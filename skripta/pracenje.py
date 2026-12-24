"""Pracenje pravila sa istorijskog testa (24.12.2026). BEZ TRGOVANJA: samo zapis predloga i ishoda.
Broj = zbir bez reda GOVOR + FER (tako je i testirano). Jutro: |broj| >= 5. Popodne (samo ako par nema otvoren zapis): |broj| >= 6.
Ulaz po ceni u trenutku izvestaja, SL 1.5 i TP 2 prosecna dnevna kretanja (14 dana), najduze 5 radnih dana, jedan zapis po paru."""
import datetime as dt
import json

PAROVI = {"EUR/USD": 1.2, "GBP/USD": 1.5, "USD/JPY": 1.5, "GBP/JPY": 2.5, "USD/CHF": 1.5, "GBP/AUD": 3.0}   # trosak u pipsima
GRANICA = {"jutro": 5, "popodne": 6}
K_SL, K_TP, DANA = 1.5, 2.0, 7   # 7 kalendarskih = 5 radnih dana


def pip(par):
    return 0.01 if par.endswith("JPY") else 0.0001


def deo_dana(bg):
    """Izvestaji idu na 2 sata: jutro = prvi od 7 do 12h, popodne = prvi od 14:30 do 18h (Beograd)."""
    m = bg.hour * 60 + bg.minute
    if bg.weekday() > 4 or (bg.month, bg.day) in ((12, 25), (1, 1)):
        return None
    return "jutro" if 420 <= m < 720 else "popodne" if 870 <= m < 1080 else None


def proveri(n, bars, bg):
    """Da li je zapis zavrsen. Na dan ulaza racuna se samo novi vrh/dno napravljen POSLE ulaza. Isti dan i SL i TP = SL."""
    s = 1 if n["strana"] == "BUY" else -1
    for b in bars:
        d, h, l = b[0].isoformat(), b[2], b[3]
        if d < n["bar"] or h is None:
            continue
        if d == n["bar"]:
            h = h if h > n["h0"] else n["ulaz"]
            l = l if l < n["l0"] else n["ulaz"]
        if (l <= n["sl"]) if s > 0 else (h >= n["sl"]):
            return "SL", n["sl"]
        if (h >= n["tp"]) if s > 0 else (l <= n["tp"]):
            return "TP", n["tp"]
    if bg.replace(tzinfo=None) >= dt.datetime.fromisoformat(n["vreme"]) + dt.timedelta(days=DANA):
        return "istek", bars[-1][1]
    return None


def rezultat(n, cena, chf):
    s = 1 if n["strana"] == "BUY" else -1
    p = (cena - n["ulaz"]) * s / pip(n["par"]) - PAROVI[n["par"]]
    return round(p, 1), round(p * pip(n["par"]) * 1000 * chf, 2)


def obradi(put, bg, stanje, cene, chf):
    """stanje: {par: (broj, atr)}; cene: {par: [(dan, zakljucna, vrh, dno)]}; chf(valuta) = vrednost u CHF."""
    try:
        with open(put, encoding="utf-8") as f:
            j = json.load(f)
    except (OSError, ValueError):
        j = {"provere": {}, "nalozi": []}
    for n in j["nalozi"]:
        bars = cene.get(n["par"])
        if n["status"] != "otvoren" or not bars:
            continue
        k = proveri(n, bars, bg)
        c = k[1] if k else bars[-1][1]
        n["pips"], n["chf"] = rezultat(n, c, chf(n["par"][4:]))
        if k:
            n.update(status=k[0], izlaz=c, zatvoreno=bg.strftime("%Y-%m-%dT%H:%M"))
    dan, deo = bg.date().isoformat(), deo_dana(bg)
    if deo and deo not in j["provere"].get(dan, []):
        zauzeti = {n["par"] for n in j["nalozi"] if n["status"] == "otvoren"}
        vidjeno = 0
        for par in PAROVI:
            bars = cene.get(par)
            if par not in stanje or not bars or bars[-1][0].isoformat() != dan or bars[-1][2] is None:
                continue
            vidjeno += 1
            broj, atr = stanje[par]
            if par in zauzeti or abs(broj) < GRANICA[deo] or atr <= 0:
                continue
            s, c, dp = (1 if broj > 0 else -1), bars[-1][1], 3 if par.endswith("JPY") else 5
            j["nalozi"].append({"par": par, "deo": deo, "vreme": bg.strftime("%Y-%m-%dT%H:%M"), "bar": dan, "broj": broj,
                                "strana": "BUY" if s > 0 else "SELL", "ulaz": round(c, dp), "sl": round(c - s * K_SL * atr, dp),
                                "tp": round(c + s * K_TP * atr, dp), "h0": bars[-1][2], "l0": bars[-1][3],
                                "status": "otvoren", "pips": 0.0, "chf": 0.0})
        if vidjeno:
            j["provere"].setdefault(dan, []).append(deo)
    j["provere"] = dict(sorted(j["provere"].items())[-10:])
    with open(put, "w", encoding="utf-8") as f:
        json.dump(j, f, ensure_ascii=False, indent=1)
    gotovi = [n for n in j["nalozi"] if n["status"] != "otvoren"]

    def zb(l):
        return {"n": len(l), "dobitnih": sum(1 for n in l if n["pips"] > 0), "chf": round(sum(n["chf"] for n in l), 2)}
    return {"brojevi": {p: v[0] for p, v in stanje.items()}, "granice": GRANICA,
            "otvoreni": [n for n in j["nalozi"] if n["status"] == "otvoren"], "zadnji": gotovi[-6:][::-1],
            "ukupno": zb(gotovi), "jutro": zb([n for n in gotovi if n["deo"] == "jutro"]),
            "popodne": zb([n for n in gotovi if n["deo"] == "popodne"])}


def tekst(p):
    o = ["Pracenje pravila (bez trgovanja; broj = zbir bez GOVORA + FER; jutro 5, popodne 6):",
         "  brojevi: " + ", ".join("%s %+d" % (k, v) for k, v in p["brojevi"].items())]
    for n in p["otvoreni"]:
        o.append("  otvoren %s %s od %s (%s, broj %+d) ulaz %s SL %s TP %s sada %+.1f pipsa" % (
            n["par"], n["strana"], n["vreme"].replace("T", " "), n["deo"], n["broj"], n["ulaz"], n["sl"], n["tp"], n["pips"]))
    if not p["otvoreni"]:
        o.append("  nema otvorenih zapisa")
    u = p["ukupno"]
    o.append("  zavrseno %d, dobitnih %d, zbir %+.2f CHF na 0.001 lota (jutro %+.2f, popodne %+.2f)" % (
        u["n"], u["dobitnih"], u["chf"], p["jutro"]["chf"], p["popodne"]["chf"]))
    return "\n".join(o)
