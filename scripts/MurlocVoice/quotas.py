import json, re, subprocess, threading, queue, time
from engines import run,WORK,FLAGS
def codex_limits():
    p=subprocess.Popen(['codex','app-server','--listen','stdio://'],cwd=WORK,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,encoding='utf-8',creationflags=FLAGS)
    q=queue.Queue()
    def read():
        for l in p.stdout:
            try:q.put(json.loads(l))
            except Exception:pass
    threading.Thread(target=read,daemon=True).start()
    def send(o):p.stdin.write(json.dumps(o)+'\n');p.stdin.flush()
    def wait(i):
        until=time.monotonic()+20
        while time.monotonic()<until:
            try:o=q.get(timeout=max(.1,until-time.monotonic()))
            except queue.Empty:break
            if o.get('id')==i:return o.get('result',{})
        return {}
    try:
        send({'id':1,'method':'initialize','params':{'clientInfo':{'name':'murloc_voice','version':'0.1.0'},'capabilities':{'experimentalApi':True}}})
        if not wait(1):return {}
        send({'method':'initialized','params':{}})
        send({'id':3,'method':'account/read','params':{'refreshToken':False}})
        send({'id':2,'method':'account/rateLimits/read','params':{}})
        r=wait(2);ls=r.get('rateLimits',{})
        out={}
        for w in (ls.get('primary'),ls.get('secondary')):
            if not isinstance(w,dict) or not isinstance(w.get('usedPercent'),(int,float)):continue
            mins=w.get('windowDurationMins')
            if isinstance(mins,(int,float)):out['week' if mins>=10000 else 'short']=max(0,100-w['usedPercent'])
        return out
    finally:
        p.terminate()
def agy_limits():
    r=run(['agy','usage'],timeout=25)
    s=r.stdout.decode('utf-8','replace')
    out={}
    for window,v in re.findall(r'(?im)^Gemini Models\s+(Weekly|Five Hour) Limit Remaining\s+(\d+)%',s):
        out['week' if window=='Weekly' else 'short']=int(v)
    return out
def get(p):
    try:
        if p=='codex':return codex_limits()
        if p=='agy':return agy_limits()
    except Exception:pass
    return {}
def low(q):return q.get('short',100)<10 or q.get('week',100)<5
def pick(c,lookup=get):
    if c.get('explicit'):return c
    order=[c['provider']]+[p for p in ('claude','codex','agy') if p!=c['provider']]
    for p in order:
        if low(lookup(p)):continue
        if p==c['provider']:return c
        return dict(provider=p,model='sonnet' if p=='claude' else None,effort=None,id=None)
    return None
def describe(p,q):
    return {'claude':'Claude','codex':'ChatGPT Codex','agy':'Google Gemini'}[p]+': fenêtre courte '+(str(q['short'])+' pour cent restants' if 'short' in q else 'inconnue')+', semaine '+(str(q['week'])+' pour cent restants' if 'week' in q else 'inconnue')+'.'
