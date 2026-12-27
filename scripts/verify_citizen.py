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
assert info['version'] == '0.8.63-convergence.4.2'
manifest = get('iv/assets.json')
assert hashlib.sha256(manifest).hexdigest() == info['index']
iv = json.loads(manifest)
for key in ('assets/tile.worker-CLVxuCzz.js', 'assets/rebuild.worker-cHpRAae2.js',
            'iv/human/index.mjs', 'iv/motor/index.mjs', 'iv/sonata/index.mjs',
            'iv/carto/index.mjs', 'iv/parts/index.mjs', '__own/skin.bin.gz',
            'native/v5.glb', 'native/m06.glb', 'launch.mjs', 'sw.js'):
    body = get(key)
    assert [hashlib.sha256(body).hexdigest(), len(body)] == iv[key], key
assert not any(key.startswith(('audio/music/', 'audio/easter-eggs/', 'audio/emote/', 'audio/furniture/')) for key in index)
if n.folder:
    for key, pair in iv.items():
        body = get(key)
        assert [hashlib.sha256(body).hexdigest(), len(body)] == pair, key
    arcade_tiles = {}
    for key, (h, length) in index.items():
        path = n.folder / 'assets/public' / h / key
        assert path.stat().st_size == length and hashlib.sha256(path.read_bytes()).hexdigest() == h, key
        if key.startswith('city/tiles/') and key.endswith('.bin.gz'):
            rows = json.loads(gzip.decompress(path.read_bytes()))['b']
            outside = [row[0] for row in rows if not 0 <= row[0] < 20]
            if outside:
                assert set(outside) == {33}, (key, set(outside))
                arcade_tiles[Path(key).name.split('.')[0]] = len(outside)
    assert arcade_tiles == {'-5_-2':9, '-6_-1':4, '-6_-2':133, '-7_-2':18}, arcade_tiles
    print('Arcade records', arcade_tiles)
    files = [p for p in n.folder.rglob('*') if p.is_file()]
    assert len(files) == info['files'] and sum(p.stat().st_size for p in files) == info['bytes']
print('通过', info)
