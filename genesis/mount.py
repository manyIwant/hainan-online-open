"""Compile only the selected Haikou owner tiles after native R6 assembly."""
import gzip
import hashlib
import json
import os
from pathlib import Path

from .rules import apply
from .ingest import ORIGIN

OWNERS = {'fucheng':'-4_3', 'haidian':'-6_-4', 'century':'-8_-3'}
REV = '648759104e4518b8'
SCRIPT = '/assets/delivery-index-a4d5994c55cc8c8a117e94e3.js'
BINARY = 'application/octet-stream'
ROOT = Path(__file__).resolve().parent


def digest(data):
    return hashlib.sha256(data).hexdigest()


def encode(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(',', ':'), allow_nan=False).encode()


def pack(obj):
    return gzip.compress(encode(obj), compresslevel=6, mtime=0)


def write_delta(folder, name, data):
    path = folder / name
    if path.exists() and path.read_bytes() == data:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + '.tmp')
    tmp.write_bytes(data)
    tmp.replace(path)


def build(view, routes, selected=None, output=None, replay=None):
    from mount_material import split
    routes = dict(routes)
    assets, collision = split(routes[SCRIPT][0])
    profiles = json.loads((ROOT/'profiles.json').read_text())
    proof = {}
    selected = list(OWNERS) if selected is None else selected
    if not selected or not set(selected) <= OWNERS.keys() or len(set(selected)) != len(selected):
        raise ValueError('invalid district selection')
    if output and ROOT.parent in (output.resolve(), *output.resolve().parents):
        raise ValueError('export must be outside repository')

    def read(rel):
        h, size = assets[rel]
        url = '/assets/public/' + h + '/' + rel
        if url in routes:
            data = routes[url][0]
        else:
            with view.resource('game'+url) as (stream, _):
                data = stream.read(size+1)
        if len(data) != size or digest(data) != h:
            raise ValueError('resource identity mismatch '+rel)
        return json.loads(gzip.decompress(data) if data.startswith(b'\x1f\x8b') else data)

    def put(rel, obj):
        raw = pack(obj)
        h = digest(raw)
        assets[rel] = [h, len(raw)]
        routes['/assets/public/'+h+'/'+rel] = (raw, BINARY)
        if output:
            write_delta(output, rel, raw)
        return h

    index = read('city/index.bin.gz')
    if (index['revision'] != REV or index['tileSize'] != 1000 or
        tuple(index['origin'][k] for k in ('lon','lat')) != ORIGIN):
        raise ValueError('not the verified Haikou frame')
    life_index = read('city/life/index.bin.gz')
    if life_index['tiles'] or life_index['tileRevision'] != REV:
        raise ValueError('life index changed; review merge')
    # This world has no authored compound layer. Inactive legacy entries can
    # share a numeric tile key, but can never be used as geographic evidence.
    if read('city/compounds/index.bin.gz')['stats']['compounds'] != 0:
        raise ValueError('new compound data requires review')
    for rel in list(assets):
        if rel.startswith(('city/life/', 'city/compounds/')) and '/index.' not in rel:
            del assets[rel]

    for district in selected:
        key = OWNERS[district]
        tile_path = f'city/tiles/{key}.bin.gz'
        style_path = f'city/styles/{key}.bin.gz'
        street_path = f'city/streets/{key}.json'
        tile = read(tile_path)
        if f"{tile['ix']}_{tile['iz']}" != key:
            raise ValueError('wrong owner')
        if replay:
            fresh = json.loads(gzip.decompress((replay/tile_path).read_bytes()))
            for field in ('b','r','a'):
                if fresh[field] != tile[field]:
                    raise ValueError('geometry drift, rebuild collision & HLOD before publishing '+key)
                tile[field] = fresh[field]
        styles, streets = read(style_path), read(street_path)
        life = {'v':1, 'tile':key, 'plans':[]}
        protected = digest(encode([tile[k] for k in ('b','r','a','w','g')]))
        stats = apply(tile, district, profiles[district], styles, streets, life)
        if protected != digest(encode([tile[k] for k in ('b','r','a','w','g')])):
            raise ValueError('collision or coastline drift')
        if len(tile['t'])%3 or len(streets['ri']) != len(tile['r']):
            raise ValueError('inconsistent arrays')
        changes = {p:put(p,v) for p,v in [(tile_path,tile),(style_path,styles),(street_path,streets)]}
        if life['plans']:
            rel = f'city/life/{key}.bin.gz'
            life_index['tiles'][key] = life['hash']
            changes[rel] = put(rel,life)
        proof[district] = dict(owner=key, buildings=len(tile['b']), segments=len(tile['r']),
                               protected=protected, changes=changes, **stats)
        if output:
            write_delta(output, key+'.json', encode(proof[district]))
    life_index['generator'] = 'Haikou Genesis'
    put('city/life/index.bin.gz',life_index)
    # The native loader requests a compound sidecar by tile even when the
    # index has no authored compounds. Return an explicit empty Haikou layer
    # so an older city's isolated compound file cannot be reached.
    empty_compound = {'v':1, 'c':[], 'rev':'genesis-empty'}
    compound_index = {'v':1, 'note':'Genesis has no authored compound walls', 'tileRevision':REV,
                      'sourceTileRevision':REV, 'stats':{'compounds':0}, 'tiles':{}}
    put('city/compounds/index.bin.gz', compound_index)
    for district in selected:
        key = OWNERS[district]
        obj = dict(empty_compound, tile=key)
        put(f'city/compounds/{key}.bin.gz', obj)
    if read('city/tiles/-9_-6.bin.gz')['b'] or read('city/appearance/-9_-6.json.gz')['b']:
        raise ValueError('empty coastline tile changed')
    routes['/city/styles/-9_-6.json'] = (encode(dict(v=2,tile='811c9dc5',b=[],p=[],c=[])), 'application/json')
    routes[SCRIPT] = (b'export const publicAssets='+encode(assets)+b';\nexport const collisionDelivery='+collision+b';\n',routes[SCRIPT][1])
    routes['/__genesis/report.json'] = (encode(proof),'application/json')
    return routes,proof


def mount(view, transport):
    replay = os.environ.get('GENESIS_REPLAY')
    output = os.environ.get('GENESIS_OUTPUT')
    routes, proof = build(view,transport,output=Path(output) if output else None,
                          replay=Path(replay) if replay else None)
    print(json.dumps({'genesis':proof}),flush=True)
    return routes
