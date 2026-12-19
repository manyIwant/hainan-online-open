"""Download the pinned MakeHuman CC0 inputs used by REBIRTH and check each SHA-256.
Usage: python3 -I fetch_inputs.py <vendor-dir>   (keep vendor/ out of the repository)"""
import json, sys, hashlib
from pathlib import Path
from urllib.request import urlopen
COMMIT = 'a8bc2d54ff0ac92e78ff71431b1023eda42bf482'
BASE = 'https://raw.githubusercontent.com/makehumancommunity/makehuman/' + COMMIT + '/'
def remote(name):
    if name == 'LICENSE.makehuman.md': return 'LICENSE.md'
    if name in ('base.obj',): return 'makehuman/data/3dobjs/base.obj'
    if name.startswith('default'): return 'makehuman/data/rigs/' + name
    if name.startswith('asian-'): return 'makehuman/data/targets/macrodetails/' + name
    t = name.split('/', 1)[1][:-len('.target')]
    folder, file = t.split('_', 1)
    if folder == 'macrodetails' and file.startswith(('height_', 'proportions_')):
        sub, file = file.split('_', 1); folder = 'macrodetails/' + sub
    return 'makehuman/data/targets/%s/%s.target' % (folder, file)
out = Path(sys.argv[1]); man = json.load(open(Path(__file__).with_name('inputs.sha256.json')))
for name, digest in man.items():
    f = out / name; f.parent.mkdir(parents=True, exist_ok=True)
    if f.exists() and hashlib.sha256(f.read_bytes()).hexdigest() == digest: continue
    raw = urlopen(BASE + remote(name), timeout=30).read()
    if hashlib.sha256(raw).hexdigest() != digest: raise SystemExit('bad digest for ' + name)
    f.write_bytes(raw); print('ok', name)
