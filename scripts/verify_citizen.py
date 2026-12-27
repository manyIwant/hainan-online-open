"""发布以后，从 HTTPS 上取几样回来对一对；也能对本机文件夹：--folder _site"""
import argparse
import gzip
import hashlib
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
assert starts[0] == '__own/start.mjs' and 'cartography/boot.mjs' in starts, starts
rest = [s for s in starts if s != '__own/start.mjs']
assert rest[:3] == ['haikou-ui/boot.js', 'interface/client/boot.js', 'firstday/client/boot.js'] and 'siteEntry' in rest[3], starts
for s in starts + ['launch.mjs', 'bootstrap.js', 'overlay.css', 'credits.txt']:
    assert get(s)
boot_js = get('bootstrap.js').decode()
assert "'own'" in boot_js and "'carto'" in boot_js, 'bootstrap keep list missing own/carto'
delivery_name = next(s for s in re.findall(r'assets/delivery-index-[0-9a-f]+\.js', page) if s) if 'delivery-index-' in page else 'assets/delivery-index-a4d5994c55cc8c8a117e94e3.js'
index = json.loads(re.search(rb'export const publicAssets=(\{.*?\});', get(delivery_name), re.S)[1])
for rel in ('city/tiles/-9_-4.bin.gz', 'city/tiles/-9_-3.bin.gz', 'city/search-places.json', 'city/terrain.bin.gz'):
    b = get('assets/public/%s/%s' % (index[rel][0], rel))
    assert len(b) == index[rel][1], rel
tile = json.loads(gzip.decompress(get('assets/public/%s/city/tiles/-9_-4.bin.gz' % index['city/tiles/-9_-4.bin.gz'][0])))
assert len(tile['b']) == 224
bridge = json.loads(get('firstday/assets/century-bridge.json'))
assert len(bridge['lod']) == 4 and get('firstday/assets/century-bridge.bin') and json.loads(get('civitas/data/manifest.json'))['profile'] == 'open' and get('civitas/data/civitas/register.bin')
table = json.loads(next(l for l in get('sw.js').decode().splitlines() if l.startswith('const table = ')).split(' = ', 1)[1])
assert len(table) > 500
for rel in ('__own/start.mjs', '__own/index.mjs', '__own/three-host.mjs',
            'cartography/boot.mjs', 'cartography/index.mjs', 'cartography/interface.mjs',
            'cartography/release.mjs', 'cartography/claude.mjs', 'cartography/schema/cityplace.schema.json',
            'cartography/traffic/index.mjs', 'cartography/traffic/data/manifest.json',
            'cartography/data/unlocated.json.gz'):
    body = get(rel)
    assert body, rel
    if rel.endswith('manifest.json'):
        assert json.loads(body), rel
for folder_rel in ('cartography/data/places.json.gz', 'cartography/data/tiles/-9_-4.json.gz'):
    raw = get(folder_rel)
    assert len(raw) > 100 and raw[:2] == b'\x1f\x8b', folder_rel
    unpacked = gzip.decompress(raw)
    assert unpacked, folder_rel
    if folder_rel.endswith('places.json.gz'):
        places = json.loads(unpacked)
        rows = places if isinstance(places, list) else (places.get('places') or places.get('rows') or [])
        assert len(rows) == 2836, len(rows)
credits = get('credits.txt').decode('utf-8', 'replace')
assert 'OpenStreetMap' in credits and 'Overture' in credits, 'credits attribution missing'
DATA = get('DATA-SOURCES.txt')
assert DATA and b'OpenStreetMap' in DATA, 'DATA-SOURCES.txt missing'
print('通过', info)
