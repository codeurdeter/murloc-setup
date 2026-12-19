"""Authenticated local broker for Claude print requests; native TUI remains native."""
import sys,os,subprocess,threading,queue,time,secrets
from multiprocessing.connection import Listener,Client
from gateway_common import native,kill_tree,NO_WINDOW,state

class ClaudeGateway:
    def __init__(self):
        self.address=r'\\.\pipe\MurlocAI-'+secrets.token_hex(16)
        self.key=secrets.token_bytes(32)
        self.listener=Listener(self.address,family='AF_PIPE',authkey=self.key)
        self.lock=threading.Lock();self.running=True;self.children=set()
        threading.Thread(target=self.accept,daemon=True).start()
    def accept(self):
        while self.running:
            try:c=self.listener.accept()
            except Exception:
                if not self.running:return
                continue
            threading.Thread(target=self.serve,args=(c,),daemon=True).start()
    def serve(self,c):
        p=None
        try:
            req=c.recv()
            args=req.get('args',[]);cwd=req.get('cwd')
            if not isinstance(args,list) or not all(isinstance(a,str) for a in args) or not any(a in ('-p','--print') for a in args) or not isinstance(cwd,str) or not os.path.isdir(cwd):
                c.send(('err',b'Unsupported Claude request\n'));c.send(('exit',2));return
            from engines import unlocked
            if not unlocked():
                c.send(('err',b'Windows session locked\n'));c.send(('exit',2));return
            with self.lock:
                if not self.running:raise RuntimeError('Murloc AI disabled')
                if len(self.children)>=3:raise RuntimeError('Claude gateway busy (3 active requests)')
                p=subprocess.Popen([native('claude')]+args,cwd=cwd,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,creationflags=NO_WINDOW)
                self.children.add(p)
            q=queue.Queue()
            def read(stream,kind):
                try:
                    while True:
                        b=stream.read1(8192)
                        if not b:break
                        q.put((kind,b))
                finally:q.put(('eof',kind))
            for stream,kind in ((p.stdout,'out'),(p.stderr,'err')):
                threading.Thread(target=read,args=(stream,kind),daemon=True).start()
            def write_input():
                try:p.stdin.write(req.get('stdin',b''));p.stdin.close()
                except OSError:pass
            threading.Thread(target=write_input,daemon=True).start()
            done=0
            while done<2:
                if not self.running or c.poll():
                    if self.running:c.recv()
                    kill_tree(p);break
                try:kind,data=q.get(timeout=.1)
                except queue.Empty:continue
                if kind=='eof':done+=1
                else:c.send((kind,data))
            c.send(('exit',p.wait(timeout=5)))
        except (EOFError,BrokenPipeError,OSError):pass
        except Exception as e:
            try:c.send(('err',(str(e)+'\n').encode()));c.send(('exit',1))
            except Exception:pass
        finally:
            if p is not None:
                kill_tree(p)
                with self.lock:self.children.discard(p)
            c.close()
    def stop(self):
        with self.lock:self.running=False;ps=list(self.children)
        for p in ps:kill_tree(p)
        self.listener.close()
    def count(self):
        with self.lock:return len(self.children)

def client(args):
    s=state()
    if not s.get('active') or not s.get('claude_pipe'):
        return subprocess.call([native('claude')]+args)
    c=None
    try:
        # Windows AF_PIPE authentication key never leaves the local profile.
        c=Client(s['claude_pipe'],family='AF_PIPE',authkey=bytes.fromhex(s['claude_key']))
    except (OSError,EOFError):
        return subprocess.call([native('claude')]+args)
    try:
        data=b'' if sys.stdin.isatty() else sys.stdin.buffer.read()
        c.send({'args':args,'cwd':os.getcwd(),'stdin':data})
        while True:
            kind,v=c.recv()
            if kind=='exit':return int(v)
            dest=sys.stdout.buffer if kind=='out' else sys.stderr.buffer
            dest.write(v);dest.flush()
    except KeyboardInterrupt:
        try:c.send({'cancel':True})
        except Exception:pass
        return 130
    except (EOFError,OSError):
        print('Murloc AI: connexion interrompue ; aucun rejeu automatique.',file=sys.stderr)
        return 1
    finally:
        if c:c.close()

if __name__=='__main__':sys.exit(client(sys.argv[1:]))
