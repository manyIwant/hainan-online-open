"""Check delivered CMU ASF/AMC files against cmu-manifest.json and record their SHA-256.
Usage: python3 -I verify_cmu.py cmu/raw  -> writes cmu-received.sha256.json"""
import json, sys, hashlib
from pathlib import Path
root = Path(sys.argv[1]); man = json.load(open(Path(__file__).with_name('cmu-manifest.json')))
need = [(s['subject'], '%02d.asf' % s['subject']) for s in man['skeletons']] + [(t['subject'], t['id'] + '.amc') for t in man['trials']]
got, missing, bad = {}, [], []
for subj, name in need:
    p = root / ('%02d' % subj) / name
    if not p.exists(): p = root / str(subj) / name
    if not p.exists(): missing.append(name); continue
    raw = p.read_bytes(); head = raw[:400].decode('latin-1')
    ok = (':version' in head or ':name' in head) if name.endswith('.asf') else (':FULLY-SPECIFIED' in head or ':DEGREES' in head or head.lstrip().startswith('#'))
    if not ok: bad.append(name)
    got[name] = hashlib.sha256(raw).hexdigest()
json.dump(got, open(Path(__file__).with_name('cmu-received.sha256.json'), 'w'), indent=1, sort_keys=True)
print('received', len(got), 'of', len(need), '| missing', len(missing), missing[:10], '| bad header', bad)
