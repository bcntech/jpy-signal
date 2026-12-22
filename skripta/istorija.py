"""Jednokratno: duga istorija javnih serija za kalibraciju (grana kalibracija)."""
import datetime as dt, re, sys, time
import preuzmi as P
P.BUDGET = 900
Y = dt.datetime.now(dt.timezone.utc).year
out = {}
def add(k, d):
    out.setdefault(k, {}).update(d); print(k, len(out[k]), min(out[k]), max(out[k]), flush=True)
def tr(f):
    try: f()
    except Exception as e: print("GRESKA", type(e).__name__, str(e)[:100], flush=True)
for y in range(2016, Y + 1):
    u = ("https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/%d/all"
         "?type=daily_treasury_yield_curve&field_tdr_date_value=%d&page&_format=csv" % (y, y))
    tr(lambda: add("US2Y", P.parse_treasury("2 Yr")(P.get(u))))
    tr(lambda: add("US10Y", P.parse_treasury("10 Yr")(P.get(u))))
    z = "https://www.cftc.gov/files/dea/history/deacot%d.zip" % y
    for c, pre in (("EUR","EURO FX - CHICAGO"),("GBP","BRITISH POUND"),("JPY","JAPANESE YEN"),("CHF","SWISS FRANC"),
                   ("AUD","AUSTRALIAN DOLLAR"),("CAD","CANADIAN DOLLAR"),("XAU","GOLD - COMMODITY EXCHANGE")):
        tr(lambda: add("COT_" + c, P.parse_cot(pre)(P.get(z))))
tr(lambda: add("VIX", P.parse_vix(P.get("https://cdn.cboe.com/api/global/us_indices/daily_prices/VIX_History.csv"))))
for k in ("DE2Y", "UK5Y", "BOERATE"):
    url, par = P.SERIES[k][0][0]
    url = re.sub(r"startPeriod=\d{4}-\d\d-\d\d", "startPeriod=2016-01-01", url)
    url = re.sub(r"Datefrom=[^&]+", "Datefrom=01/Jan/2016", url)
    tr(lambda: add(k, par(P.get(url))))
with open("istorija.csv", "w") as f:
    for k in sorted(out):
        for d in sorted(out[k]):
            if d >= "2015-12-31": f.write("%s;%s;%s\n" % (k, d, out[k][d]))
