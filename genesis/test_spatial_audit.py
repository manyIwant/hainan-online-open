"""Cross-owner isolation and evidence for the spatial screening command."""
import gzip
import json
from pathlib import Path
import tempfile
import unittest

from .spatial_audit import audit


class Audit(unittest.TestCase):
    def test_repair_includes_adjacent_owner_and_preserves_inputs(self):
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)
            a,b=p/'a.bin.gz',p/'b.json'
            a.write_bytes(gzip.compress(json.dumps(dict(ix=0,iz=0,t=[9995,50,87],b=[])).encode()))
            b.write_text(json.dumps(dict(ix=1,iz=0,t=[],b=[[0,90,0,0,-10,0,30,0,30,100,-10,100]])))
            original=a.read_bytes(),b.read_bytes()
            read_only=audit([a,b])
            self.assertEqual(read_only['combined']['errors'],1)
            self.assertFalse(read_only['combined']['conflicts'][0]['repairable'])
            self.assertTrue(all(t['report']['errors']==0 for t in read_only['tiles']))
            with self.assertRaises(ValueError):
                audit([a,b],p/'unjustified.json')
            output=p/'receipts.json'
            result=audit([a,b],output,0,3)
            self.assertEqual(result['repair']['actions'][0]['action'],'shift')
            self.assertLess(result['repair']['actions'][0]['to'][0],1000)
            self.assertFalse([c for c in result['repair']['unresolved'] if c['severity']=='error'])
            self.assertEqual(json.loads(output.read_bytes()),result)
            with self.assertRaises(FileExistsError):
                audit([a,b],a,0)
            self.assertEqual((a.read_bytes(),b.read_bytes()),original)

    def test_outside_generated_range(self):
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)
            source=p/'tile.json'
            source.write_text('{"ix":0,"iz":0,"t":[]}')
            with self.assertRaises(ValueError):
                audit([source],p/'invalid.json',-1)
