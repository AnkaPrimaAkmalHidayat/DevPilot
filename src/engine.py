"""Discovery and supervision of local development servers."""
import collections
import ctypes
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import socket
import subprocess as sp
import sys
import threading
import time

import psutil

WIN = os.name == 'nt'
FLAGS = sp.CREATE_NO_WINDOW if WIN else 0

class ProcessGroup:
    """Tie child processes to a dedicated Windows job, including npm wrappers."""
    def __init__(self,proc):
        self.handle=None
        if not WIN:
            return
        from ctypes import wintypes as w
        k=self.kernel=ctypes.WinDLL('kernel32',use_last_error=True)
        k.CreateJobObjectW.argtypes=[ctypes.c_void_p,w.LPCWSTR]
        k.CreateJobObjectW.restype=w.HANDLE
        k.AssignProcessToJobObject.argtypes=[w.HANDLE,w.HANDLE]
        k.CloseHandle.argtypes=[w.HANDLE]
        k.TerminateJobObject.argtypes=[w.HANDLE,w.UINT]
        k.SetInformationJobObject.argtypes=[w.HANDLE,ctypes.c_int,ctypes.c_void_p,w.DWORD]
        job=k.CreateJobObjectW(None,None)
        if not job:
            return
        # JOBOBJECT_EXTENDED_LIMIT_INFORMATION, LimitFlags is the third member.
        limits=ctypes.create_string_buffer(144 if ctypes.sizeof(w.HANDLE)==8 else 112)
        ctypes.c_uint32.from_buffer(limits,16).value=0x2000
        k.SetInformationJobObject(job,9,ctypes.byref(limits),len(limits))
        if k.AssignProcessToJobObject(job,int(proc._handle)):
            self.handle=job
        else:
            k.CloseHandle(job)

    def terminate(self):
        return self.handle and self.kernel.TerminateJobObject(self.handle,1)

    def close(self):
        if self.handle:
            self.kernel.CloseHandle(self.handle)
            self.handle=None

def dependencies(p,d):
    if d['script']:
        if not (p/'node_modules').is_dir():
            try:
                pkg=json.loads(readfile(p/'package.json'))
                if pkg.get('dependencies') or pkg.get('devDependencies'):
                    return 'node_modules tidak ditemukan. Periksa dependensi proyek.'
            except (ValueError,AttributeError):
                return 'package.json tidak terbaca.'
    elif d['kind'] not in ('HTML','Laravel') and (p/'requirements.txt').is_file():
        if not any((p/v/'pyvenv.cfg').exists() for v in ('.venv','env','venv')):
            return ''
        for v in ('.venv','venv','env'):
            site=p/v/'Lib/site-packages'
            if not site.is_dir():
                continue
            installed={re.sub('[-_.]+','-',x.name.split('-')[0]).lower() for x in site.glob('*.dist-info')}
            required={re.sub('[-_.]+','-',m[1]).lower() for line in readfile(p/'requirements.txt').splitlines()
                      if ';' not in line and (m:=re.match(r'^([\w.-]+)\s*(?:[<>=~!]|$)',line))}
            if required-installed:
                return 'Periksa paket di lingkungan virtual: '+', '.join(sorted(required-installed)[:6])
            break
    return ''
IGNORED = {'build','dist','node_modules','venv','env','target','vendor','__pycache__','coverage','bin','obj','data'}
PORTS = {'Vite':5173,'Next.js':3000,'Nuxt':3000,'Astro':4321,'React':3000,'Node.js':3000,
         'Flask':5000,'Django':8000,'FastAPI':8000,'Python':8000,'HTML':8080,'Laravel':8000}
MANAGERS = {'pnpm-lock.yaml':'pnpm','yarn.lock':'yarn','bun.lock':'bun','bun.lockb':'bun'}
def readfile(p):
    try:
        with p.open('r',encoding='utf-8-sig',errors='replace') as f:
            return f.read(200000)
    except OSError:
        return ''

