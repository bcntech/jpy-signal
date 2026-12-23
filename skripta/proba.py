import urllib.request,json
UA={"User-Agent":"Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/126 Safari/537.36","Accept":"*/*"}
def g(u):
    try: 
        r=urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=40); return "LM=%s\n"%r.headers.get("Last-Modified")+r.read().decode("utf-8","replace")
    except Exception as e: return "GRESKA %s %s"%(type(e).__name__,e)
o=[]
x=g("https://www.rba.gov.au/statistics/tables/csv/f1-data.csv"); o.append("F1 "+x[:12]); open("proba_auf1.txt","w").write(x)
o.append(g("https://www.rba.gov.au/statistics/tables/csv/f2-data.csv")[:40])
x=g("https://api.riksbank.se/swea/v1/Series")
try:
    for s in json.loads(x.split("\n",1)[1]):
        if not s.get("seriesClosed") and str(s.get("observationMaxDate",""))>"2026-12-01" and not s["seriesId"].startswith("SEK"): o.append(" ".join(str(s.get(k)) for k in ("seriesId","shortDescription","observationMinDate","observationMaxDate")))
except Exception as e: o.append(str(e)+x[:200])
open("proba.txt","w").write("\n".join(o))
