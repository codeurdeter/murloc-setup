from pathlib import Path
import tempfile, time, wave, audioop
from speech import Whisper, BASE, LARGE, synthesize, output_devices
from audio_route import choose_output
from router import norm, WAKE, has_end
import sounddevice as sd
with tempfile.TemporaryDirectory() as d:
    p=Path(d)/'test.wav'
    synthesize("Hey Murloc, explique le fonctionnement de Python, fin Murloc.",p)
    with wave.open(str(p),'rb') as w:
        rate=w.getframerate();raw=w.readframes(w.getnframes())
        assert w.getnchannels()==1 and w.getsampwidth()==2
    print('TTS WAV:',rate,'Hz',len(raw),'bytes',flush=True)
    raw,_=audioop.ratecv(raw,2,1,rate,16000,None)
    for model,threads in [(BASE,4),(LARGE,6)]:
        engine=Whisper(model,threads)
        try:
            t=time.monotonic();engine.start();print("Load",model.name,round(time.monotonic()-t,2),"s",flush=True)
            t=time.monotonic();text=engine.transcribe(raw)
            print(model.name,round(time.monotonic()-t,2),'s:',text,flush=True)
            assert 'python' in norm(text),text
            assert WAKE.search(norm(text)) and has_end(text),text
            print('Wake:',bool(WAKE.search(norm(text))),'End:',has_end(text),flush=True)
        finally:engine.close()
    outputs=output_devices()
    for idx,dev in enumerate(sd.query_devices()):
        if dev['max_input_channels'] and 'WASAPI' in sd.query_hostapis(dev['hostapi'])['name']:
            target=choose_output(dev['name'],outputs)
            print('PAIR',dev['name'],'->',outputs.get(target),flush=True)
            with sd.RawInputStream(device=idx,samplerate=int(dev['default_samplerate']),channels=1,dtype='int16') as stream:
                frames,overflow=stream.read(int(dev['default_samplerate']//10))
                print('Capture OK',len(frames),'bytes; overflow',overflow,flush=True)
            if target is not None:
                out=sd.query_devices(target,'output')
                with sd.OutputStream(device=target,samplerate=int(out['default_samplerate']),channels=min(2,out['max_output_channels']),dtype='float32'):
                    print('Output opens OK (silent)',flush=True)
print('LOCAL SMOKE OK',flush=True)
