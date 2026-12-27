"""DevPilot — local-only development workspace."""
import ctypes
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import json
import os
from pathlib import Path
import secrets
import sys
import threading
import time
import webbrowser
import http.client
import subprocess

import psutil
from engine import Project,scan,detect,source_editor,folder_path,suggested,WIN

HERE=Path(__file__).resolve().parent
ROOT=Path(sys.executable).parent if getattr(sys,'frozen',False) else HERE.parent
STATE=Path(os.getenv('DEVPILOT_HOME',ROOT/'.devpilot'))
KEY=secrets.token_urlsafe(32)
projects={}
guard=threading.RLock()
closing=threading.Event()
metrics=[]
port=int(os.getenv('DEVPILOT_PORT','4891'))

def save():
    tmp=STATE/'projects.tmp'
    tmp.write_text(json.dumps([p.conf for p in projects.values()],ensure_ascii=False,indent=2),encoding='utf8')
    tmp.replace(STATE/'projects.json')

def load():
    STATE.mkdir(exist_ok=True,parents=True)
    path=STATE/'projects.json'
    if path.exists():
        for item in json.loads(path.read_text(encoding='utf8')):
            p=Project(item)
            projects[p.id]=p
    else:
        save()
    for p in list(projects.values()):
        p.refresh()

def poll():
    while not closing.is_set():
        try:
            mem=psutil.virtual_memory()
            metrics.append([psutil.cpu_percent(),mem.percent,round(mem.total/2**30,1)])
            del metrics[:-48]
        except (OSError,psutil.Error,RuntimeError):
            pass
        for p in list(projects.values()):
            try:
                p.refresh()
            except (OSError,psutil.Error,RuntimeError):
                continue
        closing.wait(1.5)

def folder_dialog():
    if not WIN:
        raise ValueError('Tempel jalur folder lengkap.')
    from ctypes import wintypes as w
    lib=ctypes.windll.shell32
    class Info(ctypes.Structure):
        _fields_=[('owner',w.HWND),('root',ctypes.c_void_p),('display',w.LPWSTR),
                  ('title',w.LPCWSTR),('flags',w.UINT),('callback',ctypes.c_void_p),
                  ('param',w.LPARAM),('image',ctypes.c_int)]
    ctypes.windll.ole32.CoInitialize(None)
    try:
        title='DevPilot — Pilih folder proyek atau folder induk'
        buf=ctypes.create_unicode_buffer(32768)
        info=Info(None,None,None,title,0x51,None,0,0)
        lib.SHBrowseForFolderW.restype=ctypes.c_void_p
        pid=lib.SHBrowseForFolderW(ctypes.byref(info))
        if not pid:
            return ''
        try:
            lib.SHGetPathFromIDListW(ctypes.c_void_p(pid),buf)
            return buf.value
        finally:
            ctypes.windll.ole32.CoTaskMemFree(ctypes.c_void_p(pid))
    finally:
        ctypes.windll.ole32.CoUninitialize()

