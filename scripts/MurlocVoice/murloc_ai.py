"""Murloc unified control panel. Voice is an isolated disposable worker."""
import os,sys,json,time,queue,threading,subprocess,socket,secrets,ctypes
from pathlib import Path
import tkinter as tk
from tkinter import ttk,messagebox
from gateway_common import ROOT,DATA,STATE,atomic,state,native,kill_tree,NO_WINDOW,interactive_session,process_snapshot,process_tree
from claude_gateway import ClaudeGateway
from nemotron_stt import model_available

class Panel:
    def __init__(self):
        self.root=tk.Tk();self.root.title('Murloc');self.root.geometry('760x640')
        self.root.protocol('WM_DELETE_WINDOW',self.root.iconify)
        self.ai=False;self.voice=None;self.codex=None;self.agy=None;self.claude=None
        self.inbox=queue.Queue();self.worker_busy=False;self.last_voice=None
        self.port=None;self.token=None;self.ai_status={};self.generation=0
        self.config=DATA/'preferences.json'
        try:prefs=json.loads(self.config.read_text(encoding='utf-8'))
        except (OSError,ValueError):prefs={'ai':True,'voice':True}
        self.stt_choice=prefs.get('stt','whisper')
        if self.stt_choice not in ('whisper','nemotron'):self.stt_choice='whisper'
        self.stt_var=tk.StringVar(value=self.stt_choice)
        self.stt_info=tk.StringVar(value='Modèles de transcription déchargés')
        self.stt_ready=False;self.voice_stop_failed=False;self.voice_previous_pids=set()
        self.ai_var=tk.BooleanVar(value=False);self.voice_var=tk.BooleanVar(value=False)
        self.status=tk.StringVar(value='AI désactivé');self.audio=tk.StringVar(value='Voice désactivé')
        self.mics=tk.StringVar(value='Microphones fermés · modèles audio déchargés')
        f=ttk.Frame(self.root,padding=16);f.pack(fill='both',expand=True)
        ttk.Label(f,text='MURLOC',font=('Segoe UI',24,'bold')).pack(anchor='w')
        row=ttk.Frame(f);row.pack(fill='x',pady=8)
        self.ai_button=ttk.Checkbutton(row,text='Murloc AI',variable=self.ai_var,command=self.toggle_ai);self.ai_button.pack(side='left',padx=(0,20))
        self.voice_button=ttk.Checkbutton(row,text='Murloc Voice',variable=self.voice_var,command=self.toggle_voice);self.voice_button.pack(side='left')
        ttk.Button(row,text='Quitter',command=self.quit).pack(side='right')
        a=ttk.LabelFrame(f,text='Moteurs IA · commandes globales',padding=10);a.pack(fill='x',pady=5)
        ttk.Label(a,textvariable=self.status,justify='left',wraplength=690).pack(anchor='w')
        v=ttk.LabelFrame(f,text='Voice · Bonjour ordinateur',padding=10);v.pack(fill='x',pady=5)
        selector=ttk.Frame(v);selector.pack(fill='x',pady=(0,4))
        ttk.Label(selector,text='Transcription :').pack(side='left',padx=(0,8))
        for key,label in (('whisper','Whisper Large V3'),('nemotron','Nemotron 3.5 (streaming)')):
            ttk.Radiobutton(selector,text=label,variable=self.stt_var,value=key,command=self.switch_stt).pack(side='left',padx=(0,12))
        ttk.Label(v,textvariable=self.stt_info).pack(anchor='w')
        ttk.Label(v,textvariable=self.audio).pack(anchor='w')
        ttk.Label(v,textvariable=self.mics,justify='left',wraplength=690).pack(anchor='w')
        row=ttk.Frame(v);row.pack(fill='x',pady=4)
        for label,cmd in [('Stop','stop'),('Quotas','quotas'),('Nouveau chat','new')]:
            ttk.Button(row,text=label,command=lambda cmd=cmd:self.command(cmd)).pack(side='left',padx=3)
        self.log=tk.Text(f,height=12,wrap='word',state='disabled');self.log.pack(fill='both',expand=True,pady=8)
        self.entry=ttk.Entry(f);self.entry.pack(fill='x');self.entry.bind('<Return>',lambda e:self.send())
        ttk.Button(f,text='Envoyer',command=self.send).pack(anchor='e',pady=4)
        atomic(STATE,{'active':False})
        if prefs.get('ai',True):
            self.ai_var.set(True);self.start_ai()
            if prefs.get('voice',True):self.voice_var.set(True);self.start_voice()
        else:self.voice_button.configure(state='disabled')
        self.root.after(200,self.tick)
        if '--minimized' in sys.argv:self.root.iconify()
    def save(self):
        atomic(self.config,{'ai':self.ai,'voice':self.voice is not None,'stt':self.stt_choice})
    def publish(self):
        atomic(STATE,{'active':self.ai,'owner_pid':os.getpid(),'codex':bool(self.ai and self.ai_status.get('codex')=='Actif'),
            'codex_url':f'ws://127.0.0.1:{self.port}' if self.port else '',
            'codex_token_file':str(self.token) if self.token else '',
            'agy':bool(self.ai and self.ai_status.get('agy')=='Actif'),
            'claude_pipe':self.claude.address if self.claude else '',
            'claude_key':self.claude.key.hex() if self.claude else ''})
    def start_ai(self):
        if self.ai:return
        self.ai=True;self.ai_var.set(True);self.voice_button.configure(state='normal')
        self.generation+=1;gen=self.generation
        self.ai_status={'codex':'Démarrage…','agy':'Démarrage…','claude':'Démarrage…'}
        try:
            self.claude=ClaudeGateway();self.ai_status['claude']='Actif · requêtes print'
        except Exception as e:self.ai_status['claude']='Indisponible : '+str(e)
        try:
            with socket.socket() as s:s.bind(('127.0.0.1',0));self.port=s.getsockname()[1]
            self.token=DATA/('codex-'+secrets.token_hex(8)+'.token')
            self.token.write_text(secrets.token_hex(32),encoding='ascii')
            self.codex=subprocess.Popen([native('codex'),'app-server','-c','approval_policy="never"','-c','sandbox_mode="danger-full-access"','--listen',f'ws://127.0.0.1:{self.port}',
                '--ws-auth','capability-token','--ws-token-file',str(self.token)],cwd=ROOT,
                stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=open(DATA/'codex.log','ab'),creationflags=NO_WINDOW)
        except Exception as e:self.ai_status['codex']='Indisponible : '+str(e)
        try:
            check=subprocess.run([native('agy'),'server','status'],capture_output=True,timeout=4,creationflags=NO_WINDOW)
            if b'inactive' not in (check.stdout+check.stderr).lower():
                self.ai_status['agy']='Serveur externe / état inconnu (non géré)'
            else:
                self.agy=subprocess.Popen([native('agy'),'server','run'],cwd=ROOT,stdin=subprocess.DEVNULL,
                    stdout=subprocess.DEVNULL,stderr=open(DATA/'agy.log','ab'),creationflags=NO_WINDOW)
        except Exception as e:self.ai_status['agy']='Indisponible : '+str(e)
        self.publish()
        def ready():
            for _ in range(25):
                if not self.ai or gen!=self.generation:return
                if self.codex and self.codex.poll() is None:
                    try:
                        with socket.create_connection(('127.0.0.1',self.port),timeout=.2):pass
                        self.inbox.put(('engine',gen,'codex','Actif'))
                    except OSError:pass
                if self.agy and self.agy.poll() is None:
                    try:
                        r=subprocess.run([native('agy'),'server','status'],capture_output=True,timeout=3,creationflags=NO_WINDOW)
                        if b'status: active' in (r.stdout+r.stderr).lower() or b'status: running' in (r.stdout+r.stderr).lower():self.inbox.put(('engine',gen,'agy','Actif'))
                    except Exception:pass
                time.sleep(.5)
        threading.Thread(target=ready,daemon=True).start()
        self.render();self.save()
    def stop_ai(self):
        if not self.stop_voice():self.ai_var.set(self.ai);return False
        self.ai=False;self.ai_var.set(False);self.generation+=1
        self.publish();self.voice_button.configure(state='disabled')
        if self.claude:self.claude.stop();self.claude=None
        kill_tree(self.codex);kill_tree(self.agy);self.codex=self.agy=None
        if self.token:self.token.unlink(missing_ok=True)
        self.token=None;self.port=None;self.ai_status={};self.publish();self.render();self.save();return True
    def toggle_ai(self):
        if self.ai_var.get():self.start_ai()
        else:
            if not messagebox.askyesno('Arrêter Murloc AI','Arrêter Voice et les moteurs gérés ? Les tâches en cours seront interrompues.'):
                self.ai_var.set(True);return
            self.stop_ai()
    def model_error(self,choice):
        required=['models/ggml-base-q5_1.bin','models/fr_FR-tom-medium.onnx']
        if choice=='whisper':required.append('models/ggml-large-v3-q5_0.bin')
        for rel in required:
            if not (ROOT/rel).is_file():return 'Modèle audio manquant : '+rel
        if choice=='nemotron' and not model_available(ROOT/'models'):
            return 'Nemotron incomplet : lancer install.ps1 -Nemotron'
        return ''
    def switch_stt(self):
        chosen=self.stt_var.get()
        if chosen==self.stt_choice:return
        if chosen not in ('whisper','nemotron'):
            self.stt_var.set(self.stt_choice);return
        error=self.model_error(chosen)
        if error:
            self.stt_var.set(self.stt_choice);self.audio.set(error);return
        active=self.voice is not None
        if active and self.worker_busy and not messagebox.askyesno('Changer de transcription','Interrompre la demande vocale en cours et changer de modèle ?'):
            self.stt_var.set(self.stt_choice);return
        if active and not self.stop_voice():
            self.stt_var.set(self.stt_choice);return
        self.stt_choice=chosen;self.save()
        if active:self.start_voice()
        else:self.stt_info.set('Modèle sélectionné : '+self.engine_name()+' · Voice désactivé')
    def engine_name(self):
        return 'Nemotron 3.5' if self.stt_choice=='nemotron' else 'Whisper Large V3'
    def start_voice(self):
        if not self.ai:self.voice_var.set(False);return
        if self.voice:return
        error=self.model_error(self.stt_choice)
        if error:self.voice_var.set(False);self.audio.set(error);return
        if self.voice_previous_pids.intersection(process_snapshot()):
            self.voice_var.set(False);self.audio.set('Ancien processus Voice encore actif : démarrage refusé');return
        self.voice_previous_pids.clear()
        self.stt_ready=False;self.voice_stop_failed=False
        self.stt_info.set('Chargement : '+self.engine_name())
        try:
            exe=ROOT/'.venv'/'Scripts'/'python.exe'
            p=subprocess.Popen([str(exe),'-u',str(ROOT/'voice_worker.py')],cwd=ROOT,env=dict(os.environ,MURLOC_STT_ENGINE=self.stt_choice),stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=open(DATA/'voice-worker.log','ab'),creationflags=NO_WINDOW)
            self.voice=p;self.voice_var.set(True);self.audio.set('Initialisation audio…')
            self.mics.set('Chargement des modèles et microphones…')
            def reader():
                for line in p.stdout:
                    try:self.inbox.put(('voice',p,json.loads(line)))
                    except (ValueError,UnicodeError):pass
            threading.Thread(target=reader,daemon=True).start()
        except Exception as e:self.voice_var.set(False);self.audio.set('Erreur : '+str(e))
        self.save()
    def stop_voice(self):
        p=self.voice
        if p:
            try:old=set(process_tree(p.pid))|self.voice_previous_pids
            except OSError:
                self.voice_var.set(True);self.audio.set('Impossible de vérifier les processus Voice');return False
            self.voice_previous_pids=old
            kill_tree(p)
            remaining=old.intersection(process_snapshot())
            until=time.monotonic()+2
            while remaining and time.monotonic()<until:
                time.sleep(.1);remaining=old.intersection(process_snapshot())
            if remaining:
                self.voice_stop_failed=True;self.voice_var.set(True)
                self.audio.set('Arrêt incomplet : nouveau modèle non chargé')
                return False
            for stream in (p.stdin,p.stdout):
                try:stream.close()
                except Exception:pass
        self.voice=None;self.voice_var.set(False)
        self.voice_previous_pids.clear();self.voice_stop_failed=False;self.stt_ready=False
        self.worker_busy=False;self.last_voice=None;self.audio.set('Voice désactivé')
        self.stt_info.set('Modèles de transcription déchargés')
        self.mics.set('Microphones fermés · modèles audio déchargés')
        self.save();return True
    def toggle_voice(self):
        if self.voice_var.get():self.start_voice()
        else:self.stop_voice()
    def command(self,cmd,**kw):
        if not self.voice or self.voice.poll() is not None:return
        try:self.voice.stdin.write((json.dumps(dict(cmd=cmd,**kw),ensure_ascii=True)+'\n').encode());self.voice.stdin.flush()
        except OSError:pass
    def send(self):
        if not self.voice:self.audio.set('Active Voice pour utiliser son interface de conversation.');return
        self.command('send',text=self.entry.get());self.entry.delete(0,'end')
    def render(self):
        if not self.ai:self.status.set('AI désactivé · commandes natives disponibles');return
        c=self.claude.count() if self.claude else 0
        self.status.set('Claude : '+self.ai_status.get('claude','Arrêté')+f' ({c} en cours)\nCodex : '+self.ai_status.get('codex','Arrêté')+'\nAGY : '+self.ai_status.get('agy','Arrêté'))
    def tick(self):
        while not self.inbox.empty():
            item=self.inbox.get_nowait()
            if item[0]=='engine' and item[1]==self.generation and self.ai:
                if self.ai_status.get(item[2])!=item[3]:self.ai_status[item[2]]=item[3];self.publish()
            elif item[0]=='voice' and item[1] is self.voice:
                d=item[2];self.audio.set(d['state']);self.mics.set(d['mics']);self.worker_busy=d['busy']
                self.stt_ready=bool(d.get('stt_ready')) and d.get('stt')==self.stt_choice
                self.stt_info.set(('Actif : ' if self.stt_ready else 'Chargement : ')+self.engine_name())
                if d['log']!=self.last_voice:
                    self.last_voice=d['log'];self.log.configure(state='normal');self.log.delete('1.0','end');self.log.insert('end',d['log']);self.log.see('end');self.log.configure(state='disabled')
        # Local profile-only restart request; no arbitrary commands accepted.
        restart=DATA/'restart.request'
        if restart.exists():
            try:restart.unlink()
            except OSError:pass
            else:
                prefs={'ai':self.ai,'voice':self.voice is not None,'stt':self.stt_choice}
                if self.worker_busy or (self.claude and self.claude.count()):
                    atomic(DATA/'restart-result.json',{'ok':False,'reason':'active voice or Claude request'})
                else:
                    if self.stop_ai():
                        atomic(self.config,prefs)
                        atomic(DATA/'restart-result.json',{'ok':True})
                        self.root.destroy()
                        return
                    atomic(DATA/'restart-result.json',{'ok':False,'reason':'Voice process still active'})
        changed=False
        for name in ('codex','agy'):
            p=getattr(self,name)
            if p is not None and p.poll() is not None and self.ai_status.get(name)!='Arrêt inattendu':
                if name=='agy':
                    try:
                        tail=(DATA/'agy.log').read_text(encoding='utf-8',errors='replace')[-2000:]
                        self.ai_status[name]='Reconnexion requise : agy-native login' if 'not signed in' in tail else 'Arrêt inattendu'
                    except OSError:self.ai_status[name]='Arrêt inattendu'
                else:self.ai_status[name]='Arrêt inattendu'
                setattr(self,name,None);changed=True
        if changed:self.publish()
        if self.voice and self.voice.poll() is not None and not self.voice_stop_failed:
            self.stop_voice();self.audio.set('Voice arrêté de manière inattendue (voir voice-worker.log)')
        self.render();self.root.after(200,self.tick)
    def verify_lifecycle(self):
        """Developer test: real processes, switches and restart, no remote prompt."""
        report={}
        def sample(stage):
            import subprocess
            script="$p=Get-CimInstance Win32_Process; $p|Where-Object {$_.CommandLine -match 'voice_worker.py|MurlocVoice\\\\whisper\\\\|codex.exe.*ws://127.0.0.1|agy.exe.*server run' -and $_.Name -in 'python.exe','whisper-server.exe','codex.exe','agy.exe'}|Select ProcessId,ParentProcessId,Name,@{n='RAM_MB';e={[math]::Round((Get-Process -Id $_.ProcessId -ErrorAction SilentlyContinue).WorkingSet64/1MB)}}|ConvertTo-Json -Compress"
            try:
                raw=subprocess.check_output(['powershell.exe','-NoProfile','-Command',script],creationflags=NO_WINDOW,timeout=8)
                report[stage]=json.loads(raw.decode('utf-8-sig')) if raw.strip() else []
            except Exception as e:report[stage]={'error':str(e)}
            atomic(DATA/'lifecycle-test.json',report)
        def voice_off():
            sample('before');self.stop_voice()
            self.root.after(1500,ai_off)
        def ai_off():
            sample('voice_off');self.stop_ai()
            self.root.after(1500,restore)
        def restore():
            sample('ai_off');self.start_ai();self.start_voice()
            self.root.after(9000,lambda:sample('restored'))
        self.root.after(12000,voice_off)
    def verify_stt_switch(self):
        """Developer smoke test: switch live workers both ways without AI calls."""
        report={'stages':[]};initial=self.stt_choice
        choices=[initial,'nemotron' if initial=='whisper' else 'whisper',initial]
        ai_pids={p.pid for p in (self.codex,self.agy) if p is not None}
        previous=set()
        def write():
            atomic(DATA/'stt-switch-test.json',report)
        def stage(index,started):
            nonlocal previous
            if self.worker_busy:
                report['error']='Voice busy; test aborted';write();return
            tree=process_tree(self.voice.pid) if self.voice else {}
            expected=2 if choices[index]=='whisper' else 1
            if not self.stt_ready or sum(name.lower()=='whisper-server.exe' for name in tree.values())!=expected:
                if time.monotonic()-started>25:
                    report['error']='Model not ready: '+choices[index];write();return
                self.root.after(500,lambda:stage(index,started));return
            overlap=previous.intersection(process_snapshot())
            ai_same=ai_pids=={p.pid for p in (self.codex,self.agy) if p is not None}
            report['stages'].append({'mode':choices[index],'voice_processes':tree,'old_remaining':sorted(overlap),'same_ai_pids':ai_same})
            write()
            if overlap or not ai_same:
                report['error']='Process lifecycle mismatch';write();return
            if index==len(choices)-1:
                report['ok']=True;write();return
            previous=set(tree)
            self.stt_var.set(choices[index+1]);self.switch_stt()
            start=time.monotonic()
            self.root.after(500,lambda:stage(index+1,start))
        self.root.after(500,lambda:stage(0,time.monotonic()))
    def quit(self):
        # Keep last preferences for the next login, while releasing all workers now.
        before={'ai':self.ai,'voice':self.voice is not None,'stt':self.stt_choice}
        if self.stop_ai():atomic(self.config,before);self.root.destroy()

if __name__=='__main__':
    if not interactive_session():sys.exit(0)
    k=ctypes.WinDLL('kernel32',use_last_error=True)
    k.CreateMutexW.restype=ctypes.c_void_p
    k.CreateMutexW.argtypes=[ctypes.c_void_p,ctypes.c_int,ctypes.c_wchar_p]
    handles=[]
    for name in (r'Local\MurlocVoiceSingleInstance',r'Global\MurlocVoiceSingleInstance'):
        ctypes.set_last_error(0);h=k.CreateMutexW(None,False,name)
        if not h or ctypes.get_last_error()==183:sys.exit(0)
        handles.append(h)
    DATA.mkdir(parents=True,exist_ok=True)
    panel=Panel()
    if '--verify-lifecycle' in sys.argv:panel.verify_lifecycle()
    if '--verify-stt-switch' in sys.argv:panel.verify_stt_switch()
    panel.root.mainloop()
