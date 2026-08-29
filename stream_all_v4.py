import asyncio,json,os,time
from pathlib import Path
from dotenv import load_dotenv
from pyquotex.stable_api import Quotex

BASE=Path(__file__).resolve().parent
load_dotenv(BASE/'.env')
PERIOD=60; OUT=BASE/'data'/'all_otc_candles.jsonl'; OUT.parent.mkdir(parents=True,exist_ok=True)

async def main():
    email=os.getenv('QUOTEX_EMAIL'); password=os.getenv('QUOTEX_PASSWORD')
    if not email or not password: raise SystemExit('QUOTEX_EMAIL / QUOTEX_PASSWORD missing in .env')
    client=Quotex(email=email,password=password,lang='en')
    ok,reason=await client.connect(); print('Connected:',ok,reason)
    if not ok:return
    assets=[]
    try:
        all_assets=await client.get_all_assets()
        assets=[str(k) for k in all_assets if '_otc' in str(k).lower()]
        print('OTC pairs:',len(assets))
        for a in assets:
            try: await client.start_realtime_candle(a,PERIOD); print('STARTED',a)
            except Exception as e: print('START FAILED',a,e)
        last={}
        while True:
            for a in assets:
                try:
                    item=await client.get_realtime_candles(a)
                    if not item:continue
                    key=json.dumps(item,sort_keys=True,default=str)
                    if last.get(a)==key:continue
                    last[a]=key
                    with OUT.open('a',encoding='utf-8') as f:
                        f.write(json.dumps({'received_at':time.time(),'asset':a,'period':PERIOD,'raw':item},separators=(',',':'))+'\n')
                except Exception as e: print('ERROR',a,type(e).__name__,e)
            await asyncio.sleep(.5)
    finally:
        for a in assets:
            try: await client.unsubscribe_realtime_candle(a)
            except: pass
        try: await client.close()
        except: pass

if __name__=='__main__':asyncio.run(main())
