from fastapi import FastAPI
from fastapi.responses import HTMLResponse, JSONResponse
from pathlib import Path
import json
app=FastAPI(title='OTC Live AI V4')
BASE=Path(__file__).resolve().parent; STATE=BASE/'data'/'ai_live_state.json'
HTML='''<!doctype html><html><head><meta name="viewport" content="width=device-width,initial-scale=1"><title>OTC Live AI V4</title><style>body{font-family:system-ui;background:#0b0b0f;color:#eee;margin:0;padding:14px}.box{background:#15151d;border-radius:14px;padding:13px;margin:10px 0}h1{font-size:22px}table{width:100%;border-collapse:collapse}td,th{padding:8px 5px;border-bottom:1px solid #292934;text-align:left}.call{font-weight:800}.put{font-weight:800}.nt{opacity:.55}.small{opacity:.7;font-size:12px}.good{font-weight:800}</style></head><body><h1>⚡ OTC Live AI V4</h1><div id="stats" class="box">Loading…</div><div class="box"><table><thead><tr><th>Pair</th><th>Signal</th><th>Prob.</th><th>Price</th></tr></thead><tbody id="rows"></tbody></table></div><p class="small">Model output only. No automatic trades. Signals are intended for the next 1-minute candle and are only emitted in the final 10 seconds of the current minute.</p><script>async function go(){try{let d=await fetch('/state',{cache:'no-store'}).then(r=>r.json()),s=d.stats||{};document.getElementById('stats').innerHTML=`Model: <b>${d.model_ready?'READY':'WARM-UP'}</b> · Training samples: ${d.training_samples||0}<br>Accuracy: <b>${s.accuracy||0}%</b> · W ${s.wins||0} / L ${s.losses||0} / T ${s.ties||0} · Signals ${s.signals||0}<br>Entry window: <b>${d.entry_window?'OPEN':'closed'}</b>`;let arr=Object.entries(d.signals||{}).sort((a,b)=>(b[1].probability||0)-(a[1].probability||0));document.getElementById('rows').innerHTML=arr.map(([a,r])=>`<tr><td>${a}</td><td class="${r.signal=='CALL'?'call':r.signal=='PUT'?'put':'nt'}">${r.signal}</td><td>${r.probability}%</td><td>${r.price}</td></tr>`).join('')}catch(e){document.getElementById('stats').textContent='Waiting for AI process…'}}go();setInterval(go,3000)</script></body></html>'''
@app.get('/',response_class=HTMLResponse)
def home(): return HTML
@app.get('/state')
def state():
 if not STATE.exists(): return JSONResponse({'stats':{},'signals':{},'model_ready':False})
 try:return json.loads(STATE.read_text(encoding='utf-8'))
 except:return JSONResponse({'stats':{},'signals':{},'model_ready':False})
