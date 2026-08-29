"""OTC adaptive prediction engine.

No broker orders are placed. This module only reads price data, trains a
walk-forward directional model, emits CALL/PUT/NO TRADE, and records outcomes.
"""
import math
from collections import defaultdict

EPS=1e-12
FEATURE_NAMES=['ret1','ret2','ret3','ret5','ret10','ret20','body','range','upper_wick','lower_wick','close_pos','ema9_dist','ema21_dist','rsi','atr14','vol10','mom5','mom10','slope10','streak','range_ratio']

def mean(x): return sum(x)/len(x) if x else 0.0

def std(x):
    if len(x)<2:return 0.0
    m=mean(x); return math.sqrt(sum((v-m)*(v-m) for v in x)/(len(x)-1))

def ema(v,n):
    if len(v)<n:return None
    e=mean(v[:n]); k=2/(n+1)
    for z in v[n:]: e=z*k+e*(1-k)
    return e

def rsi(v,n=14):
    if len(v)<n+1:return None
    gains=[]; losses=[]
    for a,b in zip(v[:-1],v[1:]):
        d=b-a; gains.append(max(d,0)); losses.append(max(-d,0))
    ag=mean(gains[:n]); al=mean(losses[:n])
    for i in range(n,len(gains)):
        ag=((n-1)*ag+gains[i])/n; al=((n-1)*al+losses[i])/n
    return 1.0 if al<EPS else 1-1/(1+ag/al)

def slope(v):
    n=len(v)
    if n<2:return 0.0
    xm=(n-1)/2; ym=mean(v); den=sum((i-xm)**2 for i in range(n)) or 1
    return sum((i-xm)*(y-ym) for i,y in enumerate(v))/den

def make_features(rows):
    if len(rows)<25:return None
    rows=rows[-60:]
    c=[float(x['close']) for x in rows]; o=[float(x['open']) for x in rows]; h=[float(x['high']) for x in rows]; l=[float(x['low']) for x in rows]
    p=max(abs(c[-1]),EPS); e9=ema(c,9); e21=ema(c,21); rr=rsi(c,14)
    rng=max(h[-1]-l[-1],EPS)
    body=(c[-1]-o[-1])/p; upper=(h[-1]-max(o[-1],c[-1]))/p; lower=(min(o[-1],c[-1])-l[-1])/p
    close_pos=(c[-1]-l[-1])/rng
    trs=[]
    for i in range(1,len(c)):
        trs.append(max(h[i]-l[i],abs(h[i]-c[i-1]),abs(l[i]-c[i-1]))/max(abs(c[i]),EPS))
    atr=mean(trs[-14:]) if trs else 0
    vol=std([c[i]/c[i-1]-1 for i in range(1,len(c))][-10:])
    st=0
    for i in range(len(c)-1,0,-1):
        d=c[i]-c[i-1]
        if abs(d)<EPS:break
        s=1 if d>0 else -1
        if st==0:st=s
        elif s!= (1 if st>0 else -1):break
        st += s
        if abs(st)>=5:break
    avg_rng=mean([(h[i]-l[i])/max(abs(c[i]),EPS) for i in range(max(0,len(c)-10),len(c))])
    ret=lambda n:(c[-1]/c[-1-n]-1) if len(c)>n and abs(c[-1-n])>EPS else 0.0
    return [ret(1),ret(2),ret(3),ret(5),ret(10),ret(20),body,(h[-1]-l[-1])/p,upper,lower,close_pos,(p/e9-1) if e9 else 0,(p/e21-1) if e21 else 0,rr if rr is not None else .5,atr,vol,ret(5),ret(10),slope([x/p for x in c[-10:]]),st/5,((h[-1]-l[-1])/p)/(avg_rng+EPS)]

class LogisticModel:
    def __init__(self,dim,lr=.07,epochs=140,l2=.003):
        self.dim=dim; self.lr=lr; self.epochs=epochs; self.l2=l2; self.ready=False
        self.w=[0.0]*(dim+1); self.mu=[0.0]*dim; self.sd=[1.0]*dim
    def fit(self,X,y):
        if len(X)<40:return False
        self.mu=[mean([r[j] for r in X]) for j in range(self.dim)]
        self.sd=[max(std([r[j] for r in X]),1e-5) for j in range(self.dim)]
        Z=[[(r[j]-self.mu[j])/self.sd[j] for j in range(self.dim)] for r in X]
        self.w=[0.0]*(self.dim+1); n=len(Z)
        for _ in range(self.epochs):
            g=[0.0]*(self.dim+1)
            for row,t in zip(Z,y):
                z=self.w[0]+sum(a*b for a,b in zip(self.w[1:],row)); z=max(-30,min(30,z)); q=1/(1+math.exp(-z)); e=q-t
                g[0]+=e
                for j,a in enumerate(row,1):g[j]+=e*a
            inv=1/n; self.w[0]-=self.lr*g[0]*inv
            for j in range(1,self.dim+1):self.w[j]-=self.lr*(g[j]*inv+self.l2*self.w[j])
        self.ready=True; return True
    def predict(self,x):
        if not self.ready:return .5
        z=self.w[0]+sum(w*(a-m)/s for w,a,m,s in zip(self.w[1:],x,self.mu,self.sd)); z=max(-30,min(30,z))
        return 1/(1+math.exp(-z))

def build_samples(candles, cutoff_offset=50):
    """Build realistic pre-entry samples: snapshot near second cutoff_offset,
    target is next 1-minute candle direction."""
    events=[]
    for asset,rows in candles.items():
        rows=sorted(rows,key=lambda x:int(x['time']))
        for i in range(24,len(rows)-1):
            cur=rows[i]
            # rows may already be partial snapshots; require normal minute candle.
            x=make_features(rows[:i+1])
            if x is None:continue
            c=float(rows[i]['close']); n=float(rows[i+1]['close'])
            y=1 if n>c else 0 if n<c else -1
            events.append((int(cur['time']),asset,x,y))
    events.sort(key=lambda z:z[0]); return events

class Predictor:
    def __init__(self,min_train=240,max_train=5000,threshold=.60):
        self.min_train=min_train; self.max_train=max_train; self.threshold=threshold
        self.model=LogisticModel(len(FEATURE_NAMES)); self.samples=[]; self.last_train=None
    def update_training(self,events,now_ts):
        # Only outcomes strictly before current minute may train the model.
        # An event at minute t becomes trainable only after candle t+1 has closed.
        eligible=[e for e in events if e[0]+60<=now_ts and e[3] in (0,1)][-self.max_train:]
        if len(eligible)<self.min_train:return False
        key=eligible[-1][0]
        if key==self.last_train:return self.model.ready
        self.model.fit([e[2] for e in eligible],[e[3] for e in eligible]); self.last_train=key; return self.model.ready
    def predict(self,x):
        p=self.model.predict(x)
        if not self.model.ready:return {'signal':'NO TRADE','probability':50.0,'reason':'MODEL WARM-UP'}
        if p>=self.threshold:return {'signal':'CALL','probability':round(p*100,2),'reason':'model'}
        if p<=1-self.threshold:return {'signal':'PUT','probability':round((1-p)*100,2),'reason':'model'}
        return {'signal':'NO TRADE','probability':round(max(p,1-p)*100,2),'reason':'below threshold'}
