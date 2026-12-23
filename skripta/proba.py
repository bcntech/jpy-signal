import urllib.request,time
def g(u):
    try:
        r=urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"Mozilla/5.0","Accept":"*/*"}),timeout=40); return r.read().decode("utf-8","replace")
    except Exception as e:
        b=""
        try: b=e.read().decode()[:200]
        except Exception: pass
        return "GRESKA %s %s %s"%(type(e).__name__,e,b)
out=[]
R="https://api.riksbank.se/swea/v1/"
x=g(R+"Series"); out.append("SERIES len=%d"%len(x))
import json
try:
    for s in json.loads(x):
        if "GVB" in s.get("seriesId","") : out.append(" ".join(str(s.get(k)) for k in ("seriesId","shortDescription","observationMinDate","observationMaxDate","seriesClosed")))
except Exception as e: out.append(x[:300])
time.sleep(13)
for s in ("GBGVB5Y","GBGVB10Y","GBGVB2Y"):
    x=g(R+"Observations/%s/2026-11-20/2026-12-31"%s); out.append(s+" "+x[-900:]); time.sleep(13)
for u in ("https://www.dmo.gov.uk/data/XmlDataReport?reportCode=D10B","https://www.dmo.gov.uk/data/XmlDataReport?reportCode=D4H","https://www.dmo.gov.uk/data/pdfdatareport?reportCode=D10B"):
    x=g(u); out.append("## %s len=%d %s"%(u,len(x),x[:500]))
open("proba.txt","w").write("\n".join(out))
