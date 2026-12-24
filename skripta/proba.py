import preuzmi as P,re
P.BUDGET=600
f=open("proba_nok.txt","w")
for k in ("NO3Y","RATE_NOK"):
    d={}
    for url,par in P.SERIES[k][0]:
        for u in (re.sub(r"(startPeriod|fromDate)=\d{4}-\d\d(-\d\d)?",lambda m:m.group(1)+("=2021-01-01" if m.group(2) else "=2021-01"),url),):
            try:
                u=re.sub(r"lastNObservations=\d+","startPeriod=2021-01-01",u); x=par(P.get(u)); print(k,len(x),min(x),max(x),flush=True)
                for a,b in x.items(): d.setdefault(a,b)
            except Exception as e: print(k,"GRESKA",type(e).__name__,str(e)[:120],flush=True)
    for a in sorted(d):
        if a>="2021-01-01": f.write("%s;%s;%s\n"%(k,a,d[a]))
f.close()
