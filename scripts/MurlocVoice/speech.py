from pathlib import Path
import audioop, atexit, io, queue, socket, subprocess, tempfile, time, wave, threading
import requests, sounddevice as sd
import json, numpy as np, logging
from audio_route import choose_output
ROOT=Path(__file__).resolve().parent
WAKE_DIAG=ROOT/'wake-debug.tmp'
WAKE_DIAG_FLAG=ROOT/'wake-debug-until.tmp'
def wake_debug(text,raw):
    # Explicit, temporary troubleshooting only: no audio and no full prompt.
    try:
        until=float(WAKE_DIAG_FLAG.read_text(encoding='ascii'))
        if time.time()>until:
            WAKE_DIAG_FLAG.unlink(missing_ok=True);WAKE_DIAG.unlink(missing_ok=True);return
        from router import norm
        prefix=' '.join(norm(text).split()[:3])
        with WAKE_DIAG.open('a',encoding='utf-8') as f:f.write(f'{time.strftime("%H:%M:%S")} rms={audioop.rms(raw,2)} prefix={prefix!r}\n')
    except (OSError,ValueError):pass
MODELS=ROOT/'models'
BASE=MODELS/'ggml-base-q5_1.bin'
LARGE=MODELS/'ggml-large-v3-turbo-q5_0.bin'
FULL=MODELS/'ggml-large-v3-q5_0.bin'
VOICE=MODELS/'fr_FR-siwis-medium.onnx'
FLAGS=0x08000000
class Whisper:
    def __init__(self,model,threads):
        self.model=model;self.threads=threads;self.proc=None;self.port=None;self.lock=threading.RLock()
    def close(self):
        if self.proc and self.proc.poll() is None:self.proc.terminate()
    def start(self):
        with self.lock:self._start()
    def _start(self):
        if self.proc and self.proc.poll() is None:return
        exe=next(iter((ROOT/'whisper').rglob('whisper-server.exe')),None)
        if not exe:raise RuntimeError('whisper-server.exe absent')
        with socket.socket() as s:s.bind(('127.0.0.1',0));self.port=s.getsockname()[1]
        self.proc=subprocess.Popen([str(exe),'-m',str(self.model),'-t',str(self.threads),'-l','fr','--host','127.0.0.1','--port',str(self.port),'-ng'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=FLAGS | subprocess.ABOVE_NORMAL_PRIORITY_CLASS)
        atexit.register(self.close)
        for _ in range(360):
            if self.proc.poll() is not None:raise RuntimeError('Démarrage Whisper échoué')
            try:
                with socket.create_connection(('127.0.0.1',self.port),timeout=.3):return
            except OSError:time.sleep(.25)
        self.close()
        raise RuntimeError('Whisper non prêt')
    def transcribe(self,raw):
        self.start();t=time.monotonic();buf=io.BytesIO()
        with wave.open(buf,'wb') as w:w.setparams((1,2,16000,0,'NONE','not compressed'));w.writeframes(raw)
        # Whisper's default encoder context covers 30 seconds; shrink to the
        # actual clip plus a 2-second safety margin, capped at model capacity.
        ctx=min(1500,max(256,((len(raw)//640+100+31)//32)*32))
        session=requests.Session();session.trust_env=False
        try:r=session.post(f'http://127.0.0.1:{self.port}/inference',files={'file':('audio.wav',buf.getvalue(),'audio/wav')},data={'language':'fr','response_format':'json','temperature':'0.0','audio_ctx':str(ctx),'best_of':'1'},timeout=180)
        finally:session.close()
        r.raise_for_status();text=r.json()['text'].strip()
        logging.info('STT %s audio %.2fs traitement %.2fs',self.model.name,len(raw)/32000,time.monotonic()-t)
        return text
def output_devices():
    apis=sd.query_hostapis()
    return {i:d['name'] for i,d in enumerate(sd.query_devices()) if d['max_output_channels']>0 and 'WASAPI' in apis[d['hostapi']]['name']}

def warm_voice():
    from piper_tts import PiperVoice
    if not hasattr(synthesize,"voice"):synthesize.voice=PiperVoice.load(str(VOICE))
    return synthesize.voice

def synthesize(text,path):
    try:
        if not VOICE.exists():raise FileNotFoundError(VOICE)
        with wave.open(str(path),'wb') as w:warm_voice().synthesize_wav(text,w)
    except Exception:
        import pythoncom,win32com.client
        pythoncom.CoInitialize()
        try:
            stream=win32com.client.Dispatch('SAPI.SpFileStream')
            stream.Open(str(path),3,False)
            try:
                voice=win32com.client.Dispatch('SAPI.SpVoice')
                voice.AudioOutputStream=stream;voice.Speak(text)
            finally:stream.Close()
        finally:pythoncom.CoUninitialize()

def speak(text,source=None,volume=75):
    if not text.strip() or volume==0:return
    outputs=output_devices()
    overrides={}
    config=ROOT/'audio-routes.json'
    if config.exists():overrides=json.loads(config.read_text(encoding='utf-8'))
    device=choose_output(source,outputs,overrides)
    if source and device is None:
        raise RuntimeError('Pas de sortie audio associée à '+source+' ; réponse affichée uniquement.')
    if device is None:device=sd.default.device[1]
    info=sd.query_devices(device,'output')
    target=int(info['default_samplerate'])
    channels=min(2,info['max_output_channels'])
    def play(raw,rate,src_channels,out):
        if rate!=target:raw,_=audioop.ratecv(raw,2,src_channels,rate,target,None)
        data=np.frombuffer(raw,dtype='<i2').reshape(-1,src_channels).astype(np.float32)/32768
        data*=volume/100
        if src_channels==1 and channels==2:data=np.repeat(data,2,axis=1)
        elif src_channels==2 and channels==1:data=data.mean(axis=1,keepdims=True)
        out.write(data)
    # Piper yields one sentence at a time; playback starts without waiting for
    # a full reply WAV. Fall back only if no speech has yet been played.
    played=False;t=time.monotonic()
    try:
        voice=warm_voice()
        with sd.OutputStream(device=device,samplerate=target,channels=channels,dtype='float32') as out:
            for chunk in voice.synthesize(text[:3500]):
                if not played:logging.info('TTS premier audio %.2fs',time.monotonic()-t)
                played=True
                play(chunk.audio_int16_bytes,chunk.sample_rate,chunk.sample_channels,out)
        return
    except Exception:
        if played:raise
    with tempfile.TemporaryDirectory() as d:
        path=Path(d)/'reply.wav';synthesize(text[:3500],path)
        with wave.open(str(path),'rb') as w:
            rate=w.getframerate();src_channels=w.getnchannels();width=w.getsampwidth();raw=w.readframes(w.getnframes())
        if width!=2:raw=audioop.lin2lin(raw,width,2)
        with sd.OutputStream(device=device,samplerate=target,channels=channels,dtype='float32') as out:
            play(raw,rate,src_channels,out)

def listen(app):
    """Continuous RAM capture, independent of the slower recognition worker."""
    from router import strip_wake,wake_match
    from collections import deque
    large=Whisper(FULL if FULL.exists() else LARGE,6)
    events=queue.Queue(maxsize=1200)
    segments=queue.Queue(maxsize=16)
    streams={};states={};rings={};names={}
    # 600 s per microphone, rolling RAM only. Audio during TTS/remote requests
    # stays in the rolling buffer but is never scheduled for recognition.
    def endpoints():
        apis=sd.query_hostapis()
        return {i:d for i,d in enumerate(sd.query_devices()) if d['max_input_channels']>0 and 'WASAPI' in apis[d['hostapi']]['name'] and 'stereo mix' not in d['name'].lower()}
    def open_stream(i,d):
        rate=int(d['default_samplerate']);key=(d['name'],rate);ring=rings.setdefault(key,deque(maxlen=6000))
        names[i]=d['name']
        def cb(data,frames,t,status):
            if not app.on:
                ring.clear();return
            stamp=time.monotonic();raw=bytes(data)
            ring.append((stamp,raw))
            while ring and stamp-ring[0][0]>600:ring.popleft()
            if not app.speaking and not app.busy:
                try:events.put_nowait((i,raw,rate,stamp,d['name']))
                except queue.Full:pass
        stream=sd.RawInputStream(device=i,samplerate=rate,channels=1,dtype='int16',blocksize=max(1,rate//10),callback=cb)
        stream.start();return stream
    def close_all():
        for stream in streams.values():
            try:stream.close()
            except Exception:pass
    def newstate():
        return dict(chunks=[],pre=[],silence=0,floor=100,peak=0,resample=None,start=0)
    def refresh():
        close_all();streams.clear();states.clear();names.clear()
        while not events.empty():
            try:events.get_nowait()
            except queue.Empty:break
        if hasattr(sd,'_terminate') and hasattr(sd,'_initialize'):
            sd._terminate();sd._initialize()
        for i,d in endpoints().items():
            try:streams[i]=open_stream(i,d);states[i]=newstate()
            except Exception as e:app.events.put(('error','Micro '+d['name']+' : '+str(e)))
        app.events.put(('ready','Micros actifs : '+', '.join(names.values()) if streams else 'Aucun micro WASAPI disponible'))
    def recognize():
        owner=None;local_awake=0;last_end=0;full_failed=False
        while not app.closed:
            try:batch=segments.get(timeout=.2)
            except queue.Empty:continue
            if not app.on or app.busy or app.speaking:continue
            for start,end,i,score,raw,name in batch:
                if app.closed or not app.on or app.busy or app.speaking:break
                if time.monotonic()-end>60:continue
                if not app.awake and time.monotonic()>local_awake:owner=None
                active=owner==name and (time.monotonic()<app.awake or time.monotonic()<local_awake)
                # A second microphone can capture the same utterance.
                if active and end<=last_end+.25:continue
                if owner is not None and time.monotonic()<local_awake and owner!=name:continue
                try:
                    large.processing=True
                    try:
                        if FULL.exists() and large.model!=FULL and not full_failed:
                            with large.lock:
                                large.close()
                                if large.proc:large.proc.wait(timeout=10)
                                large.proc=None;large.model=FULL
                                try:large.start();logging.info('Whisper Large V3 complet actif')
                                except Exception:
                                    full_failed=True;large.close();large.proc=None;large.model=LARGE
                                    logging.warning('Large V3 indisponible : retour Turbo')
                        text=large.transcribe(raw)
                    finally:large.processing=False
                    if not app.on or app.busy or app.speaking:break
                    if not active:
                        wake_debug(text,raw)
                        if wake_match(text) is None:
                            logging.info('Wake: non reconnu par Whisper')
                            continue
                        text=strip_wake(text)
                        while text and wake_match(text) is not None:text=strip_wake(text)
                        logging.info('Wake: reconnu Whisper, demande=%s',bool(text))
                        owner=name;local_awake=time.monotonic()+60
                        app.events.put(('wake',name))
                    elif wake_match(text) is not None:
                        text=strip_wake(text)
                    last_end=end
                    if text:
                        logging.info('Demande reconnue, remise à l application')
                        app.events.put(('heard',text))
                        # Give the UI time to set busy or enter dictation.
                        time.sleep(.15)
                        if app.busy or not app.awake:owner=None;local_awake=0
                    break
                except Exception as e:app.events.put(('error',str(e)))
    def submit(batch):
        # Keep the more recent audio if processing falls behind.
        if segments.full():
            try:segments.get_nowait()
            except queue.Empty:pass
            logging.info('File audio saturée : ancien segment écarté')
        try:segments.put_nowait(sorted(batch,key=lambda x:x[3],reverse=True))
        except queue.Full:pass
    try:
        refresh();last_scan=time.monotonic();candidates=[]
        threading.Thread(target=recognize,daemon=True).start()
        def warm():
            try:large.start()
            except Exception:app.events.put(('error','Préchargement Turbo échoué ; nouvel essai à la demande.'))
        threading.Thread(target=warm,daemon=True).start()
        while not app.closed:
            now=time.monotonic()
            if not app.on:
                for ring in rings.values():ring.clear()
            if WAKE_DIAG_FLAG.exists():
                try:
                    if time.time()>float(WAKE_DIAG_FLAG.read_text(encoding='ascii')):
                        WAKE_DIAG_FLAG.unlink(missing_ok=True);WAKE_DIAG.unlink(missing_ok=True)
                except (OSError,ValueError):pass
            if now-last_scan>45 and not candidates and segments.empty() and not any(x['chunks'] for x in states.values()) and not app.busy and not app.speaking and not app.awake and not getattr(large,'processing',False):
                refresh();last_scan=now
            try:i,data,rate,t,name=events.get(timeout=.1)
            except queue.Empty:i=None
            if not app.on or app.speaking or app.busy:
                for x in states.values():x['chunks']=[];x['pre']=[];x['silence']=0
                candidates.clear()
                while not events.empty():
                    try:events.get_nowait()
                    except queue.Empty:break
                while not segments.empty():
                    try:segments.get_nowait()
                    except queue.Empty:break
                continue
            if i is not None and i in states:
                x=states[i]
                if rate!=16000:data,x['resample']=audioop.ratecv(data,2,1,rate,16000,x['resample'])
                rms=audioop.rms(data,2);loud=rms>max(100,x['floor']*2.0)
                if not x['chunks'] and not loud:
                    x['floor']=.98*x['floor']+.02*rms;x['pre']=(x['pre']+[data])[-10:]
                else:
                    if not x['chunks']:x['chunks']=x['pre'][:];x['pre']=[];x['peak']=0;x['start']=t-len(x['chunks'])*.1
                    x['chunks'].append(data);x['peak']=max(x['peak'],rms/max(1,x['floor']))
                    x['silence']=0 if loud else x['silence']+1
                    if x['silence']>=8 or len(x['chunks'])>=450:
                        raw=b''.join(x['chunks']);x['chunks']=[];x['silence']=0
                        if len(raw)>=14000:candidates.append((x['start'],t,i,x['peak'],raw,name))
            if candidates and now-candidates[0][1]>=.15:
                batch=candidates;candidates=[];submit(batch)
    except Exception as e:app.events.put(('error','Micro : '+str(e)))
    finally:
        close_all();large.close()
