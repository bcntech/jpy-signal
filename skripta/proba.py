import os,sys
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import preuzmi as P
P.BUDGET=900
u10,p10=P.boe("IUDMNPY")
q=[("UK10Y",u10,p10)]
for s in ("DFII5","T5YIE","DFF","IC4WSA","WALCL","WTREGEN","RRPONTSYD","DCOILBRENTEU"):
    q.append((s,)+P.fred(s))
with open("proba_panel.txt","w") as f:
    for n,u,par in q:
        u=u.replace("2025-06-01","2020-06-01").replace("01/Jun/2025","01/Jun/2020")
        try:
            d=par(P.get(u,3,60));print(n,len(d),min(d),max(d))
            for a in sorted(d):f.write("%s;%s;%s\n"%(n,a,d[a]))
        except Exception as e:print(n,"GRESKA",type(e).__name__,str(e)[:100])
