import json
import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from v_streets import once, patch_worker, compose, sha, VERSION, BASES, ROOT, build


class StreetContract(unittest.TestCase):
    def test_anchors(self):
        self.assertEqual(once('abc','ab','x'),'xc')
        for value in ('mismatch','abcabc'):
            with self.assertRaises(ValueError):
                once(value,'ab','c')
        for branch in (True,False):
            with self.assertRaises(ValueError):
                patch_worker('',branch)

    def test_no_overwrite(self):
        with tempfile.TemporaryDirectory() as name:
            base=Path(name)
            for target in (base, base/'nested'):
                with self.assertRaises(ValueError):
                    build(base,target)

    def test_scans(self):
        folder=ROOT/'assets/polyhaven-icons'
        entries=json.loads((folder/'manifest.json').read_text())
        self.assertEqual(len(entries),30)
        for entry in entries:
            self.assertEqual(entry['license'],'CC0-1.0')
            self.assertEqual(sha((folder/entry['path']).read_bytes()),entry['sha256'])


def verify(base, site):
    expected = compose(base)
    before=json.loads((base/'build-info.json').read_text())
    after=json.loads((site/'build-info.json').read_text())
    assert before['index']==after['baseIndex']==BASES[before['version']] and after['version']==VERSION
    files = {p.relative_to(site).as_posix():p for p in site.rglob('*') if p.is_file()}
    originals = {p.relative_to(base).as_posix() for p in base.rglob('*') if p.is_file()}
    assert set(files)==originals|{'__own/v-street.mjs'}
    assert len(files)==after['files'] and sum(p.stat().st_size for p in files.values())==after['bytes']
    actual=json.loads(files['iv/assets.json'].read_text())
    assert sha(files['iv/assets.json'].read_bytes())==after['index']
    for key,file in files.items():
        if key in expected:
            assert file.read_bytes()==expected[key].encode(),key
        elif key not in ('build-info.json','iv/assets.json'):
            assert file.read_bytes()==(base/key).read_bytes(),key
    for key,(digest,length) in actual.items():
        body=files[key].read_bytes()
        assert len(body)==length and sha(body)==digest,key
    print('Verified',len(files),'files;',len(actual),'digests;',len(expected),'preview resources')


if __name__=='__main__':
    if len(sys.argv)==3:
        verify(Path(sys.argv[1]),Path(sys.argv[2]))
    else:
        unittest.main()
