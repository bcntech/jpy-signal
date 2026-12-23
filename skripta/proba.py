import urllib.request
UA={"User-Agent":"Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/126 Safari/537.36","Accept":"*/*"}
def g(u):
    try: return urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=40).read().decode("utf-8","replace")
    except Exception as e: return "GRESKA %s %s"%(type(e).__name__,e)
o=[]
for n,u in (("CA","https://www.bankofcanada.ca/valet/observations/V39079/csv?recent=5"),
 ("CA2","https://www.bankofcanada.ca/valet/observations/V122530/csv?recent=3"),
 ("NO","https://data.norges-bank.no/api/data/IR/B.KPRA.SD.R?format=csv&lastNObservations=5&locale=en"),
 ("AUcsv","https://www.rba.gov.au/statistics/tables/csv/f2-data.csv"),
 ("AUdaily","https://www.rba.gov.au/statistics/tables/csv/f2-daily.csv"),
 ("BIS","https://stats.bis.org/api/v1/data/WS_CBPOL/D.MX+JP+NZ/all?lastNObservations=2&format=csv"),
 ("BIS2","https://stats.bis.org/api/v2/data/dataflow/BIS/WS_CBPOL/1.0/D.MX+JP+NZ?lastNObservations=2&format=csv"),
 ("BANXICO","https://www.banxico.org.mx/SieInternet/consultarDirectorioInternetAction.do?accion=consultarCuadro&idCuadro=CF101&locale=en"),
 ("BoC2y","https://www.bankofcanada.ca/valet/observations/BD.CDN.2YR.DQ.YLD/csv?recent=3")):
    x=g(u); o.append("## %s %d %s ... %s"%(n,len(x),x[:200].replace("\n","\\n"),x.rstrip(", \r\n")[-420:].replace("\n","\\n")))
open("proba.txt","w").write("\n".join(o))
