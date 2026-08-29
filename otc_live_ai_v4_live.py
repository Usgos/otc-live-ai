import json,time,os,sys
from pathlib import Path
from collections import defaultdict
from datetime import datetime
sys.path.insert(0,str(Path(__file__).resolve().parent))
from otc_live_ai_v4_engine import Predictor, make_features

BASE=Path(__file__).resolve().parent; RAW=BASE/'data'/'all_otc_candles.jsonl'; PAIRS=BASE/'selected_pairs.txt'; OUT=BASE/'data'/'ai_signals.jsonl'; STATE=BASE/'data'/'ai_live_state.json'; HISTORY=BASE/'data'/'ai_history.jsonl'
REFRESH=5; ENTRY_START=50; MIN_TRAIN=240; THRESHOLD=.60

def pairs():
 try:return [x.strip() for x in PAIRS.read_text().splitlines() if x.strip()]
 except:return []

def read_raw():
 d=defaultdict(list)
 if not RAW.exists(): return d
 with RAW.open(encoding='utf-8', errors='ignore') as f:
  for line in f:
   try:
    x=json.loads(line); r=x.get('raw')
    if isinstance(r, dict):
     a=str(x.get('asset') or r.get('asset') or r.get('symbol'))
     t=float(r.get('time') or r.get('timestamp') or x.get('received_at'))
     p=float(r.get('price') or r.get('close') or r.get('value'))
    elif isinstance(r, list) and len(r)>=3:
     a=str(r[0]); t=float(r[1]); p=float(r[2])
    else: continue
    if a and a != 'None' and p > 0: d[a].append((t,p))
   except (TypeError, ValueError, KeyError, json.JSONDecodeError):
    continue
 for a in list(d): d[a]=sorted(set(d[a]), key=lambda z:z[0])
 return d

def candles_from_ticks(ticks):
 out=[]
 for b,vals in sorted(ticks.items()):
  vals=sorted(vals)
  ps=[p for _,p in vals]
  if ps:out.append({'time':b,'open':ps[0],'high':max(ps),'low':min(ps),'close':ps[-1]})
 return out

def build_training(raw,cutoff=50):
 events=[]
 for a,vals in raw.items():
  if len(vals)<100:continue
  mins=defaultdict(list)
  for t,p in vals: mins[int(t//60)*60].append((t,p))
  closed=candles_from_ticks(mins)
  by={int(x['time']):x for x in closed}
  times=sorted(by)
  for idx,b in enumerate(times[:-1]):
   # use latest tick at or before b+cutoff; require enough prior closed candles
   snap=[z for z in mins[b] if z[0] <= b+cutoff]
   if not snap or idx<24:continue
   base=closed[:idx]
   cur=by[b].copy(); cur['open']=snap[0][1]; ps=[p for _,p in snap]; cur['high']=max(ps); cur['low']=min(ps); cur['close']=ps[-1]; cur['time']=b
   rows=base+[cur]
   x=make_features(rows)
   if x is None:continue
   n=by[times[idx+1]]['close']; c=cur['close']; y=1 if n>c else 0 if n<c else -1
   events.append((b,a,x,y))
 events.sort(key=lambda z:z[0]); return events

def current_candle(raw,a,now):
 b=int(now//60)*60; vals=[z for z in raw.get(a,[]) if int(z[0]//60)*60==b]
 if not vals:return None,b
 ps=[p for _,p in sorted(vals)]
 return {'time':b,'open':ps[0],'high':max(ps),'low':min(ps),'close':ps[-1]},b

def load_closed(raw,a,b):
 mins=defaultdict(list)
 for t,p in raw.get(a,[]):
  bb=int(t//60)*60
  if bb<b:mins[bb].append((t,p))
 return candles_from_ticks(mins)

def write(obj):
 OUT.parent.mkdir(exist_ok=True)
 with OUT.open('a',encoding='utf-8') as f:f.write(json.dumps(obj,separators=(',',':'))+'\n')


def settle_history(raw):
    if not HISTORY.exists(): return []
    try: hist=[json.loads(x) for x in HISTORY.read_text(encoding='utf-8',errors='ignore').splitlines() if x.strip()]
    except: return []
    changed=False
    for x in hist:
        if x.get('result') is not None: continue
        a=x.get('asset'); b=int(x.get('candle_time',0)); vals=[p for t,p in raw.get(a,[]) if int(t//60)*60==b+60]
        if not vals: continue
        exitp=float(vals[-1]); entry=float(x['entry_price']); sig=x['signal']
        x['exit_price']=exitp; x['result']='TIE' if exitp==entry else ('WIN' if (sig=='CALL' and exitp>entry) or (sig=='PUT' and exitp<entry) else 'LOSS'); x['settled_at']=b+60; changed=True
    if changed:
        HISTORY.write_text(''.join(json.dumps(x,separators=(',',':'))+'\n' for x in hist[-10000:]),encoding='utf-8')
    return hist

def stats(hist):
    w=sum(x.get('result')=='WIN' for x in hist); l=sum(x.get('result')=='LOSS' for x in hist); t=sum(x.get('result')=='TIE' for x in hist); d=w+l
    return {'signals':len(hist),'wins':w,'losses':l,'ties':t,'accuracy':round(100*w/d,2) if d else 0.0}

def main():
 ps=pairs(); print('OTC AI V4 | pairs',len(ps),'| entry window',ENTRY_START,'-',59,'sec')
 raw=read_raw(); events=build_training(raw)
 model=Predictor(MIN_TRAIN,5000,THRESHOLD)
 last_signal={}
 while True:
  try:
   now=time.time(); sec=int(now%60)
   # refresh raw each cycle; 5-sec cadence is intentional.
   raw=read_raw(); events=build_training(raw)
   model.update_training(events,int(now//60)*60 - 60)
   hist=settle_history(raw); results={}
   if sec>=ENTRY_START:
    for a in ps:
     cur,b=current_candle(raw,a,now)
     if not cur:continue
     closed=load_closed(raw,a,b)
     x=make_features(closed+[cur])
     if x is None:continue
     r=model.predict(x)
     # one signal per pair per minute; no spam.
     if r['signal']!='NO TRADE' and last_signal.get(a)!=b:
      rec={'created_at':time.time(),'candle_time':b,'asset':a,'entry_price':cur['close'],'signal':r['signal'],'probability':r['probability'],'model':'adaptive-logistic-v3-strict-walkforward','expiry':'next_1m_candle'}
      write(rec);
      with HISTORY.open('a',encoding='utf-8') as hf: hf.write(json.dumps(rec,separators=(',',':'))+'\n')
      last_signal[a]=b
     results[a]={'signal':r['signal'],'probability':r['probability'],'price':cur['close'],'candle_time':b}
   hist=settle_history(raw); st=stats(hist); state={'updated_at':time.time(),'server_second':sec,'entry_window':sec>=ENTRY_START,'model_ready':model.model.ready,'training_samples':len([e for e in events if e[3] in (0,1)]),'signals':results,'stats':st,'note':'Prediction only. No automatic trades.'}
   STATE.write_text(json.dumps(state,indent=2),encoding='utf-8')
   print(datetime.now().strftime('%H:%M:%S'), 'sec',sec,'model',model.model.ready,'samples',state['training_samples'],'signals',sum(r['signal']!='NO TRADE' for r in results.values()))
   time.sleep(REFRESH)
  except KeyboardInterrupt:break
  except Exception as e:
   print('ERROR',type(e).__name__,e); time.sleep(REFRESH)
if __name__=='__main__':main()
