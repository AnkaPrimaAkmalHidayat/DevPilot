import json
from pathlib import Path
import socket
import sys
import tempfile
import time
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from engine import Project, scan, command, detect, diagnose, listening, suggested

class EngineTest(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)

    def test_discovery(self):
        for directory in ('web','node_modules','vendor','.hidden','dist'):
            base=self.path/directory
            base.mkdir()
            (base/'index.html').write_text('<main>hello</main>')
        self.assertEqual([p['name'] for p in scan(self.path)],['web'])

    def test_flask_port(self):
        (self.path/'app.py').write_text('app=Flask(__name__)\napp.run(port=8123)')
        p=detect(self.path)
        self.assertEqual((p['kind'],p['port']),('Flask',8123))
        self.assertIn('8123',command(p))

    def test_node(self):
        cfg={'scripts':{'dev':'vite --port 5222'},'devDependencies':{'vite':'latest'}}
        (self.path/'package.json').write_text(json.dumps(cfg))
        p=detect(self.path)
        self.assertEqual((p['kind'],p['port'],p['script']),('Vite',5222,'dev'))

    def test_port_conflict(self):
        (self.path/'index.html').write_text('OK')
        with socket.socket() as external:
            external.bind(('127.0.0.1',0))
            external.listen()
            d=detect(self.path)
            d['port']=external.getsockname()[1]
            p=Project(d)
            p.refresh()
            self.assertEqual(p.snapshot()['state'],'busy')
            with self.assertRaises(ValueError):
                p.start()
            self.assertNotEqual(suggested(d['port']),d['port'])
            p.stop()
            self.assertTrue(listening(d['port']))

    def test_process(self):
        (self.path/'index.html').write_text('OK')
        d=detect(self.path)
        d['port']=suggested(27930)
        p=Project(d)
        try:
            p.start()
            for _ in range(50):
                p.refresh()
                if p.ready:
                    break
                time.sleep(.1)
            self.assertTrue(p.ready)
        finally:
            p.stop()
        self.assertFalse(listening(d['port']))

    def test_hints(self):
        self.assertIn('Modul Python',diagnose('ModuleNotFoundError'))
        self.assertIn('Port',diagnose('EADDRINUSE'))

if __name__=='__main__':
    unittest.main()
