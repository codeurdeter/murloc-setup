from pathlib import Path
import json, queue, threading, time, sys, os, tkinter as tk, logging
from tkinter import ttk
from router import route,context,DEFAULT
from engines import ask,unlocked,TurnCancel,close_claude
from quotas import refresh,pick_for_request,describe
from speech import listen,speak,warm_voice
from speech_lang import detect_language
ROOT=Path(__file__).resolve().parent
logging.basicConfig(filename=ROOT/'voice.log',level=logging.INFO,format='%(asctime)s %(levelname)s %(message)s',encoding='utf-8')
NAMES={'claude':'Claude','codex':'ChatGPT Codex','agy':'Google Gemini'}
class App:
    def __init__(self):
        self.stt_engine='nemotron' if os.environ.get('MURLOC_STT_ENGINE')=='nemotron' else 'whisper'
        self.stt_ready=False
        self.root=tk.Tk();self.root.title('Murloc Voice');self.root.geometry('760x580');self.root.protocol('WM_DELETE_WINDOW',self.root.iconify)
        self.on=True;self.speaking=False;self.busy=False;self.closed=False;self.awake=0;self.audio_phase='idle';self.interrupted=False;self.stop_audio=threading.Event();self.deferred=None;self.turn=None;self.stop_serial=0;self.turn_started=0;self.turn_provider='';self.reply_language='fr'
        self.selected=None;self.last=None;self.source=None;self.volume=75;self.dictating=False;self.parts=[];self.events=queue.Queue();self.tts=queue.Queue()
        try:self.last=json.loads((ROOT/'last.json').read_text(encoding='utf-8'))
        except Exception:pass
        self.state=tk.StringVar(value='Initialisation du micro')
        self.listening=();self.mic_state=tk.StringVar(value='Recherche des microphones…')
        f=ttk.Frame(self.root,padding=16);f.pack(fill='both',expand=True)
        ttk.Label(f,text='MURLOC VOICE',font=('Segoe UI',22,'bold')).pack(anchor='w')
        ttk.Label(f,textvariable=self.state,font=('Segoe UI',12)).pack(anchor='w',pady=8)
        ttk.Label(f,text='Claude Sonnet · reprise 5 min · commandes locales · envoi automatique · YOLO').pack(anchor='w')
        row=ttk.Frame(f);row.pack(fill='x',pady=8)
        ttk.Button(row,text='Micro ON/OFF',command=self.toggle).pack(side='left')
        ttk.Button(row,text='Quotas',command=lambda:self.handle('quelle IA')).pack(side='left')
        ttk.Button(row,text='Stop',command=self.stop_everything).pack(side='left')
        ttk.Button(row,text='Nouveau chat',command=lambda:self.handle('nouvelle conversation')).pack(side='left')
        ttk.Button(row,text='Quitter',command=self.quit).pack(side='right')
        ttk.Label(f,text='Réveil : Bonjour ordinateur · '+('Nemotron 3.5' if self.stt_engine=='nemotron' else 'Whisper Large V3')).pack(anchor='w')
        micbox=ttk.LabelFrame(f,text='Microphones en écoute',padding=(10,6));micbox.pack(fill='x',pady=(8,0))
        ttk.Label(micbox,textvariable=self.mic_state,wraplength=680,justify='left').pack(anchor='w')
        self.log=tk.Text(f,height=15,wrap='word',state='disabled');self.log.pack(fill='both',expand=True,pady=8)
        self.entry=ttk.Entry(f);self.entry.pack(fill='x');self.entry.bind('<Return>',lambda e:self.typed())
        row=ttk.Frame(f);row.pack(fill='x')
        for label,cmd in [('Envoyer',self.typed),('Annuler',lambda:self.handle('annule'))]:
            ttk.Button(row,text=label,command=cmd).pack(side='left',padx=3)
        threading.Thread(target=self.voice,daemon=True).start()
        threading.Thread(target=listen,args=(self,),daemon=True).start()
        threading.Thread(target=self.quota_worker,daemon=True).start()
        self.root.after(100,self.tick)
        if '--minimized' in sys.argv:self.root.iconify()
    def quit(self):
        self.closed=True
        if self.turn:self.turn.cancel()
        close_claude();self.root.destroy()
    def typed(self):
        if self.busy:return
        s=self.entry.get();self.entry.delete(0,'end');self.source=None;self.awake=time.monotonic()+60;self.handle(s)
    def update_mic_display(self):
        if not self.on:text='Microphones coupés'
        elif not self.listening:text='Aucun microphone ne transmet actuellement'
        else:text=f'{len(self.listening)} actif(s) · écoute continue\n'+'\n'.join('● '+name for name in self.listening)
        self.mic_state.set(text)
    def toggle(self):
        self.on=not self.on;self.awake=0;self.audio_phase='idle';self.selected=None;self.dictating=False;self.parts=[];self.state.set('Micro actif' if self.on else 'Micro coupé');self.listening=();self.update_mic_display()
    def write(self,s):
        self.log.configure(state='normal');self.log.insert('end',s+'\n\n');self.log.see('end');self.log.configure(state='disabled')
    def say(self,s):
        if self.interrupted and not self.busy:self.interrupted=False;self.stop_audio=threading.Event()
        self.write(s);self.state.set('Réponse vocale en cours…');self.speaking=True;self.tts.put((s,self.source,self.volume))
    def stop_everything(self):
        self.stop_audio.set();self.stop_serial+=1
        turn=self.turn
        if turn:
            turn.event.set()
            threading.Thread(target=turn.cancel,daemon=True).start()
        self.events.put(('stop_all',self.stop_serial))
    def voice(self):
        try:
            voice=warm_voice()
            for _ in voice.synthesize('Bonjour.'):pass
        except Exception:logging.warning('Préchargement Piper indisponible')
        while not self.closed:
            s,source,volume=self.tts.get();self.speaking=True
            try:
                self.reply_language=detect_language(s,self.reply_language)
                speak(s,source,volume,self.stop_audio,language=self.reply_language)
            except Exception as e:self.events.put(('error','Synthèse : '+str(e)))
            finally:
                self.speaking=not self.tts.empty()
                if not self.speaking:self.events.put(('playback_done',None))
    def quota_worker(self):
        # Warm the quota cache off the request path; never block voice inference.
        while not self.closed:
            if not self.busy and not self.speaking and not self.awake:
                try:refresh()
                except Exception:logging.warning('Actualisation des quotas indisponible')
            for _ in range(60):
                if self.closed:return
                time.sleep(3)
    def async_status(self,p=None):
        serial=self.stop_serial
        self.state.set('Lecture des quotas…')
        def work():
            result=refresh([p] if p else NAMES,force=True)
            if serial==self.stop_serial:self.events.put(('quota_status',(serial,' '.join(describe(x,q) for x,q in result.items()))))
        threading.Thread(target=work,daemon=True).start()
    def prepare(self,c,text):
        if not text.strip():
            self.selected=c
            self.state.set('Écoute active : dicte ta demande')
            return
        self.selected=None;self.awake=0
        self.reply_language=detect_language(text,'fr')
        if not unlocked():
            logging.info('Envoi bloqué : Windows verrouillé')
            self.say('Windows verrouillé. Déverrouille le PC pour lancer une IA en mode YOLO.');return
        self.interrupted=False;self.stop_audio=threading.Event();self.turn=TurnCancel();turn=self.turn;self.busy=True;self.turn_started=time.monotonic();self.turn_provider='Sélection IA';self.state.set('Sélection de l’IA…');source=self.source;volume=self.volume
        logging.info('Demande envoyée au routeur')
        def work():
            try:
                chosen=pick_for_request(c)
                turn.check()
                if not chosen:raise RuntimeError('Aucune IA avec quota vérifié suffisant. Vérifie les quotas ou demande explicitement un fournisseur.')
                logging.info('Routeur : fournisseur=%s modele=%s reprise=%s',chosen['provider'],chosen.get('model'),bool(chosen.get('id')))
                self.events.put(('turn_event',(turn,'provider',NAMES[chosen['provider']])))
                self.events.put(('turn_event',(turn,'notice','Envoi à '+NAMES[chosen['provider']]+'.')))
                answer,sid,streamed=ask(chosen,text,on_text=lambda chunk:self.events.put(('turn_event',(turn,'speech_chunk',(chunk,source,volume)))) if not turn.event.is_set() else None,voice_input=source is not None,cancel=turn)
                self.events.put(('turn_event',(turn,'answer',(chosen,answer,sid,streamed,source,volume))))
            except Exception as e:
                logging.warning('Echec demande IA : %s (%s)',type(e).__name__,chosen['provider'] if 'chosen' in locals() and chosen else 'routeur')
                self.events.put(('turn_event',(turn,'fail',str(e))))
        threading.Thread(target=work,daemon=True).start()
    def handle(self,s):
        from router import norm,ALIASES,strip_end,has_end,stop_match
        if stop_match(s):self.stop_everything();return
        if self.busy:return
        finished=has_end(s);s=strip_end(s);n=norm(s)
        if n in ('mode dictee','dictee longue'):
            self.dictating=True;self.parts=[];self.state.set('Dictée longue : termine par Fin Murloc');return
        if self.dictating:
            if n in ('annule','en veille'):
                self.dictating=False;self.parts=[];self.selected=None;self.awake=0;self.say('Dictée annulée.');return
            if s:self.parts.append(s);self.write('Dictée : '+s)
            if not finished:return
            s=' '.join(self.parts);self.parts=[];self.dictating=False;n=norm(s)
        if not n:return
        self.write('Toi : '+s)
        if n in ('parle plus fort','mets plus de volume','augmente le volume','plus de volume','parle moins fort','mets moins de volume','baisse le volume','diminue le volume','moins de volume'):
            lower=any(x in n for x in ('moins','baisse','diminue'))
            self.volume=max(0,min(100,self.volume+(-25 if lower else 25)))
            self.say('Volume vocal : '+str(self.volume)+' pour cent.');return
        if n in ('mode rapide','mode base','mode haute precision','haute precision','mode turbo','quel mode'):
            self.say(('Nemotron 3.5' if self.stt_engine=='nemotron' else 'Whisper Large V3 complet')+' est actif.');return
        from router import quota_request
        requested,provider=quota_request(s)
        if requested:self.async_status(provider);return
        r=route(s);k=r['kind']
        if k=='status':self.async_status();return
        if k=='help':
            self.say('Dis demande à Claude Opus en effort max de, suivi de ta demande. Tu peux terminer par fin Murloc, demander les quotas, une nouvelle conversation, reprendre ou régler le volume.');return
        if k=='cancel':self.selected=None;self.say('Annulé.');return
        if k=='sleep':self.selected=None;self.awake=0;self.say('En veille.');return
        if k=='new':self.selected=dict(DEFAULT,id=None,explicit=True);self.say('Nouvelle conversation Claude Sonnet.');return
        if k=='continue':
            if self.last and self.last.get('id'):self.selected=dict(self.last,explicit=True);self.say('Je reprends la dernière conversation Murloc Voice.')
            else:self.say('Pas de conversation à reprendre.')
            return
        if k=='send':return
        if k=='select':
            self.prepare(dict(provider=r['provider'],model=r['model'],effort=r['effort'],id=None,explicit=True),r['text']);return
        self.prepare(self.selected or context(self.last),r['text'])
    def tick(self):
        while True:
            try:k,v=self.events.get_nowait()
            except queue.Empty:break
            if k=='turn_event':
                turn,k,v=v
                if turn is not self.turn or turn.event.is_set():continue
            if k=='stop_all':
                self.interrupted=True;self.awake=0;self.audio_phase='idle';self.selected=None;self.dictating=False;self.parts=[];self.deferred=None;self.busy=False
                self.turn=None
                while True:
                    try:self.tts.get_nowait()
                    except queue.Empty:break
                self.state.set('En attente de Bonjour ordinateur')
                logging.info('Stop ordinateur : arrêt de la demande et de la voix')
            elif k=='wake':
                if self.on and not self.busy and not self.speaking:
                    self.interrupted=False
                    self.source=v;self.awake=time.monotonic()+60;self.audio_phase='capture';self.state.set('Écoute active : '+v)
            elif k=='audio_phase':
                if self.on and not self.busy and not self.speaking:
                    self.audio_phase=v
                    if v=='idle':self.awake=0;self.selected=None;self.dictating=False;self.parts=[]
                    labels={'capture':'Écoute active : parle maintenant','await_request':'En attente de ta demande','retry_request':'Parole non reconnue : réessaie','transcribe':'Transcription en cours…','idle':'En attente de Bonjour ordinateur'}
                    self.state.set(labels.get(v,v))
            elif k=='heard':
                text,ack=v
                try:
                    if self.on and not self.busy and not self.interrupted:
                        self.awake=time.monotonic()+60;self.audio_phase='capture';self.state.set('Écoute active : parle maintenant')
                        self.handle(text)
                finally:ack.set()
            elif k=='listening_mics':
                self.listening=v if self.on else ();self.update_mic_display()
            elif k=='ready':
                if self.on and not self.awake and not self.busy and not self.speaking:self.state.set('En attente de Bonjour ordinateur')
                logging.info(v)
            elif k=='quota_status':
                serial,text=v
                if serial==self.stop_serial and not self.busy:self.say(text)
            elif k=='say':self.say(v)
            elif k=='provider':self.turn_provider=v
            elif k=='notice':self.write(v)
            elif k=='speech_chunk':
                if not self.interrupted:self.state.set('Réponse vocale en cours…');self.speaking=True;self.tts.put(v)
            elif k=='playback_done':
                if self.on and not self.speaking and not self.interrupted:self.state.set('IA : réflexion en cours…' if self.busy else ('Écoute active : parle maintenant' if self.awake else 'En attente de Bonjour ordinateur'))
            elif k=='error':self.write(v);self.state.set('Diagnostic : '+v[:90]);logging.warning('Erreur locale audio ou périphérique')
            elif k=='fail':
                logging.warning('Échec CLI');self.busy=False;self.write(v)
                if self.interrupted:
                    if self.deferred:
                        prompt=self.deferred;self.deferred=None;self.handle(prompt)
                    else:self.state.set('Écoute active : parle maintenant')
                else:self.state.set('Erreur distante');self.say('La demande a échoué. Vérifie le quota ou choisis une autre IA. Aucun renvoi automatique.')
            elif k=='answer':
                c,text,sid,streamed,source,volume=v;self.busy=False;self.audio_phase='idle';self.state.set('Réponse vocale en cours…' if self.speaking or not streamed else 'En attente de Bonjour ordinateur')
                if sid:
                    self.last=dict(c,id=sid,at=time.time());self.last.pop('explicit',None)
                    try:
                        tmp=ROOT/'last.json.tmp';tmp.write_text(json.dumps(self.last),encoding='utf-8');tmp.replace(ROOT/'last.json')
                    except OSError as e:self.write('Session non sauvegardée : '+str(e))
                self.write(text)
                if self.interrupted:
                    self.state.set('Transcription en cours…' if self.audio_phase=='transcribe' else ('Écoute active : parle maintenant' if self.awake else 'En attente de Bonjour ordinateur'))
                    if self.deferred:
                        prompt=self.deferred;self.deferred=None;self.handle(prompt)
                else:
                    if not streamed:
                        self.speaking=True;self.tts.put((text,source,volume))
                    if not sid:self.say('Identifiant de conversation non reçu, reprise indisponible.')
        if self.busy and not self.speaking:
            elapsed=int(time.monotonic()-self.turn_started)
            if self.turn_provider:self.state.set(f'{self.turn_provider} : réflexion en cours… ({elapsed} s)')
        if self.awake and time.monotonic()>=self.awake and not self.busy and not self.speaking and self.audio_phase!='transcribe':
            self.awake=0;self.selected=None;self.dictating=False;self.parts=[]
            if self.on:self.state.set('En attente de Bonjour ordinateur')
        if not self.closed:self.root.after(100,self.tick)
