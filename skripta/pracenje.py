"""Pracenje pravila (24.12.2026, verzija 2). BEZ TRGOVANJA: samo zapis predloga i ishoda. Pravila su zakljucana.
Broj = zbir bez reda GOVOR + FER (tako je i testirano). Provera jednom dnevno, u prvom jutarnjem izvestaju.
GLAVNI: |broj| >= 5 -> ulaz po ceni u trenutku izvestaja. Izlaz: SL, TP ili jutro kad broj dodje na 0 (ili predje na drugu stranu).
KONTRA: FER +4 i broj +1/+2 -> BUY limit 15 pipsa ispod; FER -4 i broj -1/-2 -> SELL limit 15 pipsa iznad. Vazi 1 radni dan.
        Izlaz: SL, TP ili jutro kad FER dodje na 0.
Oba: SL 1.5 i TP 2 prosecna dnevna kretanja (14 dana), bez vremenskog roka, po jedan glavni i jedan kontra zapis po paru,
bez ulaza na dan odluke Fed/ECB/BoE/BoJ za tu valutu, najvise 2 zapisa u istom smeru na istoj valuti (prvo glavni, pa jaci broj),
racuna se i procena nocne kamate (razlika kamata minus 1% godisnje)."""
import datetime as dt
import json

PAROVI = {"EUR/USD": 1.2, "GBP/USD": 1.5, "USD/JPY": 1.5, "GBP/JPY": 2.5, "USD/CHF": 1.5, "GBP/AUD": 3.0}   # trosak u pipsima
GRANICA, MAX_VALUTA = 5, 2
ODLUKE = {"USD": "federal funds rate", "EUR": "main refinancing rate", "GBP": "official bank rate", "JPY": "boj policy rate"}
K_SL, K_TP = 1.5, 2.0
K_FER, K_BROJ, K_LIMIT = 4, (1, 2), 15   # kontra: najmanji FER, dozvoljen |broj|, razdaljina u pipsima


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


def sitne(put, tz):
    """15-minutne svece (UTC) iz izvestaj.py -> {par: [(pocetak po Beogradu, vrh, dno)]}."""
    try:
        with open(put or "", encoding="utf-8") as f:
            j = json.load(f)
        return {p: sorted((dt.datetime.fromisoformat(r["datetime"]).replace(tzinfo=dt.timezone.utc).astimezone(tz).strftime("%Y-%m-%dT%H:%M"),
                           float(r["high"]), float(r["low"])) for r in v["values"]) for p, v in j.items() if v.get("values")}
    except (OSError, ValueError, KeyError, AttributeError):
        return {}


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
    return None


def sledeci_dan(bg):
    d = bg.replace(tzinfo=None) + dt.timedelta(days=1)
    while d.weekday() > 4:
        d += dt.timedelta(days=1)
    return d.strftime("%Y-%m-%dT%H:%M")


def cekanje(n, bars, m15, bg):
    """Limit nalog: da li je ispunjen. m15 = [(pocetak kao tekst po Beogradu, vrh, dno)] ili None. Vraca True ako je sada otvoren ili vec zavrsen."""
    s = 1 if n["strana"] == "BUY" else -1
    dan, dod = bg.date().isoformat(), lambda h, l: (l <= n["ulaz"]) if s > 0 else (h >= n["ulaz"])
    b = bars[-1]
    if m15:
        posle = [x for x in m15 if n["vreme"] <= x[0]]
        i = next((k for k, x in enumerate(posle) if x[0] < n["do"] and dod(x[1], x[2])), None)
        if i is not None:
            n.update(status="otvoren", vreme=posle[i][0])
            for _, h, l in posle[i:]:
                if (l <= n["sl"]) if s > 0 else (h >= n["sl"]):
                    n["odmah"] = ("SL", n["sl"])
                elif _ != posle[i][0] and ((h >= n["tp"]) if s > 0 else (l <= n["tp"])):
                    n["odmah"] = ("TP", n["tp"])
                if "odmah" in n:
                    break
            n.update(bar=b[0].isoformat(), h0=b[2], l0=b[3])
            return True
    # bez sitnih sveca (ili cena bas sada na nivou): dnevna sveca, samo novi vrh/dno posle postavljanja
    if b[2] is None or bg.strftime("%Y-%m-%dT%H:%M") >= n["do"] and b[0].isoformat() == n["bar"]:
        return False
    h, l = b[2], b[3]
    if b[0].isoformat() == n["bar"]:
        h, l = (h if h > n["h0"] else b[1]), (l if l < n["l0"] else b[1])
    if m15 and not dod(b[1], b[1]) or not dod(h, l):
        return False
    n.update(status="otvoren", vreme=bg.strftime("%Y-%m-%dT%H:%M"), h0=b[2], l0=b[3], bar=dan)
    return True


