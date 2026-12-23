import urllib.request,urllib.error,lzma,time,datetime as dt,numpy as np
UA={"User-Agent":"Mozilla/5.0"}; T0=time.time(); out=[]
def P(*a):
    s=" ".join(str(x) for x in a); out.append(s); print(s,flush=True)
DT=np.dtype([("ms",">u4"),("a",">u4"),("b",">u4"),("va",">f4"),("vb",">f4")])
def hour(s,d,h):
    u="https://datafeed.dukascopy.com/datafeed/%s/%d/%02d/%02d/%02dh_ticks.bi5"%(s,d.year,d.month-1,d.day,h)
    for k in range(4):
        try:
            b=urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=30).read(); time.sleep(1.2)
            return np.frombuffer(lzma.decompress(b),DT) if b else None
        except urllib.error.HTTPError as e:
            if e.code==404: return None
            time.sleep(6*(k+1))
        except Exception: time.sleep(4)
    return None
days=[]; d=dt.date(2026,12,22)
while len(days)<10:
    if d.weekday()<5: days.append(d)
    d-=dt.timedelta(days=1)
days=days[::-1]
def sim(name,sig,ends,A,B,tp,sl,com,pip,dayid,res):
    """sig: +1/-1/0 na kraju svakog bara; ulaz na sledecem tiku po ask/bid; jedna pozicija"""
    free=0; R=[]
    for i in np.nonzero(sig)[0]:
        t=ends[i]+1
        if t<free or t>=len(A)-2: continue
        s=sig[i]; e=A[t] if s>0 else B[t]; m0=(A[t]+B[t])/2; j=t+1; hit=None
        lim=min(len(A),t+60000)
        while j<lim:
            k=min(j+3000,lim); x=(B[j:k]-e) if s>0 else (e-A[j:k])
            w=np.nonzero((x>=tp)|(x<=-sl))[0]
            nd=np.nonzero(dayid[j:k]!=dayid[t])[0]
            if len(nd) and (not len(w) or nd[0]<=w[0]): hit=j+max(nd[0]-1,0); break
            if len(w): hit=j+w[0]; break
            j=k
        if hit is None: hit=lim-1
        g=(B[hit]-e) if s>0 else (e-A[hit]); gm=s*((A[hit]+B[hit])/2-m0)
        R.append((g-com,gm,dayid[t])); free=hit+1
    if len(R)<20: return
    R=np.array(R); h=R[:,2]<5; q=R[:,0]
    P("  %-22s TP%4.1f SL%4.1f | n %4d | dobitnih %4.1f%% | bez troska %+.2f pipsa | sa troskom %+.2f (1.pol %+.2f, 2.pol %+.2f) t %.1f"%(name,tp,sl,len(R),100*(q>0).mean(),R[:,1].mean(),q.mean(),q[h].mean() if h.any() else 0,q[~h].mean() if (~h).any() else 0,q.mean()/(q.std()/len(q)**.5)))
for s,pip,px in (("EURUSD",10.,1.0),("USDJPY",10.,1.0)):
    A=[];B=[];VA=[];VB=[];D=[];nh=0
    for di,d in enumerate(days):
        for h in range(7,17):
            if time.time()-T0>1300: break
            r=hour(s,d,h)
            if r is None or not len(r): continue
            nh+=1; A.append(r["a"].astype(float)/pip);B.append(r["b"].astype(float)/pip);VA.append(r["va"].astype(float));VB.append(r["vb"].astype(float));D.append(np.full(len(r),di))
    if not A: P(s,"nema podataka"); continue
    A,B,VA,VB,D=map(np.concatenate,(A,B,VA,VB,D)); M=(A+B)/2
    com=2*35e-6*M.mean()   # provizija 35 USD/milion u svakom smeru, u pipsima
    P("==",s,days[0],days[-1],"sati",nh,"tikova",len(A),"po satu",len(A)//nh,"| spred prosek %.2f medijana %.2f | provizija %.2f | ukupno %.2f pipsa"%((A-B).mean(),np.median(A-B),com,(A-B).mean()+com))
    for N in (100,500):
        nb=len(M)//N; X=M[:nb*N].reshape(nb,N); hi=X.max(1);lo=X.min(1);c=X[:,-1];ends=np.arange(nb)*N+N-1
        dm=np.sign(np.diff(M,prepend=M[0]))[:nb*N].reshape(nb,N).sum(1); vi=((VB-VA)[:nb*N].reshape(nb,N).sum(1))/(VB+VA)[:nb*N].reshape(nb,N).sum(1)
        P(" tick bar",N,": prosecan raspon %.2f pipsa"%(hi-lo).mean(),"barova",nb)
        w=20; sig={}
        hh=np.array([hi[max(0,i-w):i].max() if i>=w else np.inf for i in range(nb)]); ll=np.array([lo[max(0,i-w):i].min() if i>=w else -np.inf for i in range(nb)])
        bo=np.where(c>hh,1,np.where(c<ll,-1,0)); sig["proboj 20 barova"]=bo; sig["kontra proboja"]=-bo
        def ema(x,n):
            y=np.empty_like(x);y[0]=x[0];k=2/(n+1)
            for i in range(1,len(x)): y[i]=y[i-1]+k*(x[i]-y[i-1])
            return y
        f=np.sign(ema(c,9)-ema(c,21)); cr=np.where(f!=np.roll(f,1),f,0); cr[:25]=0; sig["ukrstanje EMA 9/21"]=cr
        ms=np.array([c[i-w:i].mean() if i>=w else np.nan for i in range(nb)]); sd=np.array([c[i-w:i].std() if i>=w else np.nan for i in range(nb)])
        z=(c-ms)/sd; sig["Bollinger povratak"]=np.where(z>2,-1,np.where(z<-2,1,0))
        def zs(x,n=200): return np.array([(x[i]-x[i-n:i].mean())/x[i-n:i].std() if i>=n else 0 for i in range(len(x))])
        q=zs(dm); sig["pritisak tikova"]=np.where(q>2,1,np.where(q<-2,-1,0))
        q=zs(vi); sig["neravnoteza bid/ask"]=np.where(q>2,1,np.where(q<-2,-1,0))
        for tp,sl in ((3.,3.),(10.,7.)):
            for k,v in sig.items(): sim(k,v.astype(int),ends,A,B,tp,sl,com,pip,D,None)
P("vreme",int(time.time()-T0),"s")
open("proba.txt","w").write("\n".join(out))
