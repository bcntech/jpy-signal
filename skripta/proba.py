import os,sys,re
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import preuzmi as P
P.BUDGET=300
O=[]
u,p=P.snb("2");u=re.sub(r"fromDate=[\d-]+","fromDate=2020-06-01",u)
d=p(P.get(u,2,60));print("CH2Y",len(d),min(d),max(d))
open("proba_ch2.txt","w").writelines("CH2Y;%s;%s\n"%(a,d[a]) for a in sorted(d))