def detect(folder):
    p=Path(folder)
    name=p.name
    script=''
    kind=''
    entry=''
    text=''
    if (p/'package.json').is_file():
        try:
            pkg=json.loads(readfile(p/'package.json'))
            scripts=pkg.get('scripts',{})
            script=next((x for x in ('dev','start','serve','preview') if x in scripts),'')
            if script:
                deps=set(pkg.get('dependencies',{}))|set(pkg.get('devDependencies',{}))
                kind=next((k for dep,k in [('next','Next.js'),('nuxt','Nuxt'),('astro','Astro'),('vite','Vite'),('react','React')] if dep in deps),'Node.js')
                entry=next((x for lock,x in MANAGERS.items() if (p/lock).exists()),'npm')
                text=str(scripts[script])
        except (TypeError,AttributeError,ValueError):
            return None
    if (p/'artisan').is_file():
        kind,entry,script='Laravel','artisan',''
    elif (p/'manage.py').is_file():
        kind,entry,script='Django','manage.py',''
    elif not script:
        entry=next((f for f in ['app.py','main.py','server.py','run.py'] if (p/f).is_file()),'')
        if entry:
            text=readfile(p/entry)
            kind='FastAPI' if re.search(r'\bFastAPI\(',text) else 'Flask' if re.search(r'\bFlask\(',text) else 'Python'
        elif (p/'index.html').is_file():
            kind,entry='HTML','index.html'
        else:
            return None
    port=PORTS[kind]
    match=re.search(r'(?:--port[ =]|-p |port\s*=\s*|\.listen\(|[\'"](?:MH_)?PORT[\'"]\s*,\s*[\'"]?)(\d{2,5})\b',text)
    if match and 1<=int(match[1])<=65535:
        port=int(match[1])
    return dict(path=str(p),name=name,kind=kind,entry=entry,script=script,port=port)

def folder_path(value):
    v=str(value).strip().strip('"')
    if not v or v.startswith(('//','\\\\')) or not Path(v).is_absolute():
        raise ValueError('Gunakan jalur lengkap folder lokal.')
    p=Path(v).resolve(strict=True)
    if not p.is_dir() or p==p.parent:
        raise ValueError('Pilih folder proyek atau folder induknya.')
    return p

def scan(folder):
    root=folder_path(folder)
    queue=collections.deque([(root,0)])
    found=[]
    seen=0
    while queue and seen<450 and len(found)<100:
        p,depth=queue.popleft()
        seen+=1
        try:
            item=detect(p)
            if item:
                found.append(item)
            if depth>=3 or (item and depth>0):
                continue
            for f in p.iterdir():
                if len(queue)>=450:
                    break
                if f.name.startswith('.') or f.name.lower() in IGNORED:
                    continue
                if not f.is_symlink() and not getattr(f,'is_junction',lambda:False)() and f.is_dir():
                    queue.append((f,depth+1))
        except OSError:
            continue
    return sorted(found,key=lambda i:i['name'].lower())

def python_bin(folder):
    for v in ('.venv','venv','env'):
        x=folder/v/('Scripts/python.exe' if WIN else 'bin/python')
        if x.is_file():
            return str(x)
    return shutil.which('python') or shutil.which('python3') or shutil.which('py')

def command(d):
    p=Path(d['path'])
    kind,entry,script,port=d['kind'],d['entry'],d['script'],str(d['port'])
    if script:
        manager=shutil.which(entry+'.cmd') or shutil.which(entry)
        node=shutil.which('node')
        if entry=='npm' and node:
            cli=Path(node).parent/'node_modules/npm/bin/npm-cli.js'
            if cli.exists():
                manager=[node,str(cli)]
        cmd=manager if isinstance(manager,list) else [manager]
        if not manager or (entry=='npm' and not node):
            raise ValueError('Pasang Node.js dan '+entry+' terlebih dahulu.')
        cmd=cmd+['run',script]
        if kind in ('Vite','Next.js','Nuxt','Astro'):
            cmd+=(['--'] if entry=='npm' else [])+['--port',port]
            if kind=='Vite':
                cmd+=['--strictPort','--host','127.0.0.1']
            if kind=='Next.js':
                cmd+=['--hostname','127.0.0.1']
        return cmd
    if kind=='Laravel':
        if not shutil.which('php'):
            raise ValueError('PHP belum ditemukan di PATH.')
        return [shutil.which('php'),'artisan','serve','--host=127.0.0.1','--port='+port]
    py=python_bin(p)
    if not py:
        raise ValueError('Python belum ditemukan. Pasang Python atau buat .venv di folder proyek.')
    if kind=='Django':
        return [py,entry,'runserver','127.0.0.1:'+port,'--noreload']
    if kind=='FastAPI':
        return [py,'-m','uvicorn',Path(entry).stem+':app','--port',port,'--host','127.0.0.1']
    if kind=='HTML':
        return [py,'-m','http.server',port,'--bind','127.0.0.1']
    if kind=='Flask':
        return [py,'-m','flask','--app',entry,'run','--no-reload','--no-debugger','--host=127.0.0.1','--port',port]
    return [py,entry]

