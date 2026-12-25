import os,sys,re
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import preuzmi as P
P.BUDGET=400
O=[]
def add(n,d):
    print(n,len(d),min(d) if d else '',max(d) if d else '')
    O.extend("%s;%s;%s\n"%(n,a,d[a]) for a in sorted(d) if a>='2020-06-01')
def st(u):return u.replace("2025-06-01","2020-06-01")
try:
    u,p=P.bbk("D.REN.EUR.A630.000000WT1010.A");add("DE10Y",p(P.get(st(u),2,40)))
except Exception as e:print("DE10Y",str(e)[:90])
for k in("2","10"):
    try:
        u,p=P.snb(k);print(u);add("CH%sY"%k,p(P.get(st(u),2,40)))
    except Exception as e:print("CH"+k,str(e)[:90])
try:
    t=P.get(P.MOF+"historical/jgbcme_all.csv",2,60);L=[l.split(",") for l in t.splitlines()]
    h=next(i for i,l in enumerate(L) if l and l[0].strip()=="Date");c=[x.strip() for x in L[h]].index("10Y");d={}
    for r in L[h+1:]:
        m=re.match(r"(\d{4})/(\d+)/(\d+)",r[0])
        if m and len(r)>c:
            try:d["%s-%02d-%02d"%(m[1],int(m[2]),int(m[3]))]=float(r[c])
            except ValueError:pass
    add("JP10Y",d)
except Exception as e:print("JP10",str(e)[:90])
open("proba_panel2.txt","w").writelines(O)
