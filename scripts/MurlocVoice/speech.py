from pathlib import Path
import audioop, atexit, io, queue, socket, subprocess, tempfile, time, wave, threading
import requests, sounddevice as sd
import json, numpy as np, logging
import webrtcvad
from audio_route import choose_output
from speech_lang import detect_language,speech_segments
from echo_cancel import REFERENCE,MicEcho,enabled as echo_enabled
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
VOICE=MODELS/'fr_FR-tom-medium.onnx'
FLAGS=0x08000000
class Whisper:
    def __init__(self,model,threads):
        self.model=model;self.language='fr';self.threads=threads;self.proc=None;self.port=None;self.lock=threading.RLock()
    def close(self):
        if self.proc and self.proc.poll() is None:self.proc.terminate()
    def start(self):
        with self.lock:self._start()
    def _start(self):
        if self.proc and self.proc.poll() is None:return
        exe=next(iter((ROOT/'whisper').rglob('whisper-server.exe')),None)
        if not exe:raise RuntimeError('whisper-server.exe absent')
        with socket.socket() as s:s.bind(('127.0.0.1',0));self.port=s.getsockname()[1]
        self.proc=subprocess.Popen([str(exe),'-m',str(self.model),'-t',str(self.threads),'-l',self.language,'--host','127.0.0.1','--port',str(self.port),'-ng'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=FLAGS | subprocess.ABOVE_NORMAL_PRIORITY_CLASS)
        atexit.register(self.close)
        for _ in range(360):
            if self.proc.poll() is not None:raise RuntimeError('Démarrage Whisper échoué')
            try:
                with socket.create_connection(('127.0.0.1',self.port),timeout=.3):return
            except OSError:time.sleep(.25)
        self.close()
        raise RuntimeError('Whisper non prêt')
    def transcribe(self,raw,language=None,return_language=False):
        self.start();t=time.monotonic();buf=io.BytesIO()
        language=language or self.language
        with wave.open(buf,'wb') as w:w.setparams((1,2,16000,0,'NONE','not compressed'));w.writeframes(raw)
        # Whisper's default encoder context covers 30 seconds; shrink to the
        # actual clip plus a 2-second safety margin, capped at model capacity.
        ctx=min(1500,max(128,((len(raw)//640+64+31)//32)*32))
        session=requests.Session();session.trust_env=False
        try:r=session.post(f'http://127.0.0.1:{self.port}/inference',files={'file':('audio.wav',buf.getvalue(),'audio/wav')},data={'language':language,'response_format':'verbose_json' if return_language else 'json','temperature':'0.0','audio_ctx':str(ctx),'best_of':'1'},timeout=180)
        finally:session.close()
        r.raise_for_status();result=r.json();text=result['text'].strip()
        logging.info('STT %s audio %.2fs traitement %.2fs',self.model.name,len(raw)/32000,time.monotonic()-t)
        if return_language:return text,result.get('language','')
        return text

def transcription_language(value):
    return {'fr':'fr','french':'fr','en':'en','english':'en','pt':'pt','portuguese':'pt'}.get(str(value).strip().lower(),'fr')

def output_devices():
    apis=sd.query_hostapis()
    return {i:d['name'] for i,d in enumerate(sd.query_devices()) if d['max_output_channels']>0 and 'WASAPI' in apis[d['hostapi']]['name']}

VOICE_MODELS={'fr':VOICE,'en':MODELS/'en_US-ryan-medium.onnx','pt':MODELS/'pt_PT-tugao-medium.onnx'}
def warm_voice(language='fr'):
    from piper_tts import PiperVoice
    language=language if language in VOICE_MODELS else 'fr'
    path=VOICE_MODELS[language]
    if not path.is_file() or not Path(str(path)+'.json').is_file():path=VOICE
    # Keep one neural voice cached. Switching language replaces the cache,
    # and shutting down the audio worker releases all its allocations.
    if getattr(synthesize,'voice_path',None)!=path:
        synthesize.voice=PiperVoice.load(str(path))
        synthesize.voice_path=path
        logging.info('Voix Piper : %s',path.name)
    return synthesize.voice

def synthesize(text,path,language=None):
    try:
        lang=language or detect_language(text)
        with wave.open(str(path),'wb') as w:warm_voice(lang).synthesize_wav(text,w)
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

def speak(text,source=None,volume=75,stop=None,language=None):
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
    REFERENCE.begin()
    def play(raw,rate,src_channels,out):
        if rate!=target:raw,_=audioop.ratecv(raw,2,src_channels,rate,target,None)
        data=np.frombuffer(raw,dtype='<i2').reshape(-1,src_channels).astype(np.float32)/32768
        data*=volume/100
        if src_channels==1 and channels==2:data=np.repeat(data,2,axis=1)
        elif src_channels==2 and channels==1:data=data.mean(axis=1,keepdims=True)
        for pos in range(0,len(data),max(1,target//20)):
            if stop is not None and stop.is_set():out.abort();REFERENCE.end();return
            block=data[pos:pos+max(1,target//20)]
            REFERENCE.put(block,target,time.monotonic()+float(out.latency))
            out.write(block)
    # Piper yields one sentence at a time; playback starts without waiting for
    # a full reply WAV. Fall back only if no speech has yet been played.
    played=False;t=time.monotonic()
    language=language or detect_language(text)
    try:
        with sd.OutputStream(device=device,samplerate=target,channels=channels,dtype='float32') as out:
            for lang,part in speech_segments(text[:3500],language):
                if stop is not None and stop.is_set():out.abort();REFERENCE.end();return
                voice=warm_voice(lang)
                for chunk in voice.synthesize(part):
                    if stop is not None and stop.is_set():out.abort();REFERENCE.end();return
                    if not played:logging.info('TTS premier audio %.2fs (%s)',time.monotonic()-t,lang)
                    played=True
                    play(chunk.audio_int16_bytes,chunk.sample_rate,chunk.sample_channels,out)
        return
    except Exception:
        if stop is not None and stop.is_set():return
        if played:raise
    with tempfile.TemporaryDirectory() as d:
        path=Path(d)/'reply.wav';synthesize(text[:3500],path,language)
        with wave.open(str(path),'rb') as w:
            rate=w.getframerate();src_channels=w.getnchannels();width=w.getsampwidth();raw=w.readframes(w.getnframes())
        if width!=2:raw=audioop.lin2lin(raw,width,2)
        with sd.OutputStream(device=device,samplerate=target,channels=channels,dtype='float32') as out:
            play(raw,rate,src_channels,out)

def speech_block(vad,raw):
    """Classify speech, not simply acoustic energy (16 kHz, 20 ms frames)."""
    frames=[raw[i:i+640] for i in range(0,len(raw)-639,640)]
    return bool(frames) and sum(vad.is_speech(frame,16000) for frame in frames)>=max(1,(len(frames)+2)//3)

def join_overlapping_text(prefix,tail):
    """Join only when a reliable shared word sequence identifies the boundary."""
    import re
    from router import norm
    a=list(re.finditer(r"[^\W_]+",prefix))
    b=list(re.finditer(r"[^\W_]+",tail))
    aw=[norm(m.group()) for m in a];bw=[norm(m.group()) for m in b]
    matches=[]
    for size in range(min(7,len(a),len(b)),1,-1):
        for trailing in range(min(2,len(a)-size)+1):
            start=len(a)-trailing-size
            for offset in range(min(3,len(b)-size)+1):
                if aw[start:start+size]==bw[offset:offset+size]:
                    matches.append((size,start,offset))
        if matches:break
    if len(matches)!=1:return None
    size,start,offset=matches[0]
    # Replace the uncertain end of the first window with the second window.
    head=prefix[:a[start].start()].rstrip()
    return ' '.join(x for x in (head,tail[b[offset].start():].strip()) if x)

def progressive_ready(total,spoken,previous,rate,quiet):
    """Byte counts at 16 kHz PCM16; rate is measured compute/audio ratio."""
    if previous==0:
        return total>=64000 and spoken>=1.2
    # When the worker finishes, process newly accumulated speech rather
    # than flooding the queue. Slow encoders get larger windows.
    target=max(2.0,min(6.0,1.5*max(1.0,rate)))
    if quiet>=2:target=max(1.2,target*.6)
    return total-previous>=int(32000*target)

def merge_progressive(previous_raw,previous_text,raw,decode,natural=False):
    """Reuse a full known prefix or a verified overlap, never drop audio."""
    if not previous_text or not raw.startswith(previous_raw):
        return decode(raw)
    if raw==previous_raw:return previous_text
    if natural:
        return ' '.join(x for x in (previous_text,decode(raw[len(previous_raw):])) if x)
    tail=decode(raw[max(0,len(previous_raw)-64000):])
    merged=join_overlapping_text(previous_text,tail)
    if merged is None:
        logging.info('Recouvrement incertain : transcription intégrale')
        return decode(raw)
    return merged

def recover_followup(blocks):
    """Keep the first new utterance received during wake-only transcription."""
    blocks=list(blocks)
    start=next((i for i,(_,voice) in enumerate(blocks) if voice),None)
    if start is None:return [],0
    kept=blocks[max(0,start-3):]
    quiet=0
    for _,voice in reversed(kept):
        if voice:break
        quiet+=1
    if quiet>7:kept=kept[:len(kept)-(quiet-7)];quiet=7
    return [pcm for pcm,_ in kept],quiet

def recognized_request(text,first):
    """Distinguish a confirmed wake-only utterance from failed recognition."""
    from router import find_computer_wake,split_computer_wake,norm
    text=text.strip()
    if first=='fallback':
        found,text=find_computer_wake(text)
        if not found:return '', 'unconfirmed'
    else:
        found=False
    while True:
        matched,rest=split_computer_wake(text)
        if not matched:break
        found=True;text=rest
    if norm(text) in ('bonjour','ordinateur','bonjour ordinateur','bonjour l ordinateur','ordinnateur','nateur','teur'):
        text=''
    if text.strip():return text,'request'
    return '', 'wake_only' if found else 'empty'

def listening_mics(names,last_frames,now,enabled=True):
    """Report only microphones which have delivered recent capture blocks."""
    if not enabled:return ()
    return tuple(name for idx,name in names.items()
                 if idx in last_frames and 0<=now-last_frames[idx]<=2.0)

def listen(app):
    """Continuous RAM capture, independent of the slower recognition worker."""
    from router import split_computer_wake,find_computer_wake,norm,stop_match
    from collections import deque
    from kws import WakeSpotter
    spotter=WakeSpotter()
    aec_enabled=echo_enabled()
    vosk_model=None
    def load_vosk():
        nonlocal vosk_model
        model_path=MODELS/'vosk-model-small-fr-0.22'
        try:
            if not (model_path/'am'/'final.mdl').is_file():return
            from vosk import Model,SetLogLevel
            SetLogLevel(-1);vosk_model=Model(str(model_path))
            logging.info('Détecteur Vosk français prêt')
        except Exception:logging.exception('Vosk non disponible')
    def vosk_stream():
        if vosk_model is None:return None
        from vosk import KaldiRecognizer
        rec=KaldiRecognizer(vosk_model,16000,json.dumps(['bonjour ordinateur','bonjour l ordinateur','stop ordinateur','stop l ordinateur','[unk]'],ensure_ascii=False))
        rec.SetWords(True);rec.SetPartialWords(True)
        return rec

    owner=None;deadline=0;generation=0;blocked=False;pending=None;empty_count=0
    completed=queue.Queue();seen_stop=app.stop_serial
    progressive_rate=2.0;partial_inflight=False
    streaming=getattr(app,'stt_engine','whisper')=='nemotron'
    if streaming:
        from nemotron_stt import Nemotron
        large=Nemotron(MODELS,threads=4)
    else:large=Whisper(FULL,8)
    base=Whisper(BASE,2)
    logging.info('Moteur de transcription sélectionné : %s','Nemotron' if streaming else 'Whisper Large V3')
    fallback_jobs=queue.Queue(maxsize=1);fallback_hits=queue.Queue(maxsize=4)
    events=queue.Queue(maxsize=1200)
    segments=queue.Queue(maxsize=16)
    streams={};states={};rings={};names={};last_frames={}
    published=None;last_publish=0
    # 600 s per microphone, rolling RAM only. Both keyword detectors
    # receive every available microphone even during remote requests and TTS.
    def endpoints():
        apis=sd.query_hostapis()
        return {i:d for i,d in enumerate(sd.query_devices()) if d['max_input_channels']>0 and 'WASAPI' in apis[d['hostapi']]['name'] and 'stereo mix' not in d['name'].lower()}
    def open_stream(i,d):
        rate=int(d['default_samplerate']);key=(d['name'],rate);ring=rings.setdefault(key,deque(maxlen=6000))
        def cb(data,frames,t,status):
            if not app.on:
                ring.clear();return
            stamp=time.monotonic();last_frames[i]=stamp;raw=bytes(data)
            adc_start=stamp-max(0,min(.5,float(t.currentTime-t.inputBufferAdcTime))) if t.inputBufferAdcTime else stamp-len(raw)/2/rate
            ring.append((stamp,raw))
            while ring and stamp-ring[0][0]>600:ring.popleft()
            if app.on:
                try:events.put_nowait((i,raw,rate,stamp,d['name'],adc_start))
                except queue.Full:pass
        stream=sd.RawInputStream(device=i,samplerate=rate,channels=1,dtype='int16',blocksize=max(1,rate//10),callback=cb)
        try:stream.start()
        except Exception:
            stream.close();raise
        names[i]=d['name'];return stream
    def close_all():
        for stream in streams.values():
            try:stream.close()
            except Exception:pass
    def newstate():
        return dict(stream=spotter.stream(),origin=None,history=deque(maxlen=90),chunks=[],silence=0,floor=100,resample=None,first=False,cut=0,vad=webrtcvad.Vad(3),quiet=0,last_probe=0,voice_blocks=deque(maxlen=32),levels=deque(maxlen=100),vosk=None,vosk_prev='',vosk_count=0,vosk_origin=None,echo=MicEcho(REFERENCE),progressive=False,tail_voice=False,prefix_blocks=0,prefix_bytes=0,overlap=False,spoken=0.0,deferred_audio=deque(maxlen=300))
    def refresh():
        close_all();streams.clear();states.clear();names.clear();last_frames.clear()
        while not events.empty():
            try:events.get_nowait()
            except queue.Empty:break
        if hasattr(sd,'_terminate') and hasattr(sd,'_initialize'):
            sd._terminate();sd._initialize()
        for i,d in endpoints().items():
            try:streams[i]=open_stream(i,d);states[i]=newstate()
            except Exception as e:app.events.put(('error','Micro '+d['name']+' : '+str(e)))
        app.events.put(('ready','Micros actifs : '+', '.join(names.values()) if streams else 'Aucun micro WASAPI disponible'))
    def rearm(keep_detectors=False):
        nonlocal owner,deadline,generation,pending,partial_inflight,empty_count
        owner=None;deadline=0;generation+=1;pending=None;partial_inflight=False;empty_count=0
        for i,x in list(states.items()):
            if keep_detectors:
                x.update(chunks=[],silence=0,first=False,cut=0,progressive=False,tail_voice=False,prefix_blocks=0,prefix_bytes=0,overlap=False,spoken=0.0,deferred_audio=deque(maxlen=300))
                x['history'].clear();x['voice_blocks'].clear()
            else:states[i]=newstate()
        while not segments.empty():
            try:segments.get_nowait()
            except queue.Empty:break
    def fallback():
        try:base.start()
        except Exception:logging.exception('Détecteur de secours indisponible');return
        while not app.closed:
            try:gen,name,start,end,raw=fallback_jobs.get(timeout=.2)
            except queue.Empty:continue
            if gen!=generation or owner is not None or not app.on or app.busy or app.speaking:continue
            try:
                text=base.transcribe(raw)
                found,_=find_computer_wake(text)
                if found and gen==generation and owner is None:
                    try:fallback_hits.put_nowait((gen,name,start,end))
                    except queue.Full:pass
            except Exception:logging.exception('Détecteur de secours')
    def recognize():
        nonlocal progressive_rate,partial_inflight
        prefix=None
        while not app.closed:
            try:gen,name,raw,first,cut,final,overlap=segments.get(timeout=.2)
            except queue.Empty:continue
            if gen!=generation or seen_stop!=app.stop_serial or not app.on or (app.busy or app.speaking):continue
            try:
                if final:app.events.put(('audio_phase','transcribe'))
                large.processing=True
                try:
                    if streaming:
                        text=large.decode(gen,raw,final)
                        if not final:continue
                    else:
                        # Never run expensive language detection on Large V3.
                        # Base is already warm for wake detection. Use its language
                        # metadata only, not its less accurate transcript.
                        language='fr'
                        try:
                            sample=raw[cut:] if cut>0 and len(raw)-cut>=32000 else raw
                            _,detected=base.transcribe(sample[:160000],language='auto',return_language=True)
                            language=transcription_language(detected)
                        except Exception:logging.warning('Détection de langue Base indisponible ; français conservé')
                        logging.info('Langue de transcription : %s',language)
                        text=large.transcribe(raw,language=language)
                    text,outcome=recognized_request(text,first)
                    # Nemotron sometimes loses the French wake phrase or emits
                    # no text. Recover with the already-loaded small model,
                    # only for meaningful-length audio. Never send pre-wake
                    # words if neither recognizer confirms a fallback wake.
                    if streaming and outcome in ('empty','unconfirmed') and len(raw)>=38400:
                        logging.info('Nemotron : %s ; secours Whisper Base',outcome)
                        try:
                            recovered=base.transcribe(raw)
                            recovered_text,recovered_outcome=recognized_request(recovered,first)
                            if recovered_outcome in ('request','wake_only'):
                                text,outcome=recovered_text,recovered_outcome
                                logging.info('Secours Base : %s',outcome)
                        except Exception:logging.warning('Secours Base indisponible')
                finally:
                    large.processing=False
                    if not final and gen==generation:partial_inflight=False
                if gen!=generation or seen_stop!=app.stop_serial or not app.on or (app.busy or app.speaking):continue
                if stop_match(text):
                    app.stop_everything();continue
                if text.strip():
                    logging.info('Demande reconnue après KWS')
                    # Wait for the UI to distinguish a local command (model
                    # selection, dictation) from a submitted remote request.
                    ack=threading.Event()
                    app.events.put(('heard',(text,ack)))
                    ack.wait(2)
                    completed.put((gen,app.busy or app.speaking,'request'))
                else:
                    logging.info('Reconnaissance sans demande : %s',outcome)
                    if outcome=='wake_only':app.events.put(('audio_phase','await_request'))
                    elif outcome=='empty':app.events.put(('audio_phase','retry_request'))
                    completed.put((gen,False,outcome))
            except Exception as e:
                if streaming:
                    large.reset()
                    if not final:
                        logging.exception('Nemotron : segment partiel échoué, repli sur la phrase finale')
                        continue
                completed.put((gen,False,'empty'));app.events.put(('error',str(e)))
    def submit(name,raw,first,cut):
        nonlocal pending
        if pending==generation:return
        if segments.full():
            logging.warning('File audio saturée : segment non envoyé');return
        app.events.put(('audio_phase','transcribe'))
        pending=generation
        segments.put_nowait((generation,name,raw,first,cut,True,False))
    try:
        logging.info('KWS Sherpa-ONNX actif : Bonjour ordinateur')
        refresh();last_scan=time.monotonic()
        threading.Thread(target=recognize,daemon=True).start()
        threading.Thread(target=fallback,daemon=True).start()
        threading.Thread(target=load_vosk,daemon=True).start()
        def warm():
            try:
                large.start();app.stt_ready=True
                app.events.put(('ready','Moteur prêt : '+('Nemotron 3.5' if streaming else 'Whisper Large V3')))
            except Exception:
                logging.exception('Préchargement du moteur de transcription échoué')
                app.events.put(('error','Préchargement du moteur de transcription échoué'))
        threading.Thread(target=warm,daemon=True).start()
        while not app.closed:
            now=time.monotonic()
            if now-last_publish>=.5:
                current=listening_mics(names,last_frames,now,app.on)
                if current!=published:
                    logging.info('Micros en écoute effective : %s', ', '.join(current) or 'aucun')
                    published=current
                app.events.put(('listening_mics',current))
                last_publish=now
            while True:
                try:done_gen,was_sent,outcome=completed.get_nowait()
                except queue.Empty:break
                if done_gen==generation and not was_sent:
                    if outcome=='unconfirmed':
                        logging.info('Réveil non confirmé : retour en veille')
                        rearm();app.events.put(('audio_phase','idle'));continue
                    empty_count=empty_count+1 if outcome=='empty' else 0
                    if empty_count>=2:
                        logging.info('Deux segments non reconnus : retour en veille')
                        rearm();app.events.put(('audio_phase','idle'));continue
                    pending=None;deadline=now+(60 if app.dictating or app.selected else (6 if outcome=='empty' else 12))
                    for idx,st in states.items():
                        if names.get(idx)==owner:
                            st['chunks'],st['silence']=recover_followup(st['deferred_audio'])
                            st['deferred_audio'].clear()
                            if st['chunks']:
                                logging.info('Parole pendant transcription récupérée : %.2fs',sum(map(len,st['chunks']))/32000)
                                st['first']=False;st['cut']=0;st['history'].clear()
                                app.events.put(('audio_phase','capture'))

            if not app.on:
                for ring in rings.values():ring.clear()
            if seen_stop!=app.stop_serial:
                seen_stop=app.stop_serial;rearm()
                while not events.empty():
                    try:events.get_nowait()
                    except queue.Empty:break
            occupied=app.busy or app.speaking
            if not app.on:
                if not blocked:rearm();blocked=True
                time.sleep(.05);continue
            if occupied and not blocked:rearm(keep_detectors=True);blocked=True
            elif not occupied and blocked:blocked=False;rearm(keep_detectors=True)
            if owner is not None and pending is None and not getattr(large,'processing',False) and segments.empty() and (now>deadline or (not app.awake and now>deadline-14)):
                rearm();app.events.put(('audio_phase','idle'))
            if now-last_scan>45 and not occupied and owner is None and all(x['quiet']>=10 for x in states.values()) and not getattr(large,'processing',False):
                refresh();last_scan=now
            try:i,data,rate,t,name,adc_start=events.get(timeout=.1)
            except queue.Empty:continue
            if i not in states:continue
            x=states[i]
            if rate!=16000:data,x['resample']=audioop.ratecv(data,2,1,rate,16000,x['resample'])
            try:
                if aec_enabled:data=x['echo'].process(data,adc_start)
            except Exception:
                if not x.get('echo_failed'):
                    logging.exception('AEC indisponible sur %s ; signal brut conservé',name)
                    x['echo_failed']=True
            rms=audioop.rms(data,2);voice=speech_block(x['vad'],data)
            x['levels'].append(rms)
            noise=float(np.percentile(x['levels'],20)) if len(x['levels'])>=20 else x['floor']
            if not voice:x['floor']=.96*x['floor']+.04*rms
            # At max Windows gain, even steady background noise can fool VAD.
            # Only gate the end-of-command, never the wake-word detectors.
            loud=voice and (owner is None or rms>=max(70,min(noise*1.35,noise+450)))
            x['quiet']=0 if loud else x['quiet']+1
            x['voice_blocks'].append(loud)
            if name in names.values():
                if not loud:x['floor']=.98*x['floor']+.02*rms
                x['history'].append((t,data))
                if x['origin'] is None:x['origin']=t-len(data)/32000
                result=spotter.feed(x['stream'],data)
                if result and result[0].startswith('stop_'):
                    app.stop_everything();seen_stop=app.stop_serial;rearm();continue
                if vosk_model is not None:
                    try:
                        if x['vosk'] is None:
                            x['vosk']=vosk_stream();x['vosk_origin']=t-len(data)/32000
                        rec=x['vosk']
                        final=rec.AcceptWaveform(data)
                        decoded=json.loads(rec.Result() if final else rec.PartialResult())
                        txt=decoded.get('text' if final else 'partial','')
                        if stop_match(txt):
                            app.stop_everything();seen_stop=app.stop_serial;rearm();continue
                        matched,_=find_computer_wake(txt)
                        if matched and not result and not occupied and owner is None:
                            x['vosk_count']=x['vosk_count']+1 if txt==x['vosk_prev'] else 1
                            if final or x['vosk_count']>=2:
                                # Route through the conservative fallback path:
                                # the full transcription must confirm the phrase.
                                start=t-3.5
                                words=decoded.get('result' if final else 'partial_result',[])
                                first_word=next((w for w in words if w.get('word')=='bonjour'),None)
                                if first_word and x['vosk_origin'] is not None:
                                    estimate=x['vosk_origin']+float(first_word['start'])-.35
                                    if t-3.5<=estimate<t-.5:start=estimate
                                try:fallback_hits.put_nowait((generation,name,start,t))
                                except queue.Full:pass
                                x['vosk']=vosk_stream();x['vosk_origin']=t;x['vosk_count']=0
                                logging.info('Vosk : candidat Bonjour ordinateur')
                        else:x['vosk_count']=0
                        x['vosk_prev']=txt
                    except Exception:
                        logging.exception('Vosk désactivé après erreur');vosk_model=None
                if occupied:
                    if result:x['stream']=spotter.stream();x['origin']=None
                    if x['quiet']>=30:
                        x['stream']=spotter.stream();x['origin']=None;x['quiet']=0
                    continue
                if not result and owner is None:
                    # An independent, cheap local transcription is used only
                    # to find the explicit wake phrase, never for the request.
                    if t-x['last_probe']>=(3.0 if vosk_model is not None else 1.8) and sum(x['voice_blocks'])>=8:
                        hist=list(x['history'])[-32:]
                        if len(hist)>=16:
                            try:fallback_jobs.put_nowait((generation,name,hist[0][0],hist[-1][0],b''.join(pcm for ts,pcm in hist)));x['last_probe']=t
                            except queue.Full:pass
                    if x['quiet']>=30:
                        x['stream']=spotter.stream();x['origin']=None;x['quiet']=0
                    try:hit=fallback_hits.get_nowait()
                    except queue.Empty:hit=None
                    if hit and hit[0]==generation and hit[1]!=name and t-hit[3]<5:
                        try:fallback_hits.put_nowait(hit)
                        except queue.Full:pass
                        hit=None
                    if hit and hit[0]==generation and hit[1]==name and t-hit[3]<5:
                        previous=[(ts,pcm) for ts,pcm in x['history'] if ts>=hit[2]]
                        if previous:
                            generation+=1;pending=None;partial_inflight=False;owner=name;deadline=now+15
                            x['chunks']=[pcm for ts,pcm in previous];x['first']='fallback';x['cut']=0;x['silence']=min(x['quiet'],7)
                            logging.info('Wake détecté par secours local (%s)',name)
                            app.events.put(('wake',name))
                            x['stream']=spotter.stream();x['origin']=None
                    continue
                if result and owner is not None:
                    x['stream']=spotter.stream();x['origin']=None
                    result=None
                if result:
                    keyword,times=result
                    start=x['origin']+(times[0] if times else 0)-.30
                    end=x['origin']+(times[-1] if times else 0)+.16
                    previous=[(ts,pcm) for ts,pcm in x['history'] if ts>=max(start,t-3.0)]
                    if not previous:previous=[(t,data)]
                    clip_start=previous[0][0]-len(previous[0][1])/32000
                    x['chunks']=[pcm for ts,pcm in previous];x['cut']=max(0,int((end-clip_start)*16000)*2)
                    generation+=1;pending=None;partial_inflight=False
                    x['silence']=0;x['first']=True;owner=name;deadline=now+15
                    logging.info('KWS détecté : Bonjour ordinateur (%s)',name)
                    app.events.put(('wake',name))
                    x['stream']=spotter.stream();x['origin']=None
                    continue
            if name!=owner:continue
            if pending==generation:
                x['deferred_audio'].append((data,loud))
                continue
            if not x['chunks'] and not loud and not x['progressive']:continue
            if not x['chunks'] and not x['progressive']:
                x['chunks']=[pcm for ts,pcm in list(x['history'])[-5:-1]]
                x['history'].clear()
            x['chunks'].append(data)
            if loud:
                x['spoken']+=len(data)/32000
                deadline=now+(60 if app.dictating or app.selected else 15)
            x['silence']=0 if loud else x['silence']+1
            if x['progressive'] and loud:x['tail_voice']=True
            # Stream only the stable prefix, leaving 0.6 s for VAD trimming.
            # At most two snapshots wait; the final job always includes all PCM.
            if streaming and x['silence']<7 and len(x['chunks'])<300 and segments.qsize()<2:
                blocks=len(x['chunks'])-6
                if blocks>=10 and blocks-x['prefix_blocks']>=10:
                    stable=b''.join(x['chunks'][:blocks])
                    try:
                        segments.put_nowait((generation,name,stable,x['first'],x['cut'],False,False))
                        x['prefix_blocks']=blocks
                    except queue.Full:pass
            if x['silence']>=7 or len(x['chunks'])>=300:
                raw=b''.join(x['chunks']);first=x['first'];cut=x['cut']
                if x['silence']>=7 and len(raw)>32000:
                    raw=raw[:-min(16000,(x['silence']-2)*3200)]
                x['chunks']=[];x['silence']=0;x['first']=False;x['cut']=0;x['history'].clear()
                x['deferred_audio'].clear()
                x['spoken']=0.0;x['prefix_blocks']=0
                if len(raw)>=14000:
                    logging.info('Fin de segment : %.2fs audio, %s',len(raw)/32000,'silence vocal' if x['quiet']>=6 else 'limite')
                    submit(name,raw,first,cut)
                deadline=now+(60 if app.dictating or app.selected else 15)
    except Exception as e:app.events.put(('error','Micro/KWS : '+str(e)));logging.exception('Échec capture KWS')
    finally:
        app.events.put(('listening_mics',()))
        close_all();large.close();base.close()