def rezultat(n, cena, chf, bg):
    """Pipsi posle troska; CHF za 0.001 lota (1000 jedinica) sa procenom nocne kamate."""
    s = 1 if n["strana"] == "BUY" else -1
    p = (cena - n["ulaz"]) * s / pip(n["par"]) - PAROVI[n["par"]]
    noci = (bg.date() - dt.date.fromisoformat(n["vreme"][:10])).days
    kam = 1000 * n["ulaz"] * chf * (s * n["df"] - 1) / 100 * noci / 365
    return round(p, 1), round(p * pip(n["par"]) * 1000 * chf + kam, 2)


def obradi(put, bg, stanje, cene, chf, kamata, pauza, sitne=None):
    """stanje: {par: (broj, atr, fer)}; sitne: {par: 15-minutne svece} za limite koji cekaju; kamata(valuta) u %; pauza = valute sa odlukom danas ili None; cene: {par: [(dan, zakljucna, vrh, dno)]}; chf(valuta) = vrednost u CHF."""
    try:
        with open(put, encoding="utf-8") as f:
            j = json.load(f)
    except (OSError, ValueError):
        j = {"provere": {}, "nalozi": []}
    dan = bg.date().isoformat()
    prva = jutro(bg) and dan not in j["provere"]
    sada = bg.strftime("%Y-%m-%dT%H:%M")

    def svez(par):
        b = cene.get(par)
        return bool(b) and b[-1][0].isoformat() == dan and b[-1][2] is not None

    for n in list(j["nalozi"]):
        bars, par = cene.get(n["par"]), n["par"]
        if n["status"] not in ("otvoren", "ceka") or not bars:
            continue
        if n["status"] == "ceka" and not cekanje(n, bars, (sitne or {}).get(par), bg):
            if sada >= n["do"] or prva and svez(par):
                j["nalozi"].remove(n)
                j["neispunjeno"] = j.get("neispunjeno", 0) + 1
            continue
        k = n.pop("odmah", None) or proveri(n, bars, bg)
        if not k and prva and svez(par) and par in stanje and n["vreme"][:10] < dan:
            s, kontra = (1 if n["strana"] == "BUY" else -1), n["vrsta"] == "kontra"
            if stanje[par][2 if kontra else 0] * s <= 0:
                k = ("FER na 0" if kontra else "broj na 0"), bars[-1][1]
        c = k[1] if k else bars[-1][1]
        n["pips"], n["chf"] = rezultat(n, c, chf(par[4:]), bg)
        if k:
            n.update(status=k[0], izlaz=c, zatvoreno=sada)
    if prva:
        ziv = [n for n in j["nalozi"] if n["status"] in ("otvoren", "ceka")]
        otv = [(n["par"], n["strana"], n["vrsta"]) for n in ziv]
        prov, red = {}, []
        for par in stanje:
            if par not in PAROVI or not svez(par):
                continue
            broj, atr, fer = stanje[par]
            if atr <= 0:
                continue
            if abs(broj) >= GRANICA:
                red.append((0, -abs(broj), par, "glavni"))
            elif abs(fer) >= K_FER and abs(broj) in K_BROJ and broj * fer > 0:
                red.append((1, -abs(broj), par, "kontra"))
            else:
                prov[par] = "slab broj %+d" % broj
        for _, _, par, vrsta in sorted(red):
            broj, atr, fer = stanje[par]
            b = cene[par][-1]
            s, dp = (1 if broj > 0 else -1), 3 if par.endswith("JPY") else 5
            if any(p == par and v == vrsta for p, _, v in otv):
                prov[par] = "vec otvoren"
                continue
            if set(pauza or ()) & {par[:3], par[4:]}:
                prov[par] = "pauza zbog odluke banke"
                continue
            # koliko puta je valuta vec kupljena/prodata: BUY para = +osnovna, -druga
            st = [x for p, q, _ in otv for x in ((p[:3], 1 if q == "BUY" else -1), (p[4:], -1 if q == "BUY" else 1))]
            if st.count((par[:3], s)) >= MAX_VALUTA or st.count((par[4:], -s)) >= MAX_VALUTA:
                prov[par] = "vec 2 na istu valutu"
                continue
            strana, kontra = "BUY" if s > 0 else "SELL", vrsta == "kontra"
            c = b[1] - s * K_LIMIT * pip(par) if kontra else b[1]
            otv.append((par, strana, vrsta))
            prov[par] = strana + (" limit" if kontra else "")
            n = {"par": par, "vrsta": vrsta, "vreme": sada, "bar": dan, "broj": broj, "fer": fer,
                 "strana": strana, "ulaz": round(c, dp), "sl": round(c - s * K_SL * atr, dp),
                 "tp": round(c + s * K_TP * atr, dp), "h0": b[2], "l0": b[3],
                 "df": round(kamata(par[:3]) - kamata(par[4:]), 3), "status": "ceka" if kontra else "otvoren", "pips": 0.0, "chf": 0.0}
            if kontra:
                n["do"] = sledeci_dan(bg)
            j["nalozi"].append(n)
        if prov:
            j["provere"][dan] = prov
    j["provere"] = dict(sorted(j["provere"].items())[-10:])
    with open(put, "w", encoding="utf-8") as f:
        json.dump(j, f, ensure_ascii=False, indent=1)
    gotovi = [n for n in j["nalozi"] if n["status"] not in ("otvoren", "ceka")]

    def zb(l):
        return {"n": len(l), "dobitnih": sum(1 for n in l if n["pips"] > 0), "chf": round(sum(n["chf"] for n in l), 2)}
    return {"brojevi": {p: v[0] for p, v in stanje.items()}, "fer": {p: v[2] for p, v in stanje.items()},
            "cekaju": [n for n in j["nalozi"] if n["status"] == "ceka"], "neispunjeno": j.get("neispunjeno", 0),
            "otvoreni": [n for n in j["nalozi"] if n["status"] == "otvoren"], "zadnji": gotovi[-6:][::-1],
            "ukupno": zb(gotovi), "glavni": zb([n for n in gotovi if n["vrsta"] == "glavni"]),
            "kontra": zb([n for n in gotovi if n["vrsta"] == "kontra"]), "provera": next(iter(reversed(j["provere"].items())), None),
            "pauza": pauza, "granica": GRANICA}


