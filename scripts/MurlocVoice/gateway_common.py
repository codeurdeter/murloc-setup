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

def process_snapshot():
    """Lightweight Windows process snapshot, no shell or admin privileges."""
    from ctypes import wintypes as w
    class ENTRY(ctypes.Structure):
        _fields_=[('dwSize',w.DWORD),('cntUsage',w.DWORD),('pid',w.DWORD),
                  ('heap',ctypes.c_size_t),('module',w.DWORD),('threads',w.DWORD),
                  ('parent',w.DWORD),('priority',w.LONG),('flags',w.DWORD),
                  ('name',w.WCHAR*260)]
    k=ctypes.WinDLL('kernel32',use_last_error=True)
    k.CreateToolhelp32Snapshot.argtypes=[w.DWORD,w.DWORD]
    k.CreateToolhelp32Snapshot.restype=w.HANDLE
    k.Process32FirstW.argtypes=[w.HANDLE,ctypes.POINTER(ENTRY)]
    k.Process32FirstW.restype=w.BOOL
    k.Process32NextW.argtypes=[w.HANDLE,ctypes.POINTER(ENTRY)]
    k.Process32NextW.restype=w.BOOL
    k.CloseHandle.argtypes=[w.HANDLE]
    h=k.CreateToolhelp32Snapshot(2,0)
    if not h or h==ctypes.c_void_p(-1).value:raise ctypes.WinError(ctypes.get_last_error())
    rows={}
    try:
        e=ENTRY();e.dwSize=ctypes.sizeof(e)
        if not k.Process32FirstW(h,ctypes.byref(e)):raise ctypes.WinError(ctypes.get_last_error())
        while True:
            rows[int(e.pid)]=(int(e.parent),e.name)
            if not k.Process32NextW(h,ctypes.byref(e)):break
    finally:k.CloseHandle(h)
    return rows

def process_tree(pid,rows=None):
    rows=process_snapshot() if rows is None else rows
    ids={int(pid)}
    while True:
        expanded=ids|{n for n,(parent,_) in rows.items() if parent in ids}
        if expanded==ids:return {n:rows[n][1] for n in ids if n in rows}
        ids=expanded
