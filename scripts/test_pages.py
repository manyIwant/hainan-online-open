"""Release boundary regression checks. No native files or network needed."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parent))
from pages_audit import check_content, check_path, sha, SITE, ROOT
from build_pages import adapt, BASE, LOADER
from web_payload import pack, unpack, INDEX, OFFLINE


class Pages(unittest.TestCase):
    def test_input_paths(self):
        for name in ['.env','assets/../bad.js','game/index.html','/index.html','assets/private.key',
                     'native/motor.blend','foo//bar','assets/hidden.zip','assets/hidden.js.map',
                     'producer/boot.mjs','acceptance/bench.js','aurora/app/main.js','native/.env',
                     'city/tiles/0_0.bin.gz','assets/public/demo/city/index.bin.gz']:
            with self.subTest(name=name), self.assertRaises(ValueError):
                check_path(name)
        for name in ['assets/abc-09.js','native/v5.glb','index.html','haikou-ui/config.json']:
            check_path(name)

    def test_content_gate(self):
        for data in [b'',b'-----BEGIN '+b'PRIVATE KEY-----', b'ghp_'+b'A'*36,
                     b'password = "'+b'p'*20+b'"', b'version https://git-lfs.github.com/spec/v1']:
            with self.assertRaises(ValueError):
                check_content('index.html',data)
        key='assets/public/'+sha(b'reviewed')+'/city/index.bin.gz'
        check_content(key,b'reviewed')
        with self.assertRaises(ValueError):
            check_content(key,b'other')

    def test_immutable_delivery(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            (root/'web/assets').mkdir(parents=True)
            public={key:[] for key in OFFLINE}
            (root/'web'/INDEX).write_text('export const publicAssets='+json.dumps(public)+';\nexport const collisionDelivery={};\n')
            (root/'web/index.html').write_bytes(b'<html></html>')
            pack(root/'web',root/'parts')
            receipt=root/'parts/runtime.lock.json'
            unpack(root/'parts',root/'unpacked',receipt)
            self.assertEqual((root/'unpacked/index.html').read_bytes(),b'<html></html>')
            path=root/'parts/web-000.pack'
            path.write_bytes(b'x'*path.stat().st_size)
            with self.assertRaises(ValueError):
                unpack(root/'parts',root/'bad',receipt)

    def test_web_proof_keeps_private_guard_intact(self):
        path=ROOT/'8815/bundle/runtime/entry.mjs'
        raw=path.read_bytes()
        proof=adapt('__icons/runtime/entry.mjs',raw,
                    {'commit':'a'*40,'version':'demo','buildTime':'now'},sha(b'loader')).decode()
        self.assertIn(SITE,proof)
        self.assertIn(sha(b'loader'),proof)
        self.assertIn(BASE+LOADER,adapt('native/palm.js',b"import('/assets/GLTFLoader-6nDolQch.js')",{},'').decode())
        self.assertNotIn('__iconsCaptureToken',proof)
        self.assertNotIn('8818/asset',proof)
        self.assertIn(b"location.port!=='8818'",path.read_bytes())
        self.assertEqual(path.read_bytes(),raw)


if __name__=='__main__':
    unittest.main()
