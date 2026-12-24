"""Pracenje zavrsne verzije pravila (24.12.2026). BEZ TRGOVANJA: samo zapis predloga i ishoda. Pravila su zakljucana.
Broj = zbir bez reda GOVOR + FER (tako je i testirano). Jednom dnevno, u prvom jutarnjem izvestaju: |broj| >= 5.
Ulaz po ceni u trenutku izvestaja, SL 1.5 i TP 2 prosecna dnevna kretanja (14 dana), najduze 5 radnih dana, jedan zapis po paru,
bez ulaza na dan odluke Fed/ECB/BoE/BoJ za tu valutu, najvise 2 zapisa u istom smeru na istoj valuti (prednost ima jaci broj),
racuna se i procena nocne kamate (razlika kamata minus 1% godisnje)."""
import datetime as dt
import json

PAROVI = {"EUR/USD": 1.2, "GBP/USD": 1.5, "USD/JPY": 1.5, "GBP/JPY": 2.5, "USD/CHF": 1.5, "GBP/AUD": 3.0}   # trosak u pipsima
GRANICA, MAX_VALUTA = 5, 2
ODLUKE = {"USD": "federal funds rate", "EUR": "main refinancing rate", "GBP": "official bank rate", "JPY": "boj policy rate"}
K_SL, K_TP, DANA = 1.5, 2.0, 7   # 7 kalendarskih = 5 radnih dana


def pip(par):
    return 0.01 if par.endswith("JPY") else 0.0001


def jutro(bg):
    """Prvi izvestaj radnog dana od 7:30 do 12h (Beograd)."""
    m = bg.hour * 60 + bg.minute
    return bg.weekday() < 5 and (bg.month, bg.day) not in ((12, 25), (1, 1)) and 450 <= m < 720


def odluke(put, bg):
    """Valute sa odlukom o kamati danas (po Beogradu); None ako kalendar nije od ove nedelje."""
    try:
        with open(put, encoding="utf-8") as f:
            dog = json.load(f)["dogadjaji"]
        dani = [(dt.datetime.fromisoformat(e["date"]).astimezone(bg.tzinfo).date(), e) for e in dog]
    except (OSError, ValueError, KeyError):
        return None
    if not any(d.isocalendar()[:2] == bg.date().isocalendar()[:2] for d, _ in dani):
        return None
    return sorted({e["country"] for d, e in dani if d == bg.date() and ODLUKE.get(e["country"], "?") in e["title"].lower()})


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


def rezultat(n, cena, chf, bg):
    """Pipsi posle troska; CHF za 0.001 lota (1000 jedinica) sa procenom nocne kamate."""
    s = 1 if n["strana"] == "BUY" else -1
    p = (cena - n["ulaz"]) * s / pip(n["par"]) - PAROVI[n["par"]]
    noci = (bg.date() - dt.date.fromisoformat(n["vreme"][:10])).days
    kam = 1000 * n["ulaz"] * chf * (s * n["df"] - 1) / 100 * noci / 365
    return round(p, 1), round(p * pip(n["par"]) * 1000 * chf + kam, 2)


