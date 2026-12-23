"""Fer cena, broj stvarno nezavisnih opklada i dnevnik tacnosti (bez spoljnih biblioteka)."""
import csv
import json
import datetime as dt
import math
import os

FER_PROZOR = 120
GRUPA_KOR = 0.60


def resi(a, b):
    """Gausova eliminacija sa izborom pivota."""
    n = len(b)
    m = [list(a[i]) + [b[i]] for i in range(n)]
    for i in range(n):
        p = max(range(i, n), key=lambda r: abs(m[r][i]))
        if abs(m[p][i]) < 1e-12:
            return None
        m[i], m[p] = m[p], m[i]
        for r in range(i + 1, n):
            f = m[r][i] / m[i][i]
            for c in range(i, n + 1):
                m[r][c] -= f * m[i][c]
    x = [0.0] * n
    for i in range(n - 1, -1, -1):
        x[i] = (m[i][n] - sum(m[i][c] * x[c] for c in range(i + 1, n))) / m[i][i]
    return x


def fer_cena(rows, pokretaci):
    """rows: [(datum, cena..)], pokretaci: liste [(datum, vrednost)] sortirane.
    Regresija log cene na pokretace (poslednja vrednost pre tog dana) kroz 120 dana.
    Vraca (z, fer): z > 0 = cena je ISPOD fer vrednosti."""
    y, xs = [], []
    idx = [0] * len(pokretaci)
    for r in rows:
        v = []
        for k, s in enumerate(pokretaci):
            while idx[k] < len(s) and s[idx[k]][0] < r[0]:
                idx[k] += 1
            v.append(s[idx[k] - 1][1] if idx[k] else None)
        if None not in v:
            y.append(math.log(r[1]))
            xs.append(v)
    y, xs = y[-FER_PROZOR:], xs[-FER_PROZOR:]
    n = len(y)
    if n < FER_PROZOR:
        return None
    k = len(pokretaci)
    my = sum(y) / n
    mx = [sum(r[j] for r in xs) / n for j in range(k)]
    sx = [math.sqrt(sum((r[j] - mx[j]) ** 2 for r in xs) / n) or 1.0 for j in range(k)]
    q = [[(r[j] - mx[j]) / sx[j] for j in range(k)] for r in xs]
    a = [[sum(r[i] * r[j] for r in q) + (1e-6 * n if i == j else 0) for j in range(k)] for i in range(k)]
    b = resi(a, [sum(q[t][i] * (y[t] - my) for t in range(n)) for i in range(k)])
    if b is None:
        return None
    e = [y[t] - my - sum(q[t][j] * b[j] for j in range(k)) for t in range(n)]
    sd = math.sqrt(sum(v * v for v in e) / n)
    if sd < 1e-9:
        return None
    return -e[-1] / sd, math.exp(y[-1] - e[-1])


def prinosi(cene, n=120):
    """dnevni log-prinosi po datumu"""
    c = cene[-(n + 1):]
    return {c[i][0]: math.log(c[i][1] / c[i - 1][1]) for i in range(1, len(c))}


def kor(a, b):
    d = sorted(set(a) & set(b))
    if len(d) < 40:
        return 0.0
    x, y = [a[k] for k in d], [b[k] for k in d]
    mx, my = sum(x) / len(d), sum(y) / len(d)
    sx = math.sqrt(sum((v - mx) ** 2 for v in x))
    sy = math.sqrt(sum((v - my) ** 2 for v in y))
    return sum((p - mx) * (q - my) for p, q in zip(x, y)) / (sx * sy) if sx and sy else 0.0


def opklade(ideje, cene):
    """ideje: [(par, +1/-1)] od najjace. Vraca broj stvarno nezavisnih opklada i grupe."""
    if not ideje:
        return {"ideja": 0, "nezavisnih": 0, "grupe": []}
    pr = {p: {d: s * v for d, v in prinosi(cene[p]).items()} for p, s in ideje}
    ime = [p for p, _ in ideje]
    c = {(a, b): 1.0 if a == b else kor(pr[a], pr[b]) for a in ime for b in ime}
    nez = len(ime) ** 2 / sum(v * v for v in c.values())
    grupe = []
    for p in ime:
        for g in grupe:
            if c[(p, g[0])] >= GRUPA_KOR:
                g.append(p)
                break
        else:
            grupe.append([p])
    return {"ideja": len(ime), "nezavisnih": round(nez, 1), "grupe": grupe}


