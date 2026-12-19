"""Quota queries through the three installed CLIs; no credentials stored."""
import json,re,subprocess,threading,queue,time,logging
from concurrent.futures import ThreadPoolExecutor
from engines import run,WORK,FLAGS,jsonlines
PROVIDERS=('claude','codex','agy')
CACHE={};LOCK=threading.Lock();REFRESH_LOCK=threading.Lock()
TTL=180;MAX_AGE=600;ERROR_TTL=30

def remaining(v):return round(max(0,min(100,100-float(v))),1)

def parse_claude(raw):
    for o in reversed(jsonlines(raw)):
        if not isinstance(o,dict) or o.get('type')!='result':continue
        if o.get('is_error'):return {'error':'quota indisponible'}
        text=o.get('result','')
        out={}
        for pattern,key in ((r'(?im)^Current session:\s*([\d.]+)% used','short'),(r'(?im)^Current week(?: \(all models\))?:\s*([\d.]+)% used','week')):
            m=re.search(pattern,text)
            if m:out[key]=remaining(m[1])
        return out or {'error':'quota non exposé'}
    return {'error':'réponse de quota non reconnue'}

def quota_cli(provider):
    # Quota reads must not go through the global request broker.
    try:
        from gateway_common import native
        return native(provider)
    except (OSError,ValueError,KeyError,RuntimeError):return provider

def claude_limits():
    r=run([quota_cli('claude'),'-p','/usage','--output-format','json','--no-session-persistence'],data=b'',timeout=25)
    if r.returncode:return {'error':'quota indisponible'}
    return parse_claude(r.stdout.decode('utf-8','replace'))

def parse_codex(r):
    if 'error' in r:
        message=str(r['error']).lower()
        return {'error':'reconnexion nécessaire','unavailable':True} if any(x in message for x in ('401','token_revoked','unauthorized')) else {'error':'quota indisponible'}
    result=r.get('result',r)
    ls=(result.get('rateLimitsByLimitId') or {}).get('codex') or result.get('rateLimits') or {}
    out={}
    for w in (ls.get('primary'),ls.get('secondary')):
        if not isinstance(w,dict) or not isinstance(w.get('usedPercent'),(int,float)):continue
        mins=w.get('windowDurationMins')
        if isinstance(mins,(int,float)):out['week' if mins>=10000 else 'short']=remaining(w['usedPercent'])
    return out or {'error':'quota non exposé'}

def codex_limits():
    p=subprocess.Popen([quota_cli('codex'),'app-server','--listen','stdio://'],cwd=WORK,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,encoding='utf-8',creationflags=FLAGS)
    q=queue.Queue()
    def read():
        for l in p.stdout:
            try:q.put(json.loads(l))
            except Exception:pass
    threading.Thread(target=read,daemon=True).start()
    def send(o):p.stdin.write(json.dumps(o)+'\n');p.stdin.flush()
    def wait(i):
        until=time.monotonic()+15
        while time.monotonic()<until:
            try:o=q.get(timeout=max(.1,until-time.monotonic()))
            except queue.Empty:break
            if o.get('id')==i:return o
        return {'error':{'message':'timeout'}}
    try:
        send({'id':1,'method':'initialize','params':{'clientInfo':{'name':'murloc_voice','version':'0.2.0'},'capabilities':{'experimentalApi':True}}})
        if 'error' in wait(1):return {'error':'initialisation indisponible'}
        send({'method':'initialized'})
        send({'id':2,'method':'account/rateLimits/read'})
        return parse_codex(wait(2))
    finally:
        if p.poll() is None:p.terminate()
        try:p.wait(timeout=3)
        except subprocess.TimeoutExpired:p.kill()

def parse_agy(s):
    out={}
    for group,window,v in re.findall(r'(?im)^(Gemini Models|Claude and GPT models)\s+(Weekly|Five Hour) Limit Remaining\s+(\d+%|disabled)',s):
        if group!='Gemini Models':continue
        key='week' if window=='Weekly' else 'short'
        out[key+'_disabled' if v.lower()=='disabled' else key]=True if v.lower()=='disabled' else int(v[:-1])
    return out or {'error':'quota non exposé'}

def agy_limits():
    r=run([quota_cli('agy'),'usage'],data=b'',timeout=25)
    if r.returncode:return {'error':'quota indisponible'}
    return parse_agy(r.stdout.decode('utf-8','replace'))

def get(p):
    try:
        q={'claude':claude_limits,'codex':codex_limits,'agy':agy_limits}[p]()
    except Exception:
        logging.warning('Lecture quota %s indisponible',p);q={'error':'quota indisponible'}
    with LOCK:CACHE[p]=(time.monotonic(),q)
    logging.info('Quota %s : %s',p,q)
    return q

def cached(p,max_age=MAX_AGE):
    with LOCK:t,q=CACHE.get(p,(0,{}))
    return dict(q) if time.monotonic()-t<=max_age else {}

def known(q):
    return not q.get('error') and any(k in q for k in ('short','week','short_disabled','week_disabled'))

def refresh(providers=PROVIDERS,force=False):
    providers=list(providers)
    # A cold request and the warm-up thread share one refresh, not two.
    with REFRESH_LOCK:
        missing=[]
        for p in providers:
            q=cached(p,TTL)
            if force or not q or (not known(q) and not cached(p,ERROR_TTL)):
                missing.append(p)
        if missing:
            with ThreadPoolExecutor(max_workers=3) as pool:list(pool.map(get,missing))
        return {p:cached(p) for p in providers}

def low(q):return bool(q.get('unavailable')) or q.get('short',100)<10 or q.get('week',100)<5

def pick(c,lookup=cached):
    if c.get('explicit'):return c
    order=[c['provider']]+[p for p in PROVIDERS if p!=c['provider']]
    for p in order:
        q=lookup(p)
        if low(q) or not known(q):continue
        if p==c['provider']:return c
        return dict(provider=p,model='sonnet' if p=='claude' else None,effort=None,id=None)
    return None

def pick_for_request(c):
    if c.get('explicit'):
        logging.info('Routeur : fournisseur explicitement demandé=%s',c['provider'])
        return c
    quotas=refresh()
    choice=pick(c,lambda p:quotas.get(p,{}))
    logging.info('Décision quota : %s -> %s',quotas,choice['provider'] if choice else 'aucun fournisseur vérifié')
    return choice

def describe(p,q):
    name={'claude':'Claude Code','codex':'ChatGPT Codex','agy':'Google Gemini via AGY'}[p]
    if q.get('unavailable'):return name+': reconnexion nécessaire.'
    def window(k):
        if q.get(k+'_disabled'):return 'désactivée par le fournisseur'
        if k in q:return f"{q[k]:g} pour cent restants"
        return 'inconnue'
    return name+': fenêtre courte '+window('short')+', semaine '+window('week')+'.'+(' '+q['error']+'.' if q.get('error') else '')
