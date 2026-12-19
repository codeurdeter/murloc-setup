from pathlib import Path
import os,json,subprocess,ctypes
ROOT=Path(__file__).resolve().parent
DATA=Path(os.environ['LOCALAPPDATA'])/'MurlocAI'
STATE=DATA/'state.json'
NATIVE=DATA/'native.json'
NO_WINDOW=0x08000000

def atomic(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix('.tmp')
    tmp.write_text(json.dumps(data,ensure_ascii=True),encoding='utf-8')
    tmp.replace(path)

def state():
    try:return json.loads(STATE.read_text(encoding='utf-8-sig'))
    except (OSError,ValueError):return {}

def native(name):
    config=json.loads(NATIVE.read_text(encoding='utf-8-sig'))
    path=Path(config[name])
    if not path.is_file():raise RuntimeError('Executable natif absent : '+name)
    return str(path)

def kill_tree(p):
    if p is None or p.poll() is not None:return
    try:subprocess.run(['taskkill','/PID',str(p.pid),'/T','/F'],capture_output=True,timeout=10,creationflags=NO_WINDOW)
    except Exception:pass
    if p.poll() is None:p.kill()
    try:p.wait(timeout=3)
    except Exception:pass

def interactive_session():
    k=ctypes.WinDLL('kernel32',use_last_error=True)
    n=ctypes.c_ulong()
    return bool(k.ProcessIdToSessionId(k.GetCurrentProcessId(),ctypes.byref(n))) and n.value!=0
