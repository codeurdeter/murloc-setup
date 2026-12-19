from speech import Whisper,FULL,synthesize
from pathlib import Path
import tempfile,wave,audioop,io,time,requests
from router import norm
def recognize(engine,raw,padding):
    buf=io.BytesIO()
    with wave.open(buf,'wb') as w:
        w.setparams((1,2,16000,0,'NONE','not compressed'));w.writeframes(raw)
    ctx=min(1500,max(128,((len(raw)//640+padding+31)//32)*32))
    with requests.Session() as s:
        s.trust_env=False;t=time.monotonic()
        r=s.post(f'http://127.0.0.1:{engine.port}/inference',files={'file':('audio.wav',buf.getvalue(),'audio/wav')},data={'language':'fr','response_format':'json','temperature':'0.0','audio_ctx':str(ctx),'best_of':'1'},timeout=90)
        r.raise_for_status()
        return r.json()['text'].strip(),round(time.monotonic()-t,2),ctx
with tempfile.TemporaryDirectory() as d:
    clips=[]
    for phrase in ("Quelle heure est-il ?", "Bonjour ordinateur, explique le fonctionnement de Python.", "Peux-tu ouvrir le dossier de mon projet et me dire combien de fichiers il contient ?"):
        path=Path(d)/'sample.wav';synthesize(phrase,path)
        with wave.open(str(path),'rb') as w:
            rate=w.getframerate();raw=w.readframes(w.getnframes())
        raw,_=audioop.ratecv(raw,2,1,rate,16000,None)
        clips.append(raw)
    engine=Whisper(FULL,8)
    try:
        engine.start()
        for i,raw in enumerate(clips):
            for pad in ([64,16] if i%2==0 else [16,64]):
                text,elapsed,ctx=recognize(engine,raw,pad)
                print(f'clip={i} audio={len(raw)/32000:.2f} pad={pad} ctx={ctx} elapsed={elapsed} text={text}',flush=True)
    finally:engine.close()
