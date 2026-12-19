import re, unicodedata, time, json
from pathlib import Path
DEFAULT={'provider':'claude','model':'sonnet','effort':None}
ALIASES={'claude':'claude','claude code':'claude','chatgpt':'codex','chat gpt':'codex','codex':'codex','google':'agy','gemini':'agy','agy':'agy','a g y':'agy','antigravity':'agy'}
def norm(s):
    return ' '.join(re.findall(r'[a-z0-9]+',unicodedata.normalize('NFKD',s.lower()).encode('ascii','ignore').decode()))
# Match only at the beginning. A greeting permits a small phonetic spelling
# tolerance, not arbitrary conversation mentioning Murloc.
WAKE_NAMES=('murloc','murlock','murlok','merloc','mureloc','murelac','meurloc','murlac','morlok','morloc','murlog','merlock','murlocq')
GREETINGS={'hey','he','eh','et','salut','hello','hei','ey','e'}
END_RAW=re.compile(r'\bfin[\s,.-]+(?:murloc[k]?|mur\s*lo[c k]+|merloc|mureloc|murelac|meurloc|murlok)\s*[,!.?;:-]*$',re.I)
def distance(a,b):
    row=list(range(len(b)+1))
    for i,x in enumerate(a,1):
        nextrow=[i]
        for j,y in enumerate(b,1):
            nextrow.append(min(nextrow[-1]+1,row[j]+1,row[j-1]+(x!=y)))
        row=nextrow
    return row[-1]
def wake_match(s):
    words=list(re.finditer(r"[^\W_]+",s,re.UNICODE))
    if not words:return None
    parts=[norm(w.group()) for w in words]
    greeting=parts[0] in GREETINGS
    i=int(greeting)
    if i>=len(words):return None
    for count in (1,2):
        if i+count>len(words):continue
        name=''.join(parts[i:i+count])
        exact=name in WAKE_NAMES
        near=greeting and 5<=len(name)<=9 and min(distance(name,x) for x in ('murloc','mureloc','merloc'))<=1
        if exact or near:return words[i+count-1].end()
    return None
class WakePattern:
    def search(self,s):return wake_match(s)
WAKE=WakePattern()
def strip_wake(s):
    end=wake_match(s)
    return s[end:].lstrip(' ,.!?:;-') if end is not None else ''
def wake_candidate(s):
    if wake_match(s) is not None:return True
    parts=norm(s).split()
    if not parts:return False
    # A recognisable greeting plus a plausible name can get Turbo verification.
    if parts[0] in GREETINGS and len(parts)>1:
        return any(4<=len(n)<=10 and min(distance(n,x) for x in ('murloc','mureloc','merloc'))<=2 for n in (parts[1],''.join(parts[1:3])))
    return False
def split_computer_wake(text):
    m=re.match(r"^\s*bonjour[\s,.-]+(?:l[’']\s*)?ordinateur\b[\s,.:;!?-]*",text,re.I)
    return (m is not None,text[m.end():].strip() if m else text.strip())
def find_computer_wake(text):
    """Locate a complete explicit wake phrase; never submit the preceding words."""
    m=re.search(r"\bbonjour[\s,.-]+(?:l[’']\s*)?ordinateur\b[\s,.:;!?-]*",text,re.I)
    return (m is not None,text[m.end():].strip() if m else '')
def stop_match(text):
    return bool(re.search(r"\bstop[\s,.-]+(?:l[’']\s*)?ordinateur\b",text,re.I))
def has_end(s):
    return bool(END_RAW.search(s))
def strip_end(s):
    return END_RAW.sub('',s).rstrip(' ,.!?:;-') if END_RAW.search(s) else s.strip()

EFFORT={'low':'low','bas':'low','faible':'low','medium':'medium','moyen':'medium','normal':None,'par defaut':None,'defaut':None,'high':'high','haut':'high','eleve':'high','xhigh':'xhigh','tres eleve':'xhigh','max':'max','maximum':'max','maximal':'max','max 2':'max','maximum 2':'max','max deux':'max'}
def quota_request(s):
    n=norm(s)
    words=set(n.split())
    requested=bool(words & {'quota','quotas','usage'}) and (
        n in ('quota','quotas','usage') or n.startswith(('quel','combien','donne','dis','affiche','montre','verifie','quota','usage','mes quotas','les quotas','j ai combien','il me reste')))
    if not requested:return False,None
    for alias in sorted(ALIASES,key=len,reverse=True):
        if re.search(r'\b'+re.escape(alias)+r'\b',n):return True,ALIASES[alias]
    return True,None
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
