"""Read a pinned Haikou Reality Atlas snapshot. No network or non-stdlib GIS."""
import argparse
import gzip
import hashlib
import json
import math
from pathlib import Path
import re
import sys

ORIGIN = (110.39199951510668, 20.029393510835042)
D = 6378137 * math.pi / 180
E = D * math.cos(math.radians(ORIGIN[1]))
KEYS = ['-4_3', '-6_-4', '-8_-3']


def wgs(lon, lat):
    if not (109 <= lon <= 111.5 and 19 <= lat <= 21):
        raise ValueError('expected regional WGS84 longitude, latitude')
    return ((lon-ORIGIN[0])*E, (ORIGIN[1]-lat)*D)


def lonlat(x, z):
    return ORIGIN[0]+x/E, ORIGIN[1]-z/D


def tile(x, z):
    return f'{math.floor(x/1000)}_{math.floor(z/1000)}'


def dump(path, obj):
    payload = json.dumps(obj, ensure_ascii=False, allow_nan=False, sort_keys=True,
                         separators=(',', ':')).encode()+b'\n'
    if not path.exists() or path.read_bytes() != payload:
        tmp = path.with_suffix('.tmp')
        tmp.write_bytes(payload)
        tmp.replace(path)
    return hashlib.sha256(payload).hexdigest()


def load(root, keys):
    result = {}
    for key in keys:
        if not re.fullmatch(r'-?\d+_-?\d+', key):
            raise ValueError(key)
        i, j = map(int, key.split('_'))
        wgs(*lonlat(i*1000, j*1000))
        result[key] = dict(key=key, buildings=[], roads=[], osm_buildings=[])
    receipts = {}

    def read(rel, expected=None):
        path = (root / rel).resolve(strict=True)
        if root not in path.parents:
            raise ValueError(rel)
        buf = path.read_bytes()
        stamp = hashlib.sha256(buf).hexdigest()
        if expected and stamp != expected:
            raise ValueError(f'changed input {rel}')
        receipts[rel] = stamp
        return gzip.decompress(buf) if path.suffix == '.gz' else buf

    control = json.loads(read('provenance/osm-control.json'))
    if control['crs'] != 'EPSG:4326' or control['snapshot_utc'] != '2026-12-12T21:21:21Z':
        raise ValueError('unreviewed OSM snapshot')
    cat = json.loads(read('buildings/globfp/catalog.json'))
    if cat['crs'] != 'EPSG:4326, lon/lat':
        raise ValueError('building CRS mismatch')
    audit = json.loads(read('reality3/roads/audit.json'))
    sections = {}
    for line in read('reality3/roads/cross-sections.ndjson.gz', audit['packedSHA256']).splitlines():
        row = json.loads(line)
        sections[row['id']] = row

    def ring(coords):
        pts = []
        for p in coords:
            q = wgs(*p)
            if not pts or q != pts[-1]:
                pts.append(q)
        if len(pts) < 4 or pts[0] != pts[-1] or len(set(pts)) < 3:
            raise ValueError('invalid polygon ring')
        return pts[:-1]

    def hits(pts):
        x, z = zip(*pts)
        for i in range(math.floor(min(x)/1000), math.floor(max(x)/1000)+1):
            for j in range(math.floor(min(z)/1000), math.floor(max(z)/1000)+1):
                key = f'{i}_{j}'
                if key in result:
                    yield result[key]

    for layer in ('roads', 'buildings'):
        for district in ('longhua','meilan','qiongshan','xiuying'):
            rel = f'{layer}/osm/{district}.geojson.gz'
            pin = audit['inputs'][rel] if layer == 'roads' else None
            for feature in json.loads(read(rel, pin))['features']:
                g, p, fid = feature['geometry'], feature['properties'], feature['id']
                coords = g['coordinates']
                if layer == 'roads':
                    row = sections.pop(fid)
                    if (row['osmVersion'], row['classOSM']) != (p['version'], p['tags']['highway']):
                        raise ValueError(fid)
                    points = [wgs(*pt) for pt in coords]
                    if g['type'] != 'LineString' or len(points) != len(p['nodes']) or len(set(points)) < 2:
                        raise ValueError(fid)
                    for r in hits(points):
                        r['roads'].append(dict(id=fid, tags=p['tags'], points=points, nodes=p['nodes'],
                                               version=p['version'], width_m=row['section']['widthM'],
                                               width_basis=row['section']['widthBasis']))
                else:
                    if g['type'] not in ('Polygon','MultiPolygon'):
                        raise ValueError(fid)
                    for n, poly in enumerate([coords] if g['type']=='Polygon' else coords):
                        outer = ring(poly[0])
                        for r in hits(outer):
                            r['osm_buildings'].append(dict(id=fid, part=n, ring=outer, tags=p['tags'],
                                                           holes=[ring(h) for h in poly[1:]]))
    if sections:
        raise ValueError('unmatched road records')
    # Atlas partitions use a representative point. Inspect every shard to keep
    # cross-boundary polygons intact, even if their anchor lies in another cell.
    seen = set()
    for rows in cat['tiles'].values():
        for row in rows:
            data = read('buildings/globfp/'+row['path'], row['sha256'])
            for line in data.splitlines():
                f = json.loads(line)
                if f['id'] in seen or f['geometry']['type'] != 'Polygon':
                    raise ValueError(f['id'])
                seen.add(f['id'])
                poly = f['geometry']['coordinates']
                outer = ring(poly[0])
                for r in hits(outer):
                    r['buildings'].append(dict(id=f['id'], ring=outer, holes=[ring(h) for h in poly[1:]],
                                               height_m=f['properties']['height_m'], height_basis='model_2020'))
    if len(seen) != cat['metrics']['retained']:
        raise ValueError('missing building rows')
    return result, receipts


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--tiles', nargs='+', default=KEYS)
    args = parser.parse_args([' '+s if re.fullmatch(r'-\d+_-?\d+', s) else s for s in sys.argv[1:]])
    layers, inputs = load(args.root.resolve(), [k.strip() for k in args.tiles])
    args.out.mkdir(parents=True, exist_ok=True)
    outputs = {}
    for k, data in layers.items():
        outputs[k] = dump(args.out/(k+'.json'), data)
        print(k, {field:len(data[field]) for field in ('buildings','osm_buildings','roads')})
    dump(args.out/'sources.json',dict(inputs=inputs, outputs=outputs, origin=ORIGIN,
         attribution='Che et al., 3D-GloBFP CC BY 4.0, DOI 10.6084/m9.figshare.28904453.v4. © OpenStreetMap contributors, ODbL 1.0. Projected and spatially indexed.'))
