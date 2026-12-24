#!/usr/bin/env python3
"""Skida dnevne cene (Twelve Data, kljuc iz okruzenja TD_KEY) i pravi izvestaj.txt + izvestaj.json.
Kljuc se NIKAD ne ispisuje i ne upisuje u fajlove."""
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.parse
import urllib.request

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
GROUPS = [["EUR/USD", "GBP/USD", "USD/JPY", "USD/CHF", "AUD/JPY", "XAU/USD", "EUR/JPY", "GBP/JPY"],
          ["AUD/CAD", "GBP/AUD", "USD/MXN", "USD/NOK", "NZD/USD", "SPY", "BNO", "CPER"]]   # BNO = nafta Brent, CPER = bakar


def fetch(symbols, key, **dod):
    q = urllib.parse.urlencode({"symbol": ",".join(symbols), "interval": "1day", "outputsize": 200, "apikey": key, **dod})
    req = urllib.request.Request("https://api.twelvedata.com/time_series?" + q, headers={"User-Agent": "izvestaj-skripta"})
    with urllib.request.urlopen(req, timeout=40) as r:
        data = json.loads(r.read().decode("utf-8"))
    if len(symbols) == 1:   # za jedan simbol odgovor nije pod imenom simbola
        data = {symbols[0]: data}
    ok = {k: v for k, v in data.items() if isinstance(v, dict) and v.get("values")}
    bad = [k for k in symbols if k not in ok]
    return ok, bad


def skini_kalendar():
    """Forex Factory nedeljni kalendar (bez kljuca). Ako ne uspe, ostaje prethodni fajl."""
    put = os.path.join(ROOT, "kalendar.json")
    try:
        req = urllib.request.Request("https://nfs.faireconomy.media/ff_calendar_thisweek.json", headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=25) as r:
            j = json.loads(r.read().decode("utf-8"))
        j = [e for e in j if e.get("impact") in ("High", "Holiday")]
        if j:
            with open(put, "w", encoding="utf-8") as f:
                json.dump({"skinuto": time.strftime("%Y-%m-%d %H:%M", time.gmtime()), "dogadjaji": j}, f, ensure_ascii=False, indent=0)
    except Exception as e:  # noqa
        print("Kalendar nije skinut:", type(e).__name__)


def main():
    skini_kalendar()
    key = os.environ.get("TD_KEY", "").strip()
    if not key:
        print("Nema TD_KEY u okruzenju (GitHub Secrets).")
        return 2
    tmp = tempfile.mkdtemp()
    files, missing = [], []
    for i, g in enumerate(GROUPS):
        if i:
            time.sleep(65)  # limit 8 kredita u minuti
        try:
            ok, bad = fetch(g, key)
        except Exception as e:  # noqa
            print("Greska preuzimanja grupe %d: %s" % (i + 1, type(e).__name__))
            return 3
        missing += bad
        fp = os.path.join(tmp, "cene%d.json" % i)
        json.dump(ok, open(fp, "w"))
        files.append(fp)
    env = dict(os.environ)
    env["IZVESTAJ_JSON"] = os.path.join(ROOT, "izvestaj.json")
    env.pop("TD_KEY", None)
    # samo kad neki limit iz pracenja ceka: 15-minutne svece za te parove
    try:
        with open(os.path.join(ROOT, "pracenje.json"), encoding="utf-8") as f:
            ceka = sorted({n["par"] for n in json.load(f)["nalozi"] if n["status"] == "ceka"})
        if ceka:
            time.sleep(65)
            env["SITNE_JSON"] = os.path.join(tmp, "sitne.json")
            json.dump(fetch(ceka, key, interval="15min", outputsize=400, timezone="UTC")[0], open(env["SITNE_JSON"], "w"))
    except Exception as e:  # noqa
        print("Sitne svece nisu skinute:", type(e).__name__)
    r = subprocess.run([sys.executable, os.path.join(ROOT, "skripta", "procena.py")] + files,
                       capture_output=True, text=True, env=env)
    if r.returncode != 0:
        print("procena.py greska:", r.stderr[-300:])
        return 4
    out = r.stdout
    if missing:
        out += "Nedostaju cene: " + ", ".join(missing) + "\n"
    open(os.path.join(ROOT, "izvestaj.txt"), "w", encoding="utf-8").write(out)
    print(out)
    # dnevnik se dodaje ovde; workflow ga upisuje zajedno sa izvestajem
    for x in ("dnevnik.csv", "kalendar.json", "panel.txt", "pracenje.json"):   # posebno, da jedan nepostojeci fajl ne spreci ostale
        subprocess.run(["git", "add", x], cwd=ROOT, check=False)
    return 0


if __name__ == "__main__":
    sys.exit(main())