if __name__=='__main__':
    import ctypes
    from ctypes import wintypes
    k=ctypes.WinDLL('kernel32',use_last_error=True)
    # Session zero is reserved for services, not the interactive assistant.
    # A Local mutex alone permits duplicate instances in different sessions.
    k.ProcessIdToSessionId.argtypes=[wintypes.DWORD,ctypes.POINTER(wintypes.DWORD)]
    k.ProcessIdToSessionId.restype=wintypes.BOOL
    session=wintypes.DWORD()
    if not k.ProcessIdToSessionId(k.GetCurrentProcessId(),ctypes.byref(session)) or session.value==0:
        logging.warning('Demarrage refuse : session Windows non interactive')
        sys.exit(0)
    k.CreateMutexW.argtypes=[ctypes.c_void_p,wintypes.BOOL,wintypes.LPCWSTR]
    k.CreateMutexW.restype=wintypes.HANDLE
    k.CloseHandle.argtypes=[wintypes.HANDLE]
    handles=[]
    try:
        # Keep the existing local name for compatibility with running versions.
        for name in (r'Local\MurlocVoiceSingleInstance',r'Global\MurlocVoiceSingleInstance'):
            ctypes.set_last_error(0)
            mutex=k.CreateMutexW(None,False,name)
            error=ctypes.get_last_error()
            if mutex:handles.append(mutex)
            if not mutex or error==183:
                logging.info('Demarrage refuse : instance Murloc Voice existante ou verrou inaccessible')
                sys.exit(0)
        logging.info('Murloc Voice : session Windows %s',session.value)
        App().root.mainloop()
    except Exception:
        logging.exception('Erreur de démarrage')
        raise
    finally:
        for mutex in reversed(handles):k.CloseHandle(mutex)
