import urllib.request,re
def g(u):
    try:
        r=urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"Mozilla/5.0"}),timeout=40); return r.read().decode("utf-8","replace")
    except Exception as e: return "GRESKA %s %s"%(type(e).__name__,e)
B="https://data.snb.ch/api/cube/"
out=[]
def show(n,t,k=6):
    L=t.splitlines(); out.append("== %s len=%d"%(n,len(t))); out.extend(L[:7]); out.append("..."); out.extend(L[-k:])
show("izbor",g(B+"rendeiduebd/data/csv/en?fromDate=2025-07-01&dimSel=D0(CHF),D1(2J,10J)"))
show("sve",g(B+"rendeiduebd/data/csv/en?fromDate=2026-11-25"),14)
out.append(g(B+"rendeiduebd/lastUpdate")[:300]); out.append(g(B+"rendeiduebd/dimensions/en")[:1200])
h=g("https://data.snb.ch/en/topics/ziredev"); out.append("ziredev %d kocke %s"%(len(h),sorted(set(re.findall(r"cube/([a-z]+)",h)))[:60]))
for u in ("https://www.snb.ch/public/en/rss/interestRates","https://www.snb.ch/en/the-snb/mandates-goals/statistics/statistics-pub/current_interest_exchange_rates"):
    x=g(u); i=x.lower().find("confed"); out.append("## "+u+" len=%d"%len(x)); out.append(x[max(0,i-300):i+900] if i>=0 else x[:400])
open("proba.txt","w").write("\n".join(out))
