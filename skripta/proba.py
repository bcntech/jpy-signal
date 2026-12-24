import os,sys
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import preuzmi as P
P.BUDGET=600
url,par=P.SERIES["JP2Y"][0][0]
d=par(P.get(url));print(len(d),min(d),max(d))
with open("proba_jp.txt","w") as f:
    for a in sorted(d):
        if "2015-06-01"<=a<="2021-02-01":f.write("JP2Y;%s;%s\n"%(a,d[a]))
