"""Audio/UI worker: parent owns the visible window and the entire process tree."""
import json,sys,threading,queue
from app import App

def main():
    app=App()
    app.root.withdraw()
    commands=queue.Queue()
    def read():
        try:
            for line in sys.stdin:
                try:commands.put(json.loads(line))
                except ValueError:pass
        finally:commands.put({'cmd':'quit'})
    threading.Thread(target=read,daemon=True).start()
    last=None
    def tick():
        nonlocal last
        while not commands.empty():
            msg=commands.get_nowait();cmd=msg.get('cmd')
            if cmd=='quit':app.quit();return
            if cmd=='stop':app.stop_everything()
            elif cmd=='send':
                app.entry.delete(0,'end');app.entry.insert(0,str(msg.get('text','')));app.typed()
            elif cmd=='quotas':app.async_status()
            elif cmd=='new':app.handle('nouvelle conversation')
        data={'state':app.state.get(),'mics':app.mic_state.get(),'log':app.log.get('1.0','end-1c')[-24000:],'busy':app.busy or app.speaking or app.audio_phase in ('capture','transcribe'),'stt':app.stt_engine,'stt_ready':app.stt_ready}
        if data!=last:
            try:print(json.dumps(data,ensure_ascii=True),flush=True)
            except (BrokenPipeError,OSError):app.quit();return
            last=data
        if not app.closed:app.root.after(200,tick)
    app.root.after(200,tick);app.root.mainloop()
if __name__=='__main__':main()
