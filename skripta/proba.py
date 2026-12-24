import os,sys,json
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import izvestaj,pracenje
from zoneinfo import ZoneInfo
k=os.environ["TD_KEY"].strip();o=[]
for s in(["EUR/USD"],["GBP/AUD","USD/JPY"]):
    ok,bad=izvestaj.fetch(s,k,interval="15min",outputsize=400,timezone="UTC")
    json.dump(ok,open("/tmp/s.json","w"));m=pracenje.sitne("/tmp/s.json",ZoneInfo("Europe/Belgrade"))
    o+=["%s %d prva %s zadnja %s"%(p,len(v),v[0],v[-1]) for p,v in m.items()]+["bad %s"%bad]
open("proba.txt","w").write("\n".join(o)+"\n");print("\n".join(o))
