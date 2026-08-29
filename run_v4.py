import subprocess,sys,time,signal
from pathlib import Path
BASE=Path(__file__).resolve().parent
procs=[]

def start(cmd):
 p=subprocess.Popen(cmd,cwd=BASE); procs.append(p); return p

def main():
 print('=== OTC LIVE AI V4 ===')
 print('Starting WebSocket collector, AI engine and dashboard...')
 start([sys.executable,'stream_all_v4.py'])
 time.sleep(2)
 start([sys.executable,'otc_live_ai_v4_live.py'])
 start([sys.executable,'-m','uvicorn','otc_live_ai_v4_dashboard:app','--host','0.0.0.0','--port','8000'])
 try:
  while True:
   dead=[p for p in procs if p.poll() is not None]
   if dead:
    print('A process stopped:',dead[0].returncode)
   time.sleep(2)
 except KeyboardInterrupt:pass
 finally:
  for p in procs:
   if p.poll() is None:
    try:p.terminate()
    except:pass
  for p in procs:
   try:p.wait(timeout=5)
   except:
    try:p.kill()
    except:pass

if __name__=='__main__':main()
