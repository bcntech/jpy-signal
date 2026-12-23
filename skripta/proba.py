import urllib.request,re
UA={"User-Agent":"Mozilla/5.0","Accept":"*/*"}
def g(u):
    try: return urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=60).read().decode("utf-8","replace")
    except Exception as e: return "GRESKA %s %s"%(type(e).__name__,e)
o=[]
for n,u in (("novi","https://data.snb.ch/api/cube/rendeiduebd/data/csv/en?fromDate=2022-06-01&dimSel=D0(CHF),D1(2J,10J)"),
            ("stari","https://data.snb.ch/api/cube/rendoblid/data/csv/en?fromDate=2022-06-01&dimSel=D0(2J,10J)"),
            ("rss","https://www.snb.ch/public/en/rss/interestRates"),("kal","https://nfs.faireconomy.media/ff_calendar_thisweek.json"),("kaln","https://nfs.faireconomy.media/ff_calendar_nextweek.json")):
    x=g(u); o.append("## %s %d %s ... %s"%(n,len(x),x[:300].replace("\n","\\n"),x[-300:].replace("\n","\\n"))); open("proba_%s.txt"%n,"w").write(x)
open("proba.txt","w").write("\n".join(o))