# ---------------- dnevnik ----------------
KOL = ["datum", "bar", "par", "zbir", "povratak", "spojeno", "cena", "sd", "ideja", "ulaz", "sl", "tp", "ishod5", "ideja_ishod"]


def citaj(put):
    if not os.path.exists(put):
        return []
    with open(put, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f, delimiter=";"))


def pisi(put, zap):
    with open(put, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, KOL, delimiter=";", lineterminator="\n")
        w.writeheader()
        w.writerows(zap)


def oceni_ideju(z, bars, i):
    """Nalog vazi 2 sledeca dana, pozicija najvise 5 dana. Ako isti dan dodirne i SL i TP, racuna se SL."""
    s = 1 if z["ideja"].startswith("BUY") else -1
    e, sl, tp = float(z["ulaz"]), float(z["sl"]), float(z["tp"])
    unutra = z["ideja"].endswith("trziste")
    for k in range(i + 1, i + 6):
        _, _, h, l = bars[k][:4]
        novi = False
        if not unutra:
            if k > i + 2:
                return "bez ulaza"
            if (l <= e) if s > 0 else (h >= e):
                unutra = novi = True
            else:
                continue
        if (l <= sl) if s > 0 else (h >= sl):
            return "SL"
        if not novi and ((h >= tp) if s > 0 else (l <= tp)):
            return "TP"
    return "istek"


def dnevnik(put, danas, novi, cene):
    """novi: zapisi za danas (upisuju se samo jednom dnevno). Vraca statistiku."""
    zap = citaj(put)
    if novi and not any(z["datum"] == danas for z in zap):
        zap += novi
    for z in zap:
        bars = cene.get(z["par"])
        if z["ishod5"] != "" or not bars:
            continue
        i = next((k for k, b in enumerate(bars) if b[0].isoformat() == z["bar"]), None)
        if i is None or i + 6 >= len(bars):   # peti dan mora biti zavrsen
            continue
        z["ishod5"] = "%.2f" % (math.log(bars[i + 5][1] / float(z["cena"])) / (float(z["sd"]) * math.sqrt(5)))
        if z["ideja"]:
            z["ideja_ishod"] = oceni_ideju(z, bars, i)
    pisi(put, zap)
    got = [z for z in zap if z["ishod5"] != ""]

    def pog(kolona, prag):
        g = [float(z["ishod5"]) * float(z[kolona]) for z in got
             if z[kolona] not in ("", "0") and abs(float(z[kolona])) >= prag]
        return {"n": len(g), "tacno": sum(1 for v in g if v > 0)}
    ish = [z["ideja_ishod"] for z in got if z["ideja"]]
    return {"od": zap[0]["datum"] if zap else None, "upisano": len(zap), "zavrseno": len(got),
            "dana": len({z["datum"] for z in got}),
            "zbir": pog("zbir", 1), "zbir5": pog("zbir", 5), "povratak3": pog("povratak", 3), "spojeno5": pog("spojeno", 5),
            "ideje": {k: ish.count(k) for k in ("TP", "SL", "istek", "bez ulaza")}}


# ---------------- kalendar ----------------
def kalendar(put, now):
    """Jaki dogadjaji od pre 2 h do kraja nedelje: [{utc, val, ime, prog, pre}] + praznici. Datum iz izvora nosi svoj pomeraj."""
    try:
        with open(put, encoding="utf-8") as f:
            j = json.load(f)
    except (OSError, ValueError):
        return None
    jaki, praznici = [], {}
    for e in j.get("dogadjaji", []):
        t = dt.datetime.fromisoformat(e["date"]).astimezone(dt.timezone.utc)
        if e["impact"] == "High" and t > now - dt.timedelta(hours=2):
            jaki.append({"utc": t.strftime("%Y-%m-%d %H:%M"), "val": e["country"], "ime": e["title"][:60],
                         "prog": e.get("forecast", ""), "pre": e.get("previous", "")})
        elif e["impact"] == "Holiday" and t.date() >= now.date():
            praznici.setdefault(e["date"][:10], [])
            if e["country"] not in praznici[e["date"][:10]]:
                praznici[e["date"][:10]].append(e["country"])
    return {"skinuto": j.get("skinuto"), "jaki": sorted(jaki, key=lambda x: x["utc"]), "praznici": praznici}