def pretty(args):
    name=Path(args[0]).stem
    if len(args)>1 and args[1].endswith('npm-cli.js'):
        return 'npm '+' '.join(args[2:])
    return name+' '+' '.join(args[1:])

def git_status(folder):
    if not (folder/'.git').exists() or not shutil.which('git'):
        return None
    try:
        out=sp.run(['git','--no-optional-locks','-c','core.fsmonitor=false','-c','core.untrackedCache=false','status',
                    '--porcelain','--branch','--ignore-submodules=all'],cwd=folder,creationflags=FLAGS,
                   capture_output=True,timeout=4,encoding='utf-8',errors='replace')
        if out.returncode:
            return None
        lines=out.stdout.splitlines()
        return dict(branch=lines[0].removeprefix('## ').removeprefix('No commits yet on ').split('...')[0],count=len(lines)-1)
    except (OSError,sp.SubprocessError,IndexError):
        return None

def busy(port):
    with socket.socket() as s:
        try:
            if WIN:
                s.setsockopt(socket.SOL_SOCKET,socket.SO_EXCLUSIVEADDRUSE,1)
            else:
                s.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
            s.bind(('127.0.0.1',port))
            return False
        except OSError:
            return True

def listening(port):
    with socket.socket() as s:
        s.settimeout(.16)
        return s.connect_ex(('127.0.0.1',port))==0

def suggested(port):
    for k in range(port+1,min(port+100,65536)):
        if not busy(k):
            return k
    with socket.socket() as s:
        s.bind(('127.0.0.1',0))
        return s.getsockname()[1]

def source_editor(folder):
    code=shutil.which('code')
    if WIN and code:
        app=Path(code).parent.parent/'Code.exe'
        if app.is_file():
            code=str(app)
    if not code or (WIN and not code.lower().endswith('.exe')):
        raise ValueError('VS Code tidak ditemukan di PATH.')
    sp.Popen([code,str(folder)],creationflags=FLAGS,env=child_env())

def child_env():
    env=os.environ.copy()
    if getattr(sys,'frozen',False):
        env['PYINSTALLER_RESET_ENVIRONMENT']='1'
    env.update(PYTHONUNBUFFERED='1',PYTHONIOENCODING='utf-8',NO_COLOR='1',BROWSER='none',MH_OPEN='0')
    return env

def diagnose(text):
    low=text.lower()
    if any(x in low for x in ['address already in use','eaddrinuse','winerror 10048','port is in use']):
        return 'Port sudah digunakan. Ganti port pada pengaturan proyek.'
    if 'no module named' in low or 'modulenotfounderror' in low:
        return 'Modul Python belum ada. Periksa .venv dan requirements.txt proyek ini.'
    if 'cannot find module' in low or 'not recognized as an internal' in low or 'command not found' in low:
        return 'Periksa paket Node.js dan jalankan instalasi dependensi di folder proyek.'
    if 'permission denied' in low or 'access is denied' in low:
        return 'Akses ditolak. Periksa izin folder dan port.'
    if 'syntaxerror' in low:
        return 'Kesalahan sintaks. Lihat berkas dan nomor baris dalam log.'
    return 'Proses berhenti. Periksa perintah dan baris terakhir pada log.'