def api(req):
    action=req.get('action')
    if action=='state':
        items=[p.snapshot() for p in list(projects.values())]
        p=projects.get(req.get('id'))
        logs=[]
        if p:
            with p.lock:
                logs=list(p.log)
        return dict(items=items,stats=metrics[:],logs=logs)
    if action=='browse':
        return dict(path=folder_dialog())
    if action=='scan':
        return dict(found=scan(req.get('path','')))
    with guard:
        if closing.is_set():
            raise ValueError('DevPilot sedang ditutup.')
        if action=='add':
            added=[]
            for path in req['paths'][:100]:
                folder=folder_path(path)
                if any(Path(q.conf['path'])==folder for q in projects.values()):
                    continue
                d=detect(folder)
                if d:
                    p=Project(d)
                    projects[p.id]=p
                    added.append(p.id)
                    p.refresh()
            save()
            return dict(added=added)
        if action=='quit':
            closing.set()
            threading.Thread(target=server.shutdown,daemon=True).start()
            return {}
        p=projects.get(req.get('id'))
        if not p:
            raise ValueError('Pilih proyek dahulu.')
        d=p.conf
        if action=='settings':
            name=str(req['name']).strip()
            val=int(req['port'])
            if p.proc or not name or len(name)>72 or not 1<=val<=65535 or val==port:
                raise ValueError('Hentikan proses, lalu periksa nama dan port proyek.')
            d.update(port=val,name=name)
            p.error=''
            p.refresh()
            save()
        elif action=='suggest':
            return dict(port=suggested(d['port']))
        elif action=='remove':
            if p.proc:
                raise ValueError('Hentikan proses dahulu.')
            del projects[p.id]
            save()
        elif action=='open':
            source_editor(d['path'])
        elif action=='pin':
            d['pin']=not d.get('pin')
            save()
        elif action=='start':
            p.start()
        elif action=='stop':
            p.stop()
            p.refresh()
        elif action=='clear':
            with p.lock:
                p.log.clear()
                p.seq+=1
        elif action=='refresh':
            p.checked=0
            p.refresh()
        else:
            raise ValueError('Permintaan tidak dikenali.')
        return {}

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass

    def send(self,data,typ='application/json',code=200):
        body=json.dumps(data).encode() if typ=='application/json' else data
        self.send_response(code)
        self.send_header('Content-Type',typ)
        self.send_header('Content-Length',str(len(body)))
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Referrer-Policy','no-referrer')
        self.send_header('Content-Security-Policy',"default-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; object-src 'none'; base-uri 'none'; form-action 'none'")
        self.end_headers()
        try:
            self.wfile.write(body)
        except OSError:
            pass

    def valid(self):
        return self.headers.get('Host') in ('127.0.0.1:'+str(port),'localhost:'+str(port))

    def do_GET(self):
        if not self.valid():
            return self.send({},code=403)
        if self.path=='/':
            return self.send((HERE/'index.html').read_bytes().replace(b'__AUTH__',KEY.encode()),'text/html; charset=utf-8')
        if self.path in ('/main.js','/style.css','/icon.svg'):
            return self.send((HERE/self.path[1:]).read_bytes(),{'/main.js':'application/javascript','/style.css':'text/css','/icon.svg':'image/svg+xml'}[self.path])
        if self.path=='/health':
            return self.send({'product':'devpilot','version':'1.0'})
        self.send({},code=404)

    def do_POST(self):
        if self.path!='/api' or not self.valid() or self.headers.get('X-DevPilot')!=KEY or self.headers.get('Origin')!='http://'+self.headers['Host']:
            return self.send({'error':'Sesi berubah. Muat ulang halaman ini.'},code=403)
        try:
            n=int(self.headers.get('Content-Length','0'))
            if not 0<n<130000:
                raise ValueError('Ukuran permintaan tidak valid.')
            resp=api(json.loads(self.rfile.read(n)))
        except (OSError,ValueError,TypeError,KeyError,subprocess.SubprocessError) as e:
            return self.send({'error':str(e)},code=400)
        self.send(resp)

def main():
    global server
    if WIN and getattr(sys,'frozen',False):
        ctypes.windll.kernel32.SetDllDirectoryW(None)
    url=f'http://127.0.0.1:{port}/'
    try:
        server=ThreadingHTTPServer(('127.0.0.1',port),Handler)
    except OSError:
        conn=http.client.HTTPConnection('127.0.0.1',port,timeout=2)
        conn.request('GET','/health')
        if json.loads(conn.getresponse().read(2048)).get('product')!='devpilot':
            raise RuntimeError('Port DevPilot dipakai aplikasi lain. Atur DEVPILOT_PORT.')
        if not os.getenv('DEVPILOT_HEADLESS'):
            webbrowser.open(url)
        return
    load()
    threading.Thread(target=poll,daemon=True).start()
    if not os.getenv('DEVPILOT_HEADLESS'):
        threading.Timer(.45,lambda:webbrowser.open(url)).start()
    try:
        server.serve_forever(.3)
    except KeyboardInterrupt:
        pass
    finally:
        closing.set()
        for p in list(projects.values()):
            if p.proc:
                p.stop()
        server.server_close()

if __name__=='__main__':
    try:
        main()
    except Exception as exc:
        if WIN and not os.getenv('DEVPILOT_HEADLESS'):
            ctypes.windll.user32.MessageBoxW(0,str(exc),'DevPilot',16)
        raise
