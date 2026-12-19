import re, unicodedata, time, json
from pathlib import Path
DEFAULT={'provider':'claude','model':'sonnet','effort':None}
ALIASES={'claude':'claude','claude code':'claude','chatgpt':'codex','chat gpt':'codex','codex':'codex','google':'agy','gemini':'agy','agy':'agy','a g y':'agy','antigravity':'agy'}
def norm(s):
    return ' '.join(re.findall(r'[a-z0-9]+',unicodedata.normalize('NFKD',s.lower()).encode('ascii','ignore').decode()))
WAKE=re.compile(r'^(?:hey |he |eh |et |salut )?(?:murloc|murlock|mur loc|mur lock|merloc|mureloc|murelac|murlok)\b')
WAKE_RAW=re.compile(r'^\s*(?:(?:hey|hé|eh|et|salut)[\s,.-]+)?(?:murloc[k]?|mur\s*lo[c k]+|merloc|mureloc|murelac|murlok)\b',re.I)
END_RAW=re.compile(r'\bfin[\s,.-]+(?:murloc[k]?|mur\s*lo[c k]+|merloc|mureloc|murelac|murlok)\s*[,!.?;:-]*$',re.I)
def strip_wake(s):
    m=WAKE_RAW.search(s)
    return s[m.end():].lstrip(' ,.!?:;-') if m else ''
def has_end(s):
    return bool(END_RAW.search(s))
def strip_end(s):
    return END_RAW.sub('',s).rstrip(' ,.!?:;-') if END_RAW.search(s) else s.strip()

EFFORT={'low':'low','bas':'low','faible':'low','medium':'medium','moyen':'medium','normal':None,'par defaut':None,'defaut':None,'high':'high','haut':'high','eleve':'high','xhigh':'xhigh','tres eleve':'xhigh','max':'max','maximum':'max','maximal':'max','max 2':'max','maximum 2':'max','max deux':'max'}
def route(s):
    n=norm(s)
    groups={
      'send':('confirme l envoi','confirme l envoie','je confirme l envoi'),
      'cancel':('annule','annuler','non','efface le brouillon'),
      'new':('nouvelle conversation','nouveau chat','nouvelle discussion','recommence'),
      'continue':('continue','continue la conversation','reprends la conversation','reprends la derniere conversation'),
      'sleep':('silence','en veille','mets toi en veille','fin de conversation'),
      'status':('statut','etat','quota','quotas','disponibilites','quelle ia utiliser','quelle ia','quelles ia','quelles ia sont disponibles','quelles sont les ia disponibles','liste des ia','quelles ia disponibles','quels modeles','quel modele'),
      'help':('aide','commandes','quelles commandes','comment ca marche')}
    for k,v in groups.items():
        if n in v:return {'kind':k}
    # Match the routing prefix on the original text so the prompt keeps punctuation.
    a='|'.join(sorted(ALIASES,key=len,reverse=True))
    m=re.match(r'^\s*(?:(?:demande\s+(?:[àa]|au)|demanda|utilise|choisis|passe\s+[àa])\s+)('+a+r')\b[\s,:.!?-]*(.*)$',s,re.I|re.S)
    if not m:
        return {'kind':'prompt','text':s.strip()}
    p=ALIASES[norm(m[1])]; rest=m[2]; model=None; effort=None
    if p=='claude':
        mm=re.match(r'^(opus|sonnet|haiku)\b[\s,:.!?-]*(.*)$',rest,re.I|re.S)
        if mm:model=mm[1].lower();rest=mm[2]
        else:model='sonnet'
    elif p=='agy':
        mm=re.match(r'^(?:mod[eè]le\s+)?(gemini(?:-[a-z0-9]+)+)\b[\s,:.!?-]*(.*)$',rest,re.I|re.S)
        if mm:model=mm[1].lower();rest=mm[2]
    elif p=='codex':
        mm=re.match(r'^(?:mod[eè]le\s+)?(gpt(?:-[a-z0-9.]+)+)\b[\s,:.!?-]*(.*)$',rest,re.I|re.S)
        if mm:model=mm[1].lower();rest=mm[2]
    ee=re.match(r'^(?:en\s+)?effort\s+(max(?:imum)?\s+(?:2|deux)|par\s+d[eé]faut|tr[eè]s\s+[eé]lev[eé]|maximum|maximal|max|xhigh|high|medium|low|[eé]lev[eé]|haut|moyen|faible|bas|normal|d[eé]faut)\b[\s,:.!?-]*(.*)$',rest,re.I|re.S)
    if ee:effort=EFFORT.get(norm(ee[1]));rest=ee[2]
    rest=re.sub(r'^(?:de\s+|d[’\x27]|que\s+)','',rest,flags=re.I).strip()
    return {'kind':'select','provider':p,'model':model,'effort':effort,'text':rest}
def context(last, now=None):
    now=time.time() if now is None else now
    if last and last.get('id') and 0<=now-last.get('at',0)<300:
        return {k:last.get(k) for k in ('provider','model','effort','id')}
    return dict(DEFAULT,id=None)
if __name__=='__main__':
    assert route('demande à Claude Opus en effort max 2 de créer un jeu')['text']=='créer un jeu'
    assert route('demande à Claude Opus en effort max 2 de créer un jeu')['effort']=='max'
    assert route('demande à ChatGPT en effort max, écris un test')['provider']=='codex'
    assert route('demande à Google')['provider']=='agy'
    assert route('quelle IA utiliser')['kind']=='status'
    assert context({'id':'x','at':100,'provider':'agy'},399)['id']=='x'
    assert context({'id':'x','at':100,'provider':'agy'},400)['provider']=='claude'
    print('7 tests routeur OK')
