"""发布以后，从 HTTPS 上取几样回来对一对；也能对本机文件夹：--folder _site"""
import argparse
import gzip
import json
from pathlib import Path
import re
import subprocess
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
SITE = 'https://manyiwant.github.io/hainan-online-open/'
a = argparse.ArgumentParser()
a.add_argument('--folder', type=Path)
n = a.parse_args()


def get(name):
    if n.folder:
        return (n.folder / name).read_bytes()
    with urllib.request.urlopen(urllib.request.Request(SITE + name, headers={'Cache-Control': 'no-cache'}), timeout=60) as r:
        return r.read()


info, head = json.loads(get('build-info.json')), subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
assert info['commit'] == head, (info, head)
page = get('index.html').decode()
starts = re.findall(r'data-engine-src="\./([^"]+)"', page)
assert starts[:3] == ['haikou-ui/boot.js', 'interface/client/boot.js', 'firstday/client/boot.js'] and 'siteEntry' in starts[3], starts
for s in starts + ['launch.mjs', 'bootstrap.js', 'overlay.css', 'credits.txt']:
    assert get(s)
index = json.loads(re.search(rb'export const publicAssets=(\{.*?\});', get('assets/delivery-index-a4d5994c55cc8c8a117e94e3.js'), re.S)[1])
for rel in ('city/tiles/-9_-4.bin.gz', 'city/tiles/-9_-3.bin.gz', 'city/search-places.json', 'city/terrain.bin.gz'):
    b = get('assets/public/%s/%s' % (index[rel][0], rel))
    assert len(b) == index[rel][1], rel
tile = json.loads(gzip.decompress(get('assets/public/%s/city/tiles/-9_-4.bin.gz' % index['city/tiles/-9_-4.bin.gz'][0])))
assert len(tile['b']) == 224
bridge = json.loads(get('firstday/assets/century-bridge.json'))
assert len(bridge['lod']) == 4 and get('firstday/assets/century-bridge.bin') and json.loads(get('civitas/data/manifest.json'))['profile'] == 'open' and get('civitas/data/civitas/register.bin')
table = json.loads(next(l for l in get('sw.js').decode().splitlines() if l.startswith('const table = ')).split(' = ', 1)[1])
assert len(table) > 500
print('通过', info)
