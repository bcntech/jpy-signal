import urllib.request,time,re
UA={"User-Agent":"Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/126 Safari/537.36","Accept":"*/*"}
def g(u,enc="utf-8"):
    try:
        r=urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=40); return r.read().decode(enc,"replace")
    except Exception as e:
        b=""
        try: b=e.read().decode("utf-8","replace")[:120]
        except Exception: pass
        return "GRESKA %s %s %s"%(type(e).__name__,e,b)
out=[]
def t(n,u,keep=None,enc="utf-8"):
    x=g(u,enc); out.append("## %s len=%d | %s ... %s"%(n,len(x),x[:350].replace("\n","\\n"),x[-350:].replace("\n","\\n")))
    if keep and not x.startswith("GRESKA"): open("proba_%s.txt"%keep,"w").write(x)
    print(n,len(x),x[:80])
M="https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/"
t("JP_all",M+"historical/jgbcme_all.csv","jpall"); t("JP_mes",M+"jgbcme.csv","jpmes")
t("AU_f2","https://www.rba.gov.au/statistics/tables/csv/f2-data.csv","au")
t("AU_f1","https://www.rba.gov.au/statistics/tables/csv/f1-data.csv")
t("CA","https://www.bankofcanada.ca/valet/observations/BD.CDN.2YR.DQ.YLD,BD.CDN.10YR.DQ.YLD/csv?start_date=2022-06-01","ca")
t("NZ","https://www.rbnz.govt.nz/-/media/project/sites/rbnz/files/statistics/series/b/b2/hb2-daily.xlsx")
t("NO","https://data.norges-bank.no/api/data/GOVT_GENERIC_RATES/B..?format=csv&startPeriod=2022-06-01&locale=en","no")
t("NO2","https://data.norges-bank.no/api/data/GOVT_GENERIC_RATES?format=csv&lastNObservations=1&locale=en")
t("BIS","https://stats.bis.org/api/v1/data/WS_CBPOL/D.AU+CA+CH+GB+JP+MX+NO+NZ+US+XM/all?startPeriod=2022-06-01&format=csv","bis")
F="https://fred.stlouisfed.org/graph/fredgraph.csv?cosd=2022-06-01&id="
for s in ("DCOILBRENTEU","BAMLH0A0HYM2","DHHNGSP"): t("FRED_"+s,F+s,"fred_"+s)
for s in ("BZ=F","HG=F","GC=F","SI=F","TIO=F","^MOVE","HYG","NG=F","TTF=F","DX-Y.NYB","^VIX","^N225","FXI","EURUSD=X","GBPUSD=X","JPY=X","CHF=X","AUDUSD=X","CAD=X","NZDUSD=X","NOK=X","MXN=X","ES=F","ZQ=F","^FVX","ZT=F"):
    t("YH_"+s,"https://query1.finance.yahoo.com/v8/finance/chart/%s?range=5y&interval=1d"%urllib.request.quote(s),"yh_"+re.sub("[^A-Za-z0-9]","",s)); time.sleep(1)
t("SNBsight","https://data.snb.ch/api/cube/snbgwdchfsgw/data/csv/en","snbs")
t("JPint","https://www.mof.go.jp/english/policy/international_policy/reference/feio/index.html")
t("NZ2","https://www.rbnz.govt.nz/statistics/series/exchange-and-interest-rates/wholesale-interest-rates")
t("FFact","https://nfs.faireconomy.media/ff_calendar_thisweek.json")
open("proba.txt","w").write("\n".join(out))
