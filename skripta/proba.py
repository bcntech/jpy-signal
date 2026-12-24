import os,sys,re
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import preuzmi as P
P.BUDGET=500
O=[]
def mdy(a):return a[6:10]+"-"+a[0:2]+"-"+a[3:5]
def add(n,d):
    print(n,len(d),min(d) if d else '',max(d) if d else '')
    O.extend("%s;%s;%s\n"%(n,a,d[a]) for a in sorted(d))
u,par=P.boe("IUDMNPY");u=re.sub(r"Datefrom=01/Jan/\d+","Datefrom=01/Jun/2020",u)
try:add("UK10Y",par(P.get(u,2,40)))
except Exception as e:print("UK10Y",str(e)[:90])
def tr(typ,y):
    t=P.get("https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/%d/all?type=%s&field_tdr_date_value=%d&page&_format=csv"%(y,typ,y),2,30)
    L=[[c.strip().strip('"') for c in l.split(",")] for l in t.splitlines() if l.strip()]
    h=[c.upper() for c in L[0]];i=h.index("5 YR");return {mdy(r[0]):float(r[i]) for r in L[1:] if len(r)>i and r[i] not in("","N/A")}
nom,real={},{}
for y in range(2020,2027):
    for typ,z in(("daily_treasury_yield_curve",nom),("daily_treasury_real_yield_curve",real)):
        try:z.update(tr(typ,y))
        except Exception as e:print(typ,y,type(e).__name__,str(e)[:90])
add("TIPS5",real);add("BE5",{k:round(nom[k]-real[k],3) for k in nom if k in real})
try:
    t=P.get("https://markets.newyorkfed.org/api/rates/unsecured/effr/search.csv?startDate=2020-06-01&endDate=2026-12-24",2,40)
    L=[l.split(",") for l in t.splitlines()];print(L[0][:5],L[1][:5]);d={}
    for r in L[1:]:
        if len(r)>2 and re.match(r"\d\d/\d\d/\d{4}",r[0].strip('"')):d[mdy(r[0].strip('"'))]=float(r[2].strip('"'))
    add("EFFR",d)
except Exception as e:print("EFFR",str(e)[:90])
open("proba_panel.txt","w").writelines(O)
