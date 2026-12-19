from pathlib import Path
import time, wave, tempfile, audioop
import numpy as np
import sherpa_onnx as sh
from speech import warm_voice
root=next(Path('models').glob('sherpa-onnx-nemotron-3.5*'))
def load(threads=4):
    return sh.OnlineRecognizer.from_transducer(tokens=str(root/'tokens.txt'),encoder=str(root/'encoder.int8.onnx'),decoder=str(root/'decoder.int8.onnx'),joiner=str(root/'joiner.int8.onnx'),num_threads=threads,feature_dim=128,provider='cpu',decoding_method='greedy_search')
def synth(phrase,lang):
    with tempfile.TemporaryDirectory() as d:
        path=Path(d)/'a.wav'
        with wave.open(str(path),'wb') as w:warm_voice(lang).synthesize_wav(phrase,w)
        with wave.open(str(path),'rb') as w:
            rate=w.getframerate();raw=w.readframes(w.getnframes())
        raw,_=audioop.ratecv(raw,2,1,rate,16000,None)
        return np.frombuffer(raw,dtype=np.int16).astype(np.float32)/32768.
if __name__=='__main__':
    samples=[(lang,synth(text,lang)) for lang,text in [('fr','Bonjour ordinateur, explique le fonctionnement de Python.'),('en','Please tell me how Python works on my computer.'),('pt','Explica como funciona o Python no meu computador.')]]
    start=time.monotonic();rec=load();print('Load seconds',round(time.monotonic()-start,2),flush=True)
    for lang,pcm in samples:
        stream=rec.create_stream();stream.set_option('language',{'fr':'fr-FR','en':'en-US','pt':'pt-PT'}[lang]);start=time.monotonic()
        for i in range(0,len(pcm),1600):
            stream.accept_waveform(16000,pcm[i:i+1600])
            while rec.is_ready(stream):rec.decode_stream(stream)
        before=time.monotonic()
        stream.accept_waveform(16000,np.zeros(16000,dtype=np.float32));stream.input_finished()
        while rec.is_ready(stream):rec.decode_stream(stream)
        print(lang,'audio',round(len(pcm)/16000,2),'compute',round(time.monotonic()-start,2),'flush',round(time.monotonic()-before,2),'text',rec.get_result(stream),flush=True)