def obradi(put, bg, stanje, cene, chf, kamata, pauza):
    """stanje: {par: (broj, atr)}; kamata(valuta) u %; pauza = valute sa odlukom danas ili None; cene: {par: [(dan, zakljucna, vrh, dno)]}; chf(valuta) = vrednost u CHF."""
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
        n["pips"], n["chf"] = rezultat(n, c, chf(n["par"][4:]), bg)
        if k:
            n.update(status=k[0], izlaz=c, zatvoreno=bg.strftime("%Y-%m-%dT%H:%M"))
    dan = bg.date().isoformat()
    if jutro(bg) and dan not in j["provere"]:
        otv = [(n["par"], n["strana"]) for n in j["nalozi"] if n["status"] == "otvoren"]
        prov = {}
        for par in sorted((p for p in stanje if p in PAROVI), key=lambda p: (-abs(stanje[p][0]), p)):
            bars = cene.get(par)
            if not bars or bars[-1][0].isoformat() != dan or bars[-1][2] is None:
                continue
            broj, atr = stanje[par]
            if abs(broj) < GRANICA or atr <= 0:
                prov[par] = "slab broj %+d" % broj
                continue
            s, c, dp = (1 if broj > 0 else -1), bars[-1][1], 3 if par.endswith("JPY") else 5
            if any(p == par for p, _ in otv):
                prov[par] = "vec otvoren"
                continue
            if set(pauza or ()) & {par[:3], par[4:]}:
                prov[par] = "pauza zbog odluke banke"
                continue
            # koliko puta je valuta vec kupljena/prodata: BUY para = +osnovna, -druga
            st = [x for p, q in otv for x in ((p[:3], 1 if q == "BUY" else -1), (p[4:], -1 if q == "BUY" else 1))]
            if st.count((par[:3], s)) >= MAX_VALUTA or st.count((par[4:], -s)) >= MAX_VALUTA:
                prov[par] = "vec 2 na istu valutu"
                continue
            strana = "BUY" if s > 0 else "SELL"
            otv.append((par, strana))
            prov[par] = strana
            j["nalozi"].append({"par": par, "vreme": bg.strftime("%Y-%m-%dT%H:%M"), "bar": dan, "broj": broj,
                                "strana": strana, "ulaz": round(c, dp), "sl": round(c - s * K_SL * atr, dp),
                                "tp": round(c + s * K_TP * atr, dp), "h0": bars[-1][2], "l0": bars[-1][3],
                                "df": round(kamata(par[:3]) - kamata(par[4:]), 3), "status": "otvoren", "pips": 0.0, "chf": 0.0})
        if prov:
            j["provere"][dan] = prov
    j["provere"] = dict(sorted(j["provere"].items())[-10:])
    with open(put, "w", encoding="utf-8") as f:
        json.dump(j, f, ensure_ascii=False, indent=1)
    gotovi = [n for n in j["nalozi"] if n["status"] != "otvoren"]

    def zb(l):
        return {"n": len(l), "dobitnih": sum(1 for n in l if n["pips"] > 0), "chf": round(sum(n["chf"] for n in l), 2)}
    return {"brojevi": {p: v[0] for p, v in stanje.items()},
            "otvoreni": [n for n in j["nalozi"] if n["status"] == "otvoren"], "zadnji": gotovi[-6:][::-1],
            "ukupno": zb(gotovi), "provera": next(iter(reversed(j["provere"].items())), None),
            "pauza": pauza, "granica": GRANICA}


def tekst(p):
    o = ["Pracenje pravila (bez trgovanja; broj = zbir bez GOVORA + FER; granica 5):",
         "  brojevi: " + ", ".join("%s %+d" % (k, v) for k, v in p["brojevi"].items())]
    for n in p["otvoreni"]:
        o.append("  otvoren %s %s od %s (broj %+d) ulaz %s SL %s TP %s sada %+.1f pipsa" % (
            n["par"], n["strana"], n["vreme"].replace("T", " "), n["broj"], n["ulaz"], n["sl"], n["tp"], n["pips"]))
    if not p["otvoreni"]:
        o.append("  nema otvorenih zapisa")
    u = p["ukupno"]
    o.append("  zavrseno %d, dobitnih %d, zbir %+.2f CHF na 0.001 lota " % (
        u["n"], u["dobitnih"], u["chf"]))
    if p["provera"]:
        o.append("  jutro %s: %s" % (p["provera"][0], ", ".join("%s %s" % kv for kv in p["provera"][1].items())))
    o.append("  odluke banaka danas: " + ("kalendar nije svez, pauza se ne proverava" if p["pauza"] is None else ", ".join(p["pauza"]) or "nema"))
    return "\n".join(o)
