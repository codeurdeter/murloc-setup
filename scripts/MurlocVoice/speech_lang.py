"""Local language selection, restricted to the three installed voices."""
import re
from functools import lru_cache

# Grammar words are less ambiguous than technical vocabulary and brand names.
# A sentence full of English loanwords may still have French or Portuguese syntax.
GRAMMAR={
    'fr':set('je tu il elle ils elles nous vous on mon ma mes ton ta tes notre vos les des du au aux une un le la ce cet cette ces est sont était étaient ai as avons avez fait fais faire vais va vont peux peut faut utilise utiliser fonctionne correctement dans avec pour sur chez pas plus très bien que qui quoi dont comment pourquoi ensuite donc voici merci bonjour'.split()),
    'pt':set('eu tu ele ela eles elas nós vocês você meu minha meus minhas teu tua seus nosso os as um uma uns umas este esta estes estas isto isso aquele aqueles são estão está estavam tenho tens tem temos têm pode podes fazer faz funciona corretamente não muito bem para pelo pela pelos pelas com sem numa num neste nesta desse dessa porque como então agora ficheiro ficheiros obrigado obrigada'.split()),
    'en':set('i you he she it we they my your our their his her the an this these those is are was were have has had do does did can could should would will shall must am not with without from into for of on in at by and or but because when where how why what please thanks thank hello'.split()),
}
# Exclude function words shared across the allowed languages from voting.
for lang,words in list(GRAMMAR.items()):
    GRAMMAR[lang]=words-set().union(*(v for k,v in GRAMMAR.items() if k!=lang))

@lru_cache(maxsize=1)
def classifier():
    from langid.langid import LanguageIdentifier,model
    detector=LanguageIdentifier.from_modelstring(model,norm_probs=True)
    detector.set_languages(['fr','en','pt'])
    return detector

def detect_language(text,default='fr'):
    if default not in GRAMMAR:default='fr'
    cleaned=re.sub(r'https?://\S+|\x60[^\x60]+\x60',' ',text)
    words=re.findall(r"[^\W\d_]+",cleaned.lower(),re.UNICODE)
    if not words:return default
    if len(words)<3:
        simple=' '.join(words)
        if simple in ('thank you','thanks','hello','good morning','goodbye','yes'):return 'en'
        if simple in ('obrigado','obrigada','bom dia','boa tarde','boa noite','olá','até logo'):return 'pt'
        if simple in ('bonjour','merci','salut','bonne nuit','au revoir'):return 'fr'
        return default
    # A decisive grammar signal trumps borrowed vocabulary. An opening
    # language signal is weaker, but resolves mixed phrases with a clear
    # sentence frame. Avoid flipping a voice solely for one foreign word.
    scores={lang:sum(w in vocab for w in words) for lang,vocab in GRAMMAR.items()}
    ranked=sorted(scores,key=scores.get,reverse=True)
    best,second=ranked[:2]
    if scores[best]>=2 and scores[best]>=scores[second]+2:return best
    if scores[best]>=2 and scores[best]>scores[second] and any(w in GRAMMAR[best] for w in words[:2]):return best
    if scores[default]>=2 and scores[default]>=scores[best]-1:return default
    try:
        lang,confidence=classifier().classify(' '.join(words))
        return lang if confidence>=.82 else default
    except Exception:return default

def speech_segments(text,default='fr'):
    """Keep contiguous same-language sentences together; don't switch voice for single loanwords."""
    lang=detect_language(text,default)
    result=[]
    for part in re.split(r'(?<=[.!?…])\s+|\n+',text.strip()):
        part=part.strip()
        if not part:continue
        chosen=detect_language(part,lang)
        if result and result[-1][0]==chosen:
            result[-1]=(chosen,result[-1][1]+' '+part)
        else:result.append((chosen,part))
        lang=chosen
    return result