def tekst(p):
    o = ["Pracenje pravila (bez trgovanja; broj = zbir bez GOVORA + FER; ulaz 5, izlaz na 0, kontra limit 15):",
         "  brojevi: " + ", ".join("%s %+d (FER %+d)" % (k, v, p["fer"][k]) for k, v in p["brojevi"].items())]
    for n in p["cekaju"]:
        o.append("  ceka %s %s limit %s SL %s TP %s, vazi do %s" % (n["par"], n["strana"], n["ulaz"], n["sl"], n["tp"], n["do"].replace("T", " ")))
    for n in p["otvoreni"]:
        o.append("  otvoren %s %s %s od %s (broj %+d) ulaz %s SL %s TP %s sada %+.1f pipsa" % (
            n["vrsta"], n["par"], n["strana"], n["vreme"].replace("T", " "), n["broj"], n["ulaz"], n["sl"], n["tp"], n["pips"]))
    if not p["otvoreni"]:
        o.append("  nema otvorenih zapisa")
    u = p["ukupno"]
    o.append("  zavrseno %d, dobitnih %d, zbir %+.2f CHF na 0.001 lota (glavni %+.2f, kontra %+.2f)" % (
        u["n"], u["dobitnih"], u["chf"], p["glavni"]["chf"], p["kontra"]["chf"]))
    if p["provera"]:
        o.append("  jutro %s: %s" % (p["provera"][0], ", ".join("%s %s" % kv for kv in p["provera"][1].items())))
    o.append("  odluke banaka danas: " + ("kalendar nije svez, pauza se ne proverava" if p["pauza"] is None else ", ".join(p["pauza"]) or "nema"))
    return "\n".join(o)