class Project:
    def __init__(self, conf):
        self.conf=conf
        self.id=conf.setdefault('id',secrets.token_hex(6))
        self.proc=None
        self.log=collections.deque(maxlen=400)
        self.lock=threading.RLock()
        self.git=None
        self.checked=0
        self.error=''
        self.started=0
        self.ready=False
        self.occupied=False
        self.memory=0
        self.missing=False
        self.dependency_note=''
        self.seq=0
        self.stopping=False
        self.liveport=conf['port']

    def write(self,line):
        with self.lock:
            self.seq+=1
            self.log.append([self.seq,time.strftime('%H:%M:%S'),line[:2500]])

    def refresh(self):
        d=self.conf
        p=Path(d['path'])
        self.missing=not p.exists()
        if time.time()-self.checked>12:
            self.git=git_status(p)
            self.dependency_note=dependencies(p,d)
            self.checked=time.time()
        proc=self.proc
        if proc is None:
            self.ready=False
            self.occupied=busy(d['port'])
            self.memory=0
        elif proc.poll() is None:
            if not self.ready:
                self.ready=listening(self.liveport)
            self.occupied=False
            try:
                root=psutil.Process(proc.pid)
                self.memory=round(sum(c.memory_info().rss for c in [root]+root.children(recursive=True))/1048576,1)
            except (psutil.Error,OSError,RuntimeError):
                self.memory=None

    def snapshot(self):
        d=self.conf
        err=''
        try:
            cmd=pretty(command(d))
        except ValueError as e:
            cmd='—'
            err=str(e)
        if self.missing:
            err='Folder tidak ditemukan. Periksa lokasi proyek.'
        state='failed' if self.error else 'stopped'
        if self.proc:
            state='stopping' if self.stopping else 'running' if self.ready else 'starting'
        elif self.occupied:
            state='busy'
        elif err:
            state='failed'
        warnings=[]
        if self.dependency_note:
            warnings.append(self.dependency_note)
        if d['kind'] in ('React','Node.js','Python'):
            warnings.append('Aplikasi harus membaca variabel PORT agar port pilihan berlaku.')
        return dict(**d,state=state,liveport=self.liveport if self.proc else d['port'],cmd=cmd,
                    git=self.git,error=self.error or err,warnings=warnings,ready=self.ready,
                    blocked=bool(err),seq=self.seq,pid=self.proc.pid if self.proc else None,
                    memory=self.memory,uptime=int(time.time()-self.started) if self.proc else 0)

    def start(self):
        with self.lock:
            if self.proc:
                raise ValueError('Proses masih aktif.')
            d=self.conf
            if busy(d['port']):
                self.occupied=True
                raise ValueError('Port %s sudah dipakai. Coba port %s.'%(d['port'],suggested(d['port'])))
            args=command(d)
            env=child_env()
            env.update(PORT=str(d['port']),MH_PORT=str(d['port']),HOST='127.0.0.1')
            self.write('$ '+pretty(args))
            self.error=''
            self.ready=self.stopping=self.occupied=False
            self.started=time.time()
            self.liveport=d['port']
            self.proc=sp.Popen(args,cwd=d['path'],env=env,stdin=sp.DEVNULL,stdout=sp.PIPE,
                               stderr=sp.STDOUT,creationflags=FLAGS,start_new_session=not WIN)
            self.group=ProcessGroup(self.proc)
            threading.Thread(target=self.watch,args=(self.proc,),daemon=True).start()

    def watch(self,proc):
        def reader():
            for raw in iter(proc.stdout.readline,b''):
                line=re.sub(r'\x1b\[[0-9;?]*[A-Za-z]','',raw.decode('utf8','replace')).rstrip()
                if not line:
                    continue
                self.write(line)
                m=re.search(r'https?://(?:127\.0\.0\.1|localhost|0\.0\.0\.0):(\d+)',line)
                if m and not self.ready and self.proc is proc and int(m[1])==self.conf['port']:
                    self.liveport=int(m[1])
        def drain():
            with proc.stdout:
                reader()
        output=threading.Thread(target=drain,daemon=True)
        output.start()
        code=proc.wait()
        output.join(.6)
        with self.lock:
            if self.proc is not proc:
                return
            self.group.close()
            if not self.stopping and code:
                self.error=diagnose('\n'.join(l[2] for l in list(self.log)[-15:]))
            self.write('Proses dihentikan.' if self.stopping else 'Exit code: '+str(code))
            self.ready=False
            self.proc=None
            self.stopping=False

    def stop(self):
        with self.lock:
            proc=self.proc
            if not proc or proc.poll() is not None:
                return
            self.stopping=True
            self.write('Menghentikan proses dan turunannya…')
            if WIN and not self.group.terminate():
                try:
                    children=psutil.Process(proc.pid).children(recursive=True)
                except (psutil.Error,OSError,RuntimeError):
                    children=[]
                for child in reversed(children):
                    try:
                        child.terminate()
                    except psutil.Error:
                        pass
                if proc.poll() is None:
                    proc.terminate()
        if not WIN:
            import signal
            try:
                os.killpg(proc.pid,signal.SIGTERM)
            except ProcessLookupError:
                pass
        if proc.poll() is None:
            try:
                proc.wait(2)
            except sp.TimeoutExpired:
                proc.kill()
        for _ in range(60):
            if self.proc is not proc:
                return
            time.sleep(.025)
