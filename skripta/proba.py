# test tikova: probni preuzim jednog sata
import urllib.request,lzma,struct,datetime as dt
UA={"User-Agent":"Mozilla/5.0"}
o=[]
for s,d,h in (("EURUSD","2026/11/22",13),("USDJPY","2026/11/22",13),("EURUSD","2026/11/23",13)):
    u="https://datafeed.dukascopy.com/datafeed/%s/%s/%02dh_ticks.bi5"%(s,d,h)
    try:
        b=urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=40).read(); r=lzma.decompress(b); n=len(r)//20
        t=[struct.unpack(">IIIff",r[i*20:i*20+20]) for i in range(n)]; o.append("%s %s n=%d %s ... %s"%(s,d,n,t[:2],t[-1]))
    except Exception as e: o.append("%s %s GRESKA %s %s"%(s,d,type(e).__name__,e))
open("proba.txt","w").write("\n".join(o))
