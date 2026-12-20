"""Deterministic checks for the Haikou Genesis rule layer."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path

EXPECTED = {'-4_3': (535,59,46,8), '-6_-4': (241,293,66,10), '-8_-3': (89,297,32,5)}

def read(path):
    b=path.read_bytes(); return json.loads(gzip.decompress(b) if b[:2]==b'\x1f\x8b' else b)

def main():
    ap=argparse.ArgumentParser();ap.add_argument('compiled',type=Path);a=ap.parse_args()
    for key,want in EXPECTED.items():
        t=read(a.compiled/'city/tiles'/f'{key}.bin.gz')
        report=json.loads((a.compiled/f'{key}.json').read_bytes())
        got=(len(t['b']),len(t['r']),len(t['t'])//3,report['props_added'])
        if got != want: raise SystemExit(f'{key}: expected {want}, got {got}')
        if len(t['t'])%3: raise SystemExit(f'{key}: malformed tree array')
        if report['protected'] != hashlib.sha256(json.dumps([t[k] for k in ('b','r','a','w','g')],separators=(',',':'),ensure_ascii=False).encode()).hexdigest():
            raise SystemExit(f'{key}: protection digest differs')
        life=read(a.compiled/'city/life'/f'{key}.bin.gz')
        if not life['plans'] or not all(x['id'].startswith('life-genesis-') for x in life['plans']): raise SystemExit(f'{key}: stale life id')
        if not all(x.get('clear') for x in life['plans']): raise SystemExit(f'{key}: missing clear rings')
    print('Genesis deterministic checks passed')
if __name__=='__main__':main()
