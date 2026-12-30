"""Run only against fresh local lab windows. No model calls."""
import sys, json, secrets, subprocess, threading, time, traceback
from pathlib import Path
from unittest.mock import patch
from concurrent.futures import ThreadPoolExecutor
import native_quiz as nq
import smart
from capture import windows,u

browsers={'Edge':r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
          'Chrome':r"C:\Program Files\Google\Chrome\Application\chrome.exe"}
def answer(*args):
    n=args[-1].split('】 ')[1].split('.')[0]
    return {'1':'ACE','2':'B','3':'C','8':'BD'}[n],''
def fill(*args):
    return json.dumps({'answers':['北京','H2O'] if '化学式' in args[-1] else ['春天 / Spring + 2026！\n第二行：50% & <ok>']})

def case(browser,mode,width):
    token=secrets.token_hex(8)
    url=Path('稳定性实验室.html').resolve().as_uri()+'#'+token+'-'+mode
    def find():
        return next((h for t,h in windows().items() if 'ZL-Lab '+token in t),None)
    def log(*a):print(browser,mode,width,*a,flush=True)
    if '--stagger' in sys.argv and browser=='Edge':time.sleep(4)
    start=time.monotonic()
    h=None
    try:
        subprocess.Popen([browsers[browser],"--app="+url,f"--window-size={width},640", "--window-position="+("10,20" if browser=="Edge" else "460,100")])
        for _ in range(80):
            time.sleep(.2)
            h=find()
            if h:break
        if not h:raise RuntimeError('missing window')
        log('foreground',u.GetForegroundWindow()==h)
        def emit(k,v):
            if k=='log':log(v)
        stopped=False
        try:
            smart.run(h,dict(base="",model="",key="",background=True),8,"auto",threading.Event(),emit)
        except ValueError as exc:
            log(str(exc))
            if mode=='swap' and '替换' in str(exc):stopped=True
            else:raise
        time.sleep(1.3)
        for i in range(4):
            try:
                data=nq.helper(h)
                if data:break
            except nq.SnapshotUnavailable:
                if i==3:raise
            time.sleep(.4)
        state=next(c['name'] for c in data['nodes'] if c['name'].startswith('LAB '))
        log(state,'seconds',round(time.monotonic()-start,1))
        return state.startswith('LAB PASS') and stopped==(mode=='swap')
    except Exception:
        traceback.print_exc()
        return False
    finally:
        if h and find()==h:u.PostMessageW(h,16,0,0)

if __name__=='__main__':
    with patch.object(nq,'solve',answer),patch.object(nq,'chat',fill),patch.object(smart,'grab',side_effect=AssertionError('unexpected capture')),ThreadPoolExecutor(2 if '--parallel' in sys.argv else 1) as pool:
        results=[]
        scenarios=[('normal',980),('normal',560),('swap',760)]
        for mode,width in scenarios:
            jobs=[pool.submit(case,b,mode,width) for b in reversed(browsers)]
            results.extend(j.result() for j in jobs)

        print('RESULTS',results)
        if len(results)!=6 or not all(results):raise SystemExit(1)
