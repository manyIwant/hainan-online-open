#!/usr/bin/env python3
"""Audit Haikou 8815 owner tables, 100 m gaps, Atlas context and HLD2.

No engine imports, network, third-party packages or edits to source data.
Use --out for the small report. Keep --details and --svg outside Git.
"""
import argparse
from collections import Counter, defaultdict
import gzip
import hashlib
import json
import math
from pathlib import Path
import struct
from xml.sax.saxutils import escape
import zipfile
import zlib

if __package__:
    from . import ingest, region_profiles as profiles
    from .mount import OWNERS, REV, SCRIPT
else:
    import ingest, region_profiles as profiles
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from genesis.mount import OWNERS, REV, SCRIPT

HERE = Path(__file__).resolve().parent
PILOTS = {k: name for name, k in OWNERS.items()}
OVERLAY = 'df3303200f4c205958c9883e26f1c33273dfeba843c2171db4fe868f6e52f7c8'
TRANSPORT = '2fd037321679a71f16877fbf0a5351d88e0819f2fe26d11d9f17f487e1caa908'
R6 = 'c53d3199cf9a13fafb2ea8188a05c03001a9dc3bdbc38fbcb5e30529b641b0dc'
COVER = '228e944d429d8a424784a7c7e72012c96d84f12f55c9fe7524ed4904368a9968'
MASK = '3448ef9e5097356c42cf719fa350e97c02d218edf1e51866273a148840b8fd8f'
GHS = 'f34cdcbe20a785620d8a1b025825facf21ac905ed2b8aac9c7d718db9d5e8761'
OSM_DATE = '2026-12-12T21:21:21Z'
ATLAS_RELEASE = 'd0eb03b232df9897d95d38e1fec8db04eb92d9f95b5592184106e3b74266ca5b'
GHS_MANIFEST = '525a473a387bda01a895504f5345a811a2e70218bd021e36a0273db59aa574f4'
ROAD_AUDIT = '6452250511238041f2d830ca519c794112039f1c7a41dd982e98c23c69cc00aa'
CELL = 100
N = 1000 // CELL
PILOT_TITLES = {'fucheng': '府城', 'haidian': '海甸岛', 'century': '世纪大桥'}
DISTRICTS = ('秀英', '龙华', '琼山', '美兰')
CREDIT = [
    '© OpenStreetMap contributors, ODbL 1.0, https://www.openstreetmap.org/copyright',
    'Che, Yangzi et al. 3D-GloBFP 2020 (v2), DOI 10.6084/m9.figshare.28904453.v4, CC BY 4.0.',
    '© ESA WorldCover project 2021 / Contains modified Copernicus Sentinel data (2021) processed by ESA WorldCover consortium',
    'Pesaresi & Politis (2023), JRC GHS-BUILT-S R2023A, DOI 10.2905/9F06F36F-4B11-47EC-ABB0-4F8B7B1D72EA, CC BY 4.0. Haikou crop, centre samples.',
    'WorldCover v200, DOI 10.5281/zenodo.7254221, CC BY 4.0. Haikou crop, masked counts and 100 m categories.',
]


def checked(raw, expected, label):
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError('input digest changed ' + label)
    return raw


class Delivery:
    """Access the content-addressed archive and matching external base only."""
    def __init__(self, preview):
        archive = preview / 'CONVERGENCE-III-8815-dev-router.private.zip'
        checked(archive.read_bytes(), OVERLAY, '8815 overlay')
        self.base = preview / '8814-verified-for-preview/game/assets/public'
        self.z = zipfile.ZipFile(archive)
        changes = json.loads(self.z.read('dev-overlay.json'))['changes']
        self.replacements = {r['path']: r['after'] for r in changes}
        if self.replacements['game' + SCRIPT][0] != TRANSPORT:
            raise ValueError('unexpected 8815 delivery index')
        raw = checked(self.z.read('blobs/' + TRANSPORT), TRANSPORT, SCRIPT)
        self.table = json.loads(raw.split(b'=', 1)[1].split(b';', 1)[0])

    def raw(self, path):
        digest, length = self.table[path]
        rel = f'game/assets/public/{digest}/{path}'
        if rel in self.replacements:
            data = self.z.read('blobs/' + digest)
        else:
            data = (self.base / digest / path).read_bytes()
        if len(data) != length:
            raise ValueError('delivery length changed ' + path)
        checked(data, digest, path)
        return gzip.decompress(data) if data.startswith(b'\x1f\x8b') else data

    def get(self, path):
        return json.loads(self.raw(path))


def validate(index):
    origin = dict(zip(('lon', 'lat'), ingest.ORIGIN))
    if index['origin'] != origin or index['tileSize'] != 1000 or index['revision'] != REV:
        raise ValueError('not the verified Haikou frame')
    keys = {f'{i}_{j}': n for i, j, n, *_ in index['tiles']}
    if len(keys) != len(index['tiles']) or not set(PILOTS) <= keys.keys():
        raise ValueError('duplicate or incomplete owner list')
    return keys


def far_counts(raw, owners):
    if raw[:4] != b'HLD2':
        raise ValueError('not the native HLOD file')
    size, = struct.unpack_from('<I', raw, 4)
    hdr = json.loads(raw[8:8+size])
    n = hdr['totalBoxes']
    counts = {t['key']: t['count'] for t in hdr['tiles']}
    if (hdr['revision'] != REV or hdr['tileSize'] != 1000 or len(counts) != len(hdr['tiles'])
            or sum(counts.values()) != n or not counts.keys() <= owners.keys()
            or len(raw) != 8 + size + (-size % 4) + n*18 + (-n*18 % 4)):
        raise ValueError('invalid HLD2 directory, size or revision')
    for row in hdr['tiles']:
        if (f"{row['ix']}_{row['iz']}" != row['key'] or row['kind'] != 0
                or row['faces'] != 30*row['count'] or not 0 < row['count'] <= owners[row['key']]):
            raise ValueError('invalid HLD2 owner')
    return counts


def cell_key(x, z):
    return f'{x//N}_{z//N}'


def cell_center(x, z):
    return (x+.5)*CELL, (z+.5)*CELL


def clip(ring, axis, edge, sign):
    """Intersect with one half-plane. No per-vertex clamping across owners."""
    out = []
    if not ring:
        return out
    a = ring[-1]
    for b in ring:
        a_in = (a[axis] - edge) * sign >= 0
        b_in = (b[axis] - edge) * sign >= 0
        if a_in != b_in:
            f = (edge - a[axis]) / (b[axis] - a[axis])
            out.append((a[0]+f*(b[0]-a[0]), a[1]+f*(b[1]-a[1])))
        if b_in:
            out.append(b)
        a = b
    return out


def portions(rings):
    """Yield 100 m cells and net area of one polygon, including its holes."""
    x0, z0, x1, z1 = profiles.bounds(rings[0])
    x0, z0 = math.floor(x0/CELL), math.floor(z0/CELL)
    x1, z1 = math.ceil(x1/CELL), math.ceil(z1/CELL)
    if x1-x0 == z1-z0 == 1:
        yield (x0, z0), max(0., profiles.area(rings[0]) - sum(map(profiles.area, rings[1:])))
        return
    for x in range(x0, x1):
        strip = [clip(clip(r, 0, x*CELL, 1), 0, (x+1)*CELL, -1) for r in rings]
        if not strip[0]:
            continue
        for z in range(z0, z1):
            areas = [profiles.area(clip(clip(r, 1, z*CELL, 1), 1, (z+1)*CELL, -1))
                     for r in strip]
            total = areas[0] - sum(areas[1:])
            if total > .001:
                yield (x, z), total


def add_polygon(grid, rings, category, exclude_tiny=False):
    if exclude_tiny and profiles.area(rings[0]) < 12:
        return
    for cell, amount in portions(rings):
        if amount > .001:
            grid[cell][category] += amount


def _blocks(path, digest, ghs=False):
    """Full-resolution Deflate tiles of the three pinned local windows only."""
    data = checked(path.read_bytes(), digest, path.name)
    start, = struct.unpack_from('<I', data, 4)
    n, = struct.unpack_from('<H', data, start)
    fields = {}
    for k in range(n):
        tag, typ, count, v = struct.unpack_from('<HHII', data, start+2+12*k)
        if tag in (324, 325):
            if typ != 4 or count != (280 if ghs else 289):
                raise ValueError('unexpected TIFF offsets')
            v = struct.unpack_from(f'<{count}I', data, v)
        fields[tag] = v
    fmt = [900,800,5,8,2,1,128,128] if ghs else [8400,8400,1,8,1,1,512,512]
    bits = struct.unpack_from('<5H',data,fields[258]) if ghs else (fields[258],)
    if (data[:4] != b'II*\0' or [fields[k] for k in (256,257,277,259,284,317,322,323)] != fmt
            or bits != ((16,)*5 if ghs else (8,))):
        raise ValueError('unrecognized raster window')
    for off, length in zip(fields[324], fields[325]):
        raw = zlib.decompress(data[off:off+length])
        if len(raw) != (128*128*2 if ghs else 512*512):
            raise ValueError('incomplete TIFF block')
        yield raw


def ghs_cell(lon, lat):
    """WGS84 to native ESRI:54009 grid. Never reuse a WorldCover row/col."""
    phi, lam = math.radians(lat), math.radians(lon)
    angle = phi
    for _ in range(6):
        angle -= (angle + math.sin(angle) - math.pi * math.sin(phi)) / (1 + math.cos(angle))
    unit = math.sqrt(2) * 6378137
    x = unit * 2 / math.pi * lam * math.cos(angle/2)
    y = unit * math.sin(angle/2)
    col, row = math.floor((x-10610000)/100), math.floor((2475000-y)/100)
    if not 0 <= col < 900 or not 0 <= row < 800:
        raise ValueError('outside GHS window')
    return row*900+col


def built_context(root, grid, meta):
    folder = root / 'reality7/context'
    if (meta['crs'] != 'ESRI:54009' or meta['sha256'] != GHS or meta['nodata'] != 65535
            or meta['geotransform'] != [10610000,100,0,2475000,0,-100]
            or [m['label'] for m in meta['bands']] != ['1990','2000','2015','2020','NRES2020']):
        raise ValueError('unreviewed GHS source')
    raw = _blocks(folder/'ghs-built-s-100m.tif', GHS, ghs=True)
    bands = []
    for desc in meta['bands']:
        out = bytearray(900*800*2)
        for i in range(56):
            block = next(raw)
            x, z = i % 8 * 128, i // 8 * 128
            w = 2*min(128, 900-x)
            for y in range(min(128, 800-z)):
                start = 2*((y+z)*900+x)
                out[start:start+w] = block[256*y:256*y+w]
        checked(out, desc['subset_le_uint16_sha256'], desc['label'])
        bands.append(out)
    for (x,z), record in grid.items():
        if not any(record[d] for d in DISTRICTS):
            continue
        offset = ghs_cell(*ingest.lonlat(*cell_center(x,z))) * 2
        for desc, band in zip(meta['bands'], bands):
            value, = struct.unpack_from('<H', band, offset)
            if value <= 10000:
                record['ghs'+desc['label']] = value


def worldcover(root, grid, manifest):
    """Map source pixel centres only. Keep masking and land class independent."""
    folder = root / 'landcover'
    if (manifest['crs'] != 'EPSG:4326' or manifest['sha256'] != COVER
            or manifest['transform'] != [110.05, 1/12000, 0., 20.2, 0., -1/12000]):
        raise ValueError('wrong WorldCover projection or window')
    image = _blocks(folder / 'haikou-worldcover-2021-v200.tif', COVER)
    mask = _blocks(folder / 'osm-haikou-mask.tif', MASK)
    xs = [math.floor(ingest.wgs(110.05+(i+.5)/12000, 20.2)[0]/CELL) for i in range(8400)]
    zs = [math.floor(ingest.wgs(110.05, 20.2-(i+.5)/12000)[1]/CELL) for i in range(8400)]
    labels = {10:'treePx', 20:'shrubPx', 30:'grassPx', 40:'cropPx', 50:'builtPx',
              60:'barePx', 70:'snowPx', 80:'waterPx', 90:'wetPx', 95:'mangrovePx', 100:'mossPx'}
    total = Counter()
    for i, (cover, districts) in enumerate(zip(image, mask)):
        if not any(districts):
            continue
        left, top = i % 17 * 512, i // 17 * 512
        runs = []
        for n, x in enumerate(xs[left:left+512]):
            if not runs or runs[-1][0] != x:
                runs.append([x, n, n+1])
            else:
                runs[-1][2] = n+1
        for off, z in enumerate(zs[top:top+512]):
            base = off*512
            for x, a, b in runs:
                d = districts[base+a:base+b]
                if not any(d):
                    continue
                entry = grid[x, z]
                for which, val in zip(d, cover[base+a:base+b]):
                    if which:
                        entry[labels[val]] += 1
                        entry[DISTRICTS[which-1]] += 1
                        total[which] += 1
    if [total[i] for i in range(1, 5)] != [6953602, 3904651, 11520737, 9271622]:
        raise ValueError('OSM working mask pixel totals changed')
    return dict(zip(DISTRICTS, (total[i] for i in range(1, 5))))


def land_class(tags):
    land, nature = tags.get('landuse'), tags.get('natural')
    if tags.get('wetland') == 'tidalflat':
        return 'tidal'
    if nature == 'wetland':
        return 'wetland'
    if nature in ('water', 'bay') or land in ('reservoir', 'aquaculture', 'basin'):
        return 'osmWater'
    if (tags.get('leisure') in ('park','garden','stadium','pitch','sports_centre',
                               'golf_course','track','playground')
            or land in ('recreation_ground','sports') or tags.get('place') == 'square'):
        return 'parkSport'
    if land in ('construction','brownfield','greenfield'):
        return 'works'
    if nature in ('beach','sand'):
        return 'shore'
    if tags.get('aeroway') in ('runway','apron','taxiway','aerodrome'):
        return 'aviation'
    if land in ('farmland','orchard','farmyard'):
        return 'cultivation'
    if nature in ('wood','grassland','scrub') or land in ('grass','forest','meadow'):
        return 'osmGreen'
    return None


def manifest_shards(layer, release, intake):
    """The pinned export omits empty district/layer pairs (e.g. building parts)."""
    for district in ('longhua', 'meilan', 'qiongshan', 'xiuying'):
        rel = f'{layer}/osm/{district}.geojson.gz'
        count = intake['shards'].get(rel)
        row = release.get(rel)
        if row is None and count is None:
            continue
        if not row or count is None or count != row['features']:
            raise ValueError('release and intake disagree: ' + rel)
        yield rel, row['sha256'], count


def atlas(root, grid):
    """Stream verified model rows and contextual polygons, no copied features."""
    root = root.resolve(strict=True)
    stamps = {}
    def read(rel, stamp=None):
        path = (root / rel).resolve(strict=True)
        if root not in path.parents:
            raise ValueError('Atlas input outside root')
        raw = path.read_bytes()
        if stamp:
            checked(raw, stamp, rel)
        stamps[rel] = hashlib.sha256(raw).hexdigest()
        return gzip.decompress(raw) if rel.endswith('.gz') else raw

    release = json.loads(read('validation/release-manifest.json', ATLAS_RELEASE))['files']
    def released(rel):
        return json.loads(read(rel, release[rel]['sha256']))

    control = released('provenance/osm-control.json')
    intake = released('validation/osm-intake.json')
    if intake['snapshot'] != OSM_DATE or intake['sha256'] != control['upstream_sha256']:
        raise ValueError('inconsistent OSM extracts')
    if (control['crs'], control['snapshot_utc'], control['axis']) != (
            'EPSG:4326', OSM_DATE, 'longitude,latitude'):
        raise ValueError('unreviewed OSM coordinate frame or snapshot')
    mask = worldcover(root, grid, released('landcover/worldcover.json')['window'])
    stats = dict(maskPixels=mask, coverSHA256=COVER, maskSHA256=MASK, releaseSHA256=ATLAS_RELEASE,
                 osmSnapshot=OSM_DATE, globfpYear=2020, worldCoverYear=2021)
    built_context(root, grid, json.loads(read('reality7/context/manifest.json', GHS_MANIFEST)))
    stats['ghsSHA256'] = GHS
    catalogue = released('buildings/globfp/catalog.json')
    if catalogue['crs'] != 'EPSG:4326, lon/lat':
        raise ValueError('wrong building projection')
    # Retain only shard offsets for the second-pass check. Representative
    # points can be several cells away from the clipped outline fragment.
    model_shards = defaultdict(set)
    count = 0
    for shards in catalogue['tiles'].values():
        for shard in shards:
            rel = 'buildings/globfp/' + shard['path']
            for line in read(rel, shard['sha256']).splitlines():
                g = json.loads(line)['geometry']
                if g['type'] != 'Polygon':
                    raise ValueError('unrecognized GloBFP geometry')
                rings = [[ingest.wgs(*p) for p in r] for r in g['coordinates']]
                if profiles.area(rings[0]) >= 12:
                    for cell, area in portions(rings):
                        if area > .001:
                            model_shards[rel].add(cell)
                            grid[cell]['model'] += area
                count += 1
    if count != catalogue['metrics']['retained']:
        raise ValueError('incomplete building model')
    stats['globfpRows'] = count
    pilots = defaultdict(Counter)
    seen = set()
    road_tags = {}
    controls = {}
    buildings = {}
    audit = json.loads(read('reality3/roads/audit.json', ROAD_AUDIT))
    for layer in ('roads', 'buildings', 'building-parts', 'access', 'compounds', 'landuse', 'hydrography',
                  'green', 'transit', 'poi'):
        for rel, stamp, expected in manifest_shards(layer, release, intake):
            if layer == 'roads' and audit['inputs'][rel] != stamp:
                raise ValueError('road section source changed ' + rel)
            features = json.loads(read(rel, stamp))['features']
            if len(features) != expected:
                raise ValueError('missing OSM rows ' + rel)
            for f in features:
                geom = f['geometry']
                tags = f['properties']['tags']
                if f['properties'].get('timestamp', '') > OSM_DATE:
                    raise ValueError('OSM row exceeds snapshot date ' + rel)
                if layer == 'roads':
                    way = 'osm:' + f['id']
                    if way in controls or geom['type'] != 'LineString' or len(geom['coordinates']) < 2:
                        raise ValueError('invalid or duplicate OSM way ' + way)
                    road_tags[way] = tags
                    controls[way] = [ingest.wgs(*p) for p in geom['coordinates']]
                    continue
                if geom['type'] == 'Point':
                    x, z = ingest.wgs(*geom['coordinates'])
                    owner = ingest.tile(x, z)
                    if layer == 'access' and tags.get('barrier') in ('gate','lift_gate'):
                        grid[math.floor(x/CELL), math.floor(z/CELL)]['gatePoints'] += 1
                    if owner in PILOTS:
                        if layer == 'access' and tags.get('entrance'):
                            pilots[owner]['entrancePoints'] += 1
                        if layer == 'transit' and tags.get('highway') == 'bus_stop':
                            pilots[owner]['busStops'] += 1
                        if layer == 'poi' and tags.get('shop'):
                            pilots[owner]['shopPoints'] += 1
                    continue
                if geom['type'] not in ('Polygon','MultiPolygon'):
                    continue
                kind = {'buildings':'osmBuilding', 'building-parts':'osmPart',
                        'compounds':'parcel'}.get(layer) or land_class(tags)
                if not kind or (kind, f['id']) in seen:
                    continue
                seen.add((kind, f['id']))
                polys = [geom['coordinates']] if geom['type'] == 'Polygon' else geom['coordinates']
                for n, poly in enumerate(polys):
                    rings = [[ingest.wgs(*p) for p in r] for r in poly]
                    if kind in ('osmBuilding', 'osmPart'):
                        buildings[(f['id'], n)] = (kind, rings)
                    add_polygon(grid, rings, kind, exclude_tiny=kind == 'osmBuilding')
                    if kind not in ('parcel', 'osmBuilding'):
                        continue
                    x0, z0, x1, z1 = profiles.bounds(rings[0])
                    owner = ingest.tile((x0+x1)/2, (z0+z1)/2)
                    if owner not in PILOTS:
                        continue
                    pilots[owner][kind+'Parts'] += 1
                    if kind == 'parcel':
                        pilots[owner]['parcel:' + tags.get('landuse', tags.get('amenity', 'other'))] += 1
                    else:
                        for tag in ('height','building:levels','start_date','building:material',
                                    'roof:shape','shop','office'):
                            if tags.get(tag):
                                pilots[owner]['has:' + tag] += 1
    stats['sourceSetSHA256'] = hashlib.sha256(json.dumps(stamps, sort_keys=True).encode()).hexdigest()
    stats['osmCompoundCandidates'] = sum(k == 'parcel' for k, _ in seen)
    stats['osmPartCount'] = sum(k == 'osmPart' for k, _ in seen)
    return stats, pilots, road_tags, stamps, buildings, model_shards, controls


def road_coverage(grid, r):
    """Length by cell, apportioned at exact X/Z crossings, ignoring end-caps."""
    ax, az = r.start
    bx, bz = r.end
    length = math.hypot(bx-ax, bz-az)
    cuts = {0., 1.}
    for u, v in ((ax, bx), (az, bz)):
        if u != v:
            for i in range(math.floor(min(u,v)/CELL)+1, math.ceil(max(u,v)/CELL)):
                cuts.add((CELL*i-u)/(v-u))
    cuts = sorted(cuts)
    for a, b in zip(cuts, cuts[1:]):
        f = (a+b)/2
        c = grid[math.floor((ax+f*(bx-ax))/CELL), math.floor((az+f*(bz-az))/CELL)]
        c['roadM'] += length*(b-a)
        c['roadAreaProxy'] += length*(b-a)*r.width


def validate_styles(buildings, styles):
    h = 2166136261
    for row in buildings:
        for value in (len(row), *row):
            h = ((h ^ value) * 16777619) & 0xffffffff
    if (styles['v'] != 2 or styles['tile'] != f'{h:08x}'
            or len(styles['b']) != 4*len(buildings)):
        raise ValueError('unbound facade table')


def coast():
    water = HERE.parent/'8815/bundle/runtime/water-sidecar.json'
    c = json.loads(checked(water.read_bytes(), R6, water.name))
    if c['overlay'] != OVERLAY or c['mapRevision'] != REV or c['transportSHA256'] != TRANSPORT:
        raise ValueError('unverified R6 shore')
    return c['tiles']


def alignment(segments, controls):
    """Nearest distance from each quantized endpoint to its source OSM way.

    Retain repeated endpoints for parity with compare_atlas.py. Source and
    product share lineage. The 1 m warning is engineering triage only.
    """
    values, unmatched = [], 0
    for segment in segments:
        points = controls.get(segment.way)
        if not points:
            unmatched += 1
            continue
        for q in (segment.start, segment.end):
            closest = math.inf
            for a,b in zip(points, points[1:]):
                # Discard only bounding boxes already farther than the best candidate.
                if ((q[0]+closest < a[0] and q[0]+closest < b[0])
                        or (q[0]-closest > a[0] and q[0]-closest > b[0])
                        or (q[1]+closest < a[1] and q[1]+closest < b[1])
                        or (q[1]-closest > a[1] and q[1]-closest > b[1])):
                    continue
                closest = min(closest, profiles._point_distance(q,a,b))
            values.append(closest)
    return values, unmatched


def residuals(values, unmatched):
    q = sorted(values)
    return dict(unmatchedSegments=unmatched, endpoints=len(q),
                over1m=sum(v > 1 for v in q),
                **{f'p{p}M':round(q[math.ceil(p*len(q)/100)-1],4)
                   for p in (50,95,100) if q})


def scan_native(d, grid, road_tags, controls=None):
    index = d.get('city/index.bin.gz')
    owners = validate(index)
    frames = {
        'streets': d.get('city/streets/index.bin.gz'),
        'styles': d.get('city/styles/index.json'),
        'appearance': d.get('city/appearance/index.json.gz'),
        'life': d.get('city/life/index.bin.gz'),
        'compounds': d.get('city/compounds/index.bin.gz'),
    }
    if any(v['tileRevision'] != REV for v in frames.values()):
        raise ValueError('foreign native sidecar revision')
    street_owners = set(frames['streets']['tiles'])
    if (not street_owners <= owners.keys()
            or set(frames['appearance']['tiles']) != set(owners)):
        raise ValueError('inconsistent street or appearance directory')
    far = far_counts(d.raw('city/hlod-compact.bin.gz'), owners)
    water = coast()
    configs = json.loads((HERE/'profiles.json').read_bytes())
    road_grid = profiles.RoadGrid()
    totals = Counter()
    distances, missed = [], 0
    rows, samples, pilots = {}, {}, {}
    for key, expected in owners.items():
        i, j = map(int, key.split('_'))
        row = rows[key] = dict(tile=key, indexedBuildings=expected, hlod=far.get(key, 0), issues=[])
        try:
            rel = f'city/tiles/{key}.bin.gz'
            t = d.get(rel)
            if t['v'] != 1 or (t['ix'], t['iz']) != (i, j):
                raise ValueError('owner mismatch')
            if len(t['b']) != expected or len(t['t']) % 3:
                raise ValueError('geometry or tree count mismatch')
            if bool(t['r']) != (key in street_owners):
                raise ValueError('street owner mismatch')
            app = d.get(f'city/appearance/{key}.json.gz')
            if app['tile'] != key or app['tileRevision'] != REV or len(app['b']) != expected:
                raise ValueError('appearance identity mismatch')
            if expected:
                validate_styles(t['b'], d.get(f'city/styles/{key}.bin.gz'))
            streets = d.get(f'city/streets/{key}.json') if key in street_owners else {'ri':[], 'rp':[]}
            segments = list(profiles.roads(t, streets))
            if key in water and water[key]['sha256'] != d.table[rel][0]:
                raise ValueError('wrong R6 owner')
        except (FileNotFoundError, KeyError, ValueError, gzip.BadGzipFile, zipfile.BadZipFile) as e:
            # Never count a missing tile as zero buildings. Do not export user paths.
            row['issues'].append(type(e).__name__ if isinstance(e, OSError) else str(e)[:140])
            continue
        row.update(segments=len(t['r']), treePoints=len(t['t'])//3,
                   waterAreaRows=sum(a[0] == 1 for a in t['a']),
                   greenAreaRows=sum(a[0] == 3 for a in t['a']), waterRows=len(t['w']),
                   r6WaterRows=len(water.get(key, {}).get('added', [])))
        road_grid.extend(segments)
        if controls and segments:
            values, unmatched = alignment(segments, controls)
            row['roadAlignment'] = residuals(values, unmatched)
            distances.extend(values)
            missed += unmatched
        for r in segments:
            road_coverage(grid, r)
        for kind, _, flat in t['a']:
            if kind not in (1, 3):
                raise ValueError('unknown area type')
            add_polygon(grid, [profiles.ring(t, flat)], 'nativeWater' if kind == 1 else 'nativeGreen')
        for poly in t['w'] + water.get(key, {}).get('added', []):
            add_polygon(grid, [profiles.ring(t, flat) for flat in poly], 'coastWater')
        if key in PILOTS:
            samples[key] = (t, streets, app)
        for name in ('indexedBuildings','segments','treePoints','waterAreaRows','greenAreaRows',
                     'waterRows','r6WaterRows','hlod'):
            totals[name] += row[name]
    for key, row in rows.items():
        if row['issues']:
            continue
        t = d.get(f'city/tiles/{key}.bin.gz')
        risks = set()
        crosses = set()
        grade = set()
        lower_bound = 0
        for n, b in enumerate(t['b']):
            shape = profiles.ring(t, b[4:])
            add_polygon(grid, [shape], 'native')
            # OBB area >= polygon area. Leave 1 m² margin for rounding.
            lower_bound += int(b[1] >= 180 or profiles.area(shape) >= 151)
            left, top, right, bottom = profiles.bounds(shape)
            cx, cz = (left+right)*.5, (top+bottom)*.5
            dx, dz = cx-t['ix']*1000, cz-t['iz']*1000
            if not (-.11 <= dx <= 1000.11 and -.11 <= dz <= 1000.11):
                row['issues'].append('building outside owner ' + str(n))
            for segment, distance in road_grid.distances(shape):
                if distance >= segment.reach:
                    continue
                pair = (segment.way, n)
                tags = road_tags.get(segment.way, {})
                if (tags.get('bridge','no') != 'no' or tags.get('tunnel','no') != 'no'
                        or tags.get('covered') == 'yes'):
                    grade.add(pair)
                    continue
                risks.add(pair)
                if distance < .001:
                    crosses.add(pair)
        row.update(clipPairs=len(risks), centerlinePairs=len(crosses),
                   gradeOrPassagePairs=len(grade), hlodLowerBound=lower_bound)
        if lower_bound > row['hlod']:
            row['issues'].append('HLD2 below large/tall lower bound')
        for name in ('clipPairs','centerlinePairs','gradeOrPassagePairs','hlodLowerBound'):
            totals[name] += row[name]
        if key in samples:
            name = PILOTS[key]
            pilots[name] = profiles.measure(*samples[key], configs[name], road_grid)
            if road_tags:
                ways = set(samples[key][1]['ri'])
                pilots[name]['osmRoadTags'] = {
                    'ways': len(ways), 'matched': sum(w in road_tags for w in ways),
                    **{tag: sum(tag in road_tags.get(w,{}) for w in ways)
                       for tag in ('sidewalk','width','lanes','surface','bridge','tunnel')}
                }
    native = dict(totals=totals, tileCount=len(rows), streetOwners=len(street_owners),
                  roadAlignment=residuals(distances, missed) if controls else None,
                  ownersWithBuildings=sum(n > 0 for n in owners.values()), hlodOwners=len(far),
                  builtOwnersWithoutHlod=sum(n > 0 and k not in far for k, n in owners.items()),
                  nativeCompoundCount=frames['compounds']['stats']['compounds'],
                  nativeLifeTiles=len(frames['life']['tiles']), r6WaterOwners=len(water),
                  inactiveCompoundFiles=sum(k.startswith('city/compounds/') and '/index.' not in k
                                              for k in d.table) if not frames['compounds']['stats']['compounds'] else None,
                  issueOwners={key: r['issues'] for key, r in rows.items() if r['issues']},
                  signedStats=index['stats'], signedSources=index['sources'])
    return native, rows, pilots


# Primary labels are mutually exclusive. Measurements and flags remain independent.
LABELS = {
    'footprint': ('#335265', '含建筑轮廓'),
    'water': ('#91c8dd', '水面候选'),
    'wetland': ('#4fabb3', '潮滩、岸滩或湿地'),
    'open_space': ('#bdcd65', '公园或运动场'),
    'vegetation': ('#cee0c8', '林地、草地'),
    'cultivation': ('#e6ddb0', '耕种地块'),
    'works': ('#ba926f', '施工、待建地块'),
    'bare': ('#d4c7ae', '裸地或稀疏植被'),
    'transport': ('#8d96ab', '道路或航空设施'),
    'osm_conflict': ('#9c2455', 'OSM 轮廓差异'),
    'model_conflict': ('#d1443b', '模型轮廓差异'),
    'built_signal': ('#f08835', '建成信号待查'),
    'edge': ('#e3e4df', '工作界残格'),
    'uncertain': ('#b8baba', '判据不足'),
    'source_error': ('#572a83', '交付异常'),
}
REVIEW = {'osm_conflict', 'model_conflict', 'built_signal'}


def classify(c, total, error=False):
    """Return a screening hypothesis and source grade, never an infill decision."""
    if error:
        return 'source_error', 'unknown'
    if c['native'] >= 12:
        return 'footprint', 'C'
    if total is not None and total < 62:
        return 'edge', 'unknown'
    if c['osmBuilding'] >= 24:
        return 'osm_conflict', 'B'
    if c['model'] >= 72:
        return 'model_conflict', 'C'
    denom = total or 1
    if c['tidal'] >= 1000 or c['shore'] >= 2000 or c['wetland'] >= 2500:
        return 'wetland', 'B'
    if c['wetPx'] + c['mangrovePx'] >= .4*denom:
        return 'wetland', 'C'
    if max(c['osmWater'], c['coastWater'], c['nativeWater']) >= 5000:
        return 'water', 'B' if c['osmWater'] >= 5000 else 'C'
    if c['waterPx'] >= .5*denom:
        return 'water', 'C'
    if c['parkSport'] >= 1500:
        return 'open_space', 'B'
    if c['aviation'] >= 2500:
        return 'transport', 'B'
    if c['works'] >= 2000:
        return 'works', 'B'
    if c['roadAreaProxy'] >= 1500:
        return 'transport', 'D'
    if c['builtPx'] >= .35*denom:
        return 'built_signal', 'C'
    if c['cultivation'] >= 5000 or c['cropPx'] >= .5*denom:
        return 'cultivation', 'B' if c['cultivation'] >= 5000 else 'C'
    if max(c['nativeGreen'], c['osmGreen']) >= 5000:
        return 'vegetation', 'B' if c['osmGreen'] >= 5000 else 'C'
    if c['treePx'] + c['grassPx'] + c['shrubPx'] >= .5*denom:
        return 'vegetation', 'C'
    if c['barePx'] >= .5*denom:
        return 'bare', 'C'
    return 'uncertain', 'unknown'


def groups(marked):
    """Four-neighbour components in global grid space, including negative owners."""
    pending = set(marked)
    for start in sorted(marked):
        if start not in pending:
            continue
        pending.remove(start)
        found = [start]
        for x, z in found:
            for q in ((x-1,z), (x+1,z), (x,z-1), (x,z+1)):
                if q in pending:
                    pending.remove(q)
                    found.append(q)
        yield found


def sample(point, grid, statuses, rows):
    x, z = point
    c = grid[point]
    xx, zz = cell_center(x, z)
    return {
        'cell': [x, z], 'tile': cell_key(x,z), 'indexed': cell_key(x,z) in rows,
        'worldXZ': [xx,zz], 'lonLat': [round(v, 7) for v in ingest.lonlat(xx, zz)],
        'label': statuses[point][0], 'grade': statuses[point][1],
        'observations': {k: round(v, 1) for k, v in c.items() if v},
    }


def aggregate(grid, rows, with_atlas):
    by_tile = defaultdict(Counter)
    by_district = defaultdict(Counter)
    grades, counts, flags = Counter(), Counter(), Counter()
    if not with_atlas:
        for key in rows:
            i, j = map(int, key.split('_'))
            for x in range(i*N, (i+1)*N):
                for z in range(j*N, (j+1)*N):
                    grid.setdefault((x,z), Counter())
    statuses = {}
    for point, c in grid.items():
        key = cell_key(*point)
        pixels = sum(c[d] for d in DISTRICTS) if with_atlas else None
        if (with_atlas and not pixels) or (not with_atlas and key not in rows):
            continue
        kind, grade = classify(c, pixels, key in rows and rows[key]['issues'])
        statuses[point] = kind, grade
        by_tile[key][kind] += 1
        if with_atlas:
            district = max(DISTRICTS, key=lambda d: c[d])
            by_district[district][kind] += 1
        counts[kind] += 1
        grades[grade] += 1
        if key not in rows:
            flags['outsideOwnerIndex'] += 1
            if kind in REVIEW:
                flags['outsideOwnerIndexReview'] += 1
        if kind in REVIEW and with_atlas:
            if 'ghs2020' not in c:
                flags['reviewGhsMissing'] += 1
            elif c['ghs2020'] >= 1000:
                flags['reviewWithGhs1000'] += 1
            elif c['ghs2020'] == 0:
                flags['reviewWithGhsZero'] += 1
        if c['parcel'] >= 1000:
            flags['parcelCells'] += 1
            if c['gatePoints'] > 0:
                flags['parcelCellsWithMappedGatePoint'] += 1
        if c['native'] >= 12 and key in rows and not rows[key]['indexedBuildings']:
            flags['spilloverFootprintInEmptyOwner'] += 1
    clusters = []
    high = set()
    for comp in groups({q for q, status in statuses.items() if status[0] in REVIEW}):
        count = Counter(statuses[p][0] for p in comp)
        support = sum(grid[p]['ghs2020'] >= 1000 for p in comp)
        priority = 'P1' if count['osm_conflict'] or (len(comp) >= 4 and support) else 'P2'
        if priority == 'P1':
            high.update(comp)
        keyset = sorted({cell_key(*q) for q in comp})
        # Select a member, not a bounding-box centre that could be a water hole.
        cx = sum(x for x,z in comp)/len(comp)
        cz = sum(z for x,z in comp)/len(comp)
        spot = min(comp, key=lambda p: ((p[0]-cx)**2 + (p[1]-cz)**2, p))
        clusters.append(dict(priority=priority, cells=len(comp), tiles=keyset, counts=count, ghs1000=support,
                             sample=sample(spot, grid, statuses, rows)))
    clusters.sort(key=lambda g: (g['priority'], -g['cells'], g['sample']['cell']))
    priority = Counter()
    chosen = Counter()
    high_tiles = {cell_key(*p) for p in high}
    for key, row in rows.items():
        mix = row['cells'] = by_tile[key]
        review = sum(mix[label] for label in REVIEW)
        if row['issues']:
            level, label = 'P0', 'delivery_or_index'
        elif key in high_tiles:
            level, label = 'P1', 'review_cluster_or_osm'
        elif (row.get('roadAlignment', {}).get('over1m')
              or row.get('roadAlignment', {}).get('unmatchedSegments')):
            level, label = 'P2', 'review_road_coordinates'
        elif row['centerlinePairs']:
            level, label = 'P2', 'review_centerline'
        elif review:
            level, label = 'P2', 'review_isolated'
        elif row['clipPairs']:
            level, label = 'P2', 'review_corridor'
        elif row['indexedBuildings'] == 0:
            level, label = 'P3', 'no_owner_buildings'
        elif row['segments'] == 0:
            level, label = 'P3', 'no_owner_roads'
        else:
            level, label = 'P3', 'other'
        row.update(priority=level, classification=label)
        priority[level] += 1
        chosen[label] += 1
    return dict(cellSizeM=CELL, cellCount=len(statuses), counts=counts,
                sourceGrades=grades, districtCellCounts=by_district, flags=flags,
                priorityByIndexedOwner=priority, primaryByIndexedOwner=chosen,
                reviewClusters=len(clusters), clusterPriorities=Counter(g['priority'] for g in clusters),
                largestReviewClusters=clusters[:8]), statuses, clusters


def _paths(values, left, top):
    """Compact horizontal runs; one vector grid coordinate per source cell."""
    by_label = defaultdict(list)
    previous = None
    for z, x in sorted((z, x) for x, z in values):
        label = values[x,z]
        if previous is not None and (z != prev_z or x != end or label != previous):
            by_label[previous].append(f'M{start-left} {prev_z-top}h{end-start}v1H{start-left}Z')
            previous = None
        if previous is None:
            start, prev_z, previous = x, z, label
        end = x+1
    if previous is not None:
        by_label[previous].append(f'M{start-left} {prev_z-top}h{end-start}v1H{start-left}Z')
    return by_label


def map_svg(report, rows, statuses):
    """Static, self-contained map. No JS, images, remote tiles or system paths."""
    geo = report['screen']
    atlas_used = bool(report['atlas'])
    total = report['native']['totals']
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" width="1620" height="1480" viewBox="0 0 1620 1480">',
             '<title>海口 · 8815 空地与建筑覆盖筛查</title>',
             '<rect width="1620" height="1480" fill="#f8f8f3"/>',
             '<g font-family="PingFang SC, Noto Sans CJK SC, sans-serif" fill="#193540">']
    def text(x, y, label, size=18, weight=400, color='#193540', end=False):
        align = 'end' if end else 'start'
        parts.append(f'<text x="{x}" y="{y}" text-anchor="{align}" font-size="{size}" '
                     f'font-weight="{weight}" fill="{color}">{escape(str(label))}</text>')

    def rect(x, y, w, h, color):
        parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{color}"/>')

    def draw(values, x, y, scale, palette):
        (x0,z0,x1,z1) = profiles.bounds(list(values.keys()))
        parts.append(f'<g transform="translate({x} {y}) scale({scale})" shape-rendering="crispEdges">')
        for label, paths in _paths(values, x0, z0).items():
            parts.append(f'<path fill="{palette[label][0]}" d="{"".join(paths)}"/>')
        parts.append('</g>')
        return x0, z0

    text(48, 55, 'PROJECT REALITY    /    8815 NATIVE    ·    VOID', 19, 600, '#457b77')
    text(48, 119, '海口空地与建筑覆盖筛查', 47, 650)
    text(1012, 73, f'{geo["cellCount"]:,} 个 100 米网格', 26, 600, end=True)
    text(1012, 112, '按 OSM 工作界归格，含近岸水面' if atlas_used else '仅原生索引，未载入 Atlas', 18, end=True)
    text(1080, 65, f'{len(rows):,} 个原生瓦片', 23, 600)
    text(1080, 102, f'{total["indexedBuildings"]:,} 条建筑记录    /    {total["segments"]:,} 个路段', 18)
    rect(48, 146, 1522, 2, '#cee0df')
    left, top, right, bottom = profiles.bounds(list(statuses.keys()))
    scale = min(970/(right-left+1), 997/(bottom-top+1))
    x0, z0 = draw({p: l for p, (l,g) in statuses.items()}, 48, 178, scale, LABELS)
    # Keep numbered review centres distinct from the three pilot grids below.
    for n, cluster in enumerate(geo['largestReviewClusters'][:3], 1):
        xc, zc = cluster['sample']['cell']
        x, y = 48+(xc+.5-x0)*scale, 178+(zc+.5-z0)*scale
        dx, dy = [(22,-31),(-42,-23),(34,22)][n-1]
        parts.append(f'<circle cx="{x}" cy="{y}" r="6" stroke="#fff" stroke-width="2" fill="#9c2455"/>')
        parts.append(f'<path d="M{x} {y}l{dx} {dy}" fill="none" stroke="#9c2455" stroke-width="1.6"/>')
        parts.append(f'<circle cx="{x+dx}" cy="{y+dy}" r="14" fill="#9c2455"/>')
        text(x+dx-5,y+dy+6,n,17,650,'white')
    rect(50, 1127, 50*scale, 4, '#193540')
    rect(50, 1121, 2, 10, '#193540')
    rect(48+50*scale, 1121, 2, 10, '#193540')
    text(50, 1157, '5 km  ·  北向上', 16)
    text(1080, 199, '网格主要证据', 22, 600)
    text(1568, 199, '格数', 17, 500, end=True)
    y = 238
    for key in ('osm_conflict','model_conflict','built_signal','footprint','water','wetland',
                'open_space','vegetation','cultivation','works','bare','transport','edge',
                'uncertain','source_error'):
        color, label = LABELS[key]
        rect(1080, y-15, 23, 16, color)
        text(1117, y, label, 17)
        text(1568, y, f"{geo['counts'][key]:,}", 18, 550, end=True)
        y += 30
    rect(1080, 694, 488, 1, '#cee0df')
    text(1080, 737, '待核连片  /  按优先级与格数排序', 20, 600)
    for i, group in enumerate(geo['largestReviewClusters'][:3]):
        s = group['sample']
        text(1080, 779+34*i, f"{i+1}     {s['tile']}    ·    {group['cells']} 格", 18, 550)
        text(1568, 779+34*i, f"X, Z (m)    {s['worldXZ'][0]:.0f}, {s['worldXZ'][1]:.0f}", 16, end=True)
    rect(1080, 878, 488, 1, '#cee0df')
    text(1080, 921, '原生瓦片排查顺序', 20, 600)
    priorities = {'P0': ('#572a83','索引或交付异常'), 'P1': ('#a63742','跨源连片或 OSM 差异'),
                  'P2': ('#eba856','孤立信号或道路冲突'), 'P3': ('#d7e1dd','其余瓦片')}
    v = {tuple(map(int, k.split('_'))): r['priority'] for k, r in rows.items()}
    draw(v, 1080, 949, 3.15, priorities)
    for i, (p,(color, label)) in enumerate(priorities.items()):
        rect(1310, 968+44*i, 17, 16, color)
        text(1342, 982+44*i, f'{p}   {label}', 15)
        text(1568, 982+44*i, f'{geo["priorityByIndexedOwner"][p]:,}', 16, 600, end=True)
    rect(48,1186,1522,1,'#cee0df')
    for n, (key, name) in enumerate(PILOTS.items()):
        tx, tz = map(int, key.split('_'))
        x = 48 + n*517
        row = rows[key]
        for a in range(N):
            for b in range(N):
                kind = statuses.get((tx*N+a, tz*N+b), (None,))[0]
                if kind:
                    rect(x+12*a,1212+12*b,11.8,11.8,LABELS[kind][0])
        text(x+146, 1237, f'{PILOT_TITLES[name]}   {key}', 21, 600)
        text(x+146, 1276, f'{row["indexedBuildings"]} 条建筑  /  {row["hlod"]} 个远景盒', 17)
        text(x+146, 1313, f'{row["cells"]["built_signal"]} 格建成信号  /  {row.get("centerlinePairs","—")} 对轴线交叠', 16)
    text(48, 1365, f'版本 {REV}   ·   100 米网格只供复核。建成信号含铺装与道路，不能推定有楼。未验证实际渲染、通行或现场用途。', 17, 500)
    for i,line in enumerate(report['credits']):
        text(48, 1390+16*i, line, 12, 400, '#51646a')
    parts.append('</g></svg>')
    return '\n'.join(parts)+'\n'


def model_checks(reader, statuses, buildings, rows, root, receipts, shards):
    """Trace opposing footprint fragments without treating overlaps as a causal proof.

    real_shell uses the candidate bbox centre in UTM 49N. Repeat that test in
    the client frame only as an approximation and measure the nearest native
    footprint independently. A shared centre is weaker than a matching shape.
    """
    wanted = {p for p, (label, _) in statuses.items() if label == 'model_conflict'}
    if not wanted:
        return []
    result = []
    for rel, cells in sorted(shards.items()):
        if not cells & wanted:
            continue
        payload = checked((root/rel).read_bytes(), receipts[rel], rel)
        for line in gzip.decompress(payload).splitlines():
            feature = json.loads(line)
            rings = [[ingest.wgs(*p) for p in ring] for ring in feature['geometry']['coordinates']]
            if profiles.area(rings[0]) < 12:
                continue
            touched = [p for p, a in portions(rings) if p in wanted and a > .001]
            if not touched:
                continue
            x0,z0,x1,z1 = profiles.bounds(rings[0])
            q = ((x0+x1)*.5, (z0+z1)*.5)
            hosts = sorted({ref for (ref, _), (_, geometry) in buildings.items()
                            if profiles.ring_distance(geometry[0], q, q) < .01
                            and all(profiles.ring_distance(h, q, q) > .01 for h in geometry[1:])})
            key = ingest.tile(*q)
            nearest, row = None, None
            if key in rows and not rows[key]['issues']:
                t = reader.get(f'city/tiles/{key}.bin.gz')
                nearest, row = min(((profiles.ring_distance(profiles.ring(t, b[4:]),q,q),i)
                                   for i, b in enumerate(t['b'])), default=(None, None))
            result.append(dict(model=feature['id'], cells=touched, hosts=hosts, owner=key,
                               nearestNativeRow=row,
                               centreDistanceM=round(nearest,3) if nearest is not None else None,
                               inference=('check_osm_substitution'
                                          if hosts and nearest is not None and nearest <= .75
                                          else 'unresolved')))
    return result


def part_checks(reader, statuses, buildings, rows):
    """Trace missing footprint fragments to nearby parts, without inferring parentage."""
    wanted = {q for q, (kind, _) in statuses.items() if kind == 'osm_conflict'}
    if not wanted:
        return []
    result = []
    parts = [(pid, rings[0]) for (pid, _), (kind, rings) in buildings.items() if kind == 'osmPart']
    for (parent, _), (kind, rings) in sorted(buildings.items()):
        if kind != 'osmBuilding' or profiles.area(rings[0]) < 12:
            continue
        touched = [p for p, a in portions(rings) if p in wanted and a > .001]
        if not touched:
            continue
        matches = []
        for pid, points in parts:
            x1, z1, x2, z2 = profiles.bounds(points)
            q = ((x1+x2)/2, (z1+z2)/2)
            if (profiles.ring_distance(rings[0], q, q) > .01
                    or any(profiles.ring_distance(r,q,q) <= .01 for r in rings[1:])):
                continue
            key = ingest.tile(*q)
            if key not in rows or rows[key]['issues']:
                continue
            t = reader.get(f'city/tiles/{key}.bin.gz')
            for n, b in enumerate(t['b']):
                shape = profiles.ring(t, b[4:])
                if max(abs(a-bb) for a,bb in zip(profiles.bounds(shape),(x1,z1,x2,z2))) > .75:
                    continue
                def distance(a, b):
                    return max(min(profiles._point_distance(pt,u,v) for u,v in zip(b,b[1:]+b[:1]))
                               for pt in a)
                delta = max(distance(points,shape),distance(shape,points))
                if delta <= .75:
                    matches.append(dict(part=pid, owner=key, row=n, deviationM=round(delta,3)))
        result.append(dict(parent=parent, cells=touched, candidateParts=matches,
                           inference='check_partial_part_replacement' if matches else 'unresolved'))
    return result


def audit(preview, atlas_root=None):
    grid = defaultdict(Counter)
    source, tagged, road_tags, receipts, buildings, controls = {}, {}, {}, {}, {}, {}
    if atlas_root:
        source, tagged, road_tags, receipts, buildings, shards, controls = atlas(atlas_root, grid)
    d = Delivery(preview)
    try:
        native, rows, pilots = scan_native(d, grid, road_tags, controls)
        screen, statuses, clusters = aggregate(grid, rows, bool(atlas_root))
        if atlas_root:
            screen['partChecks'] = part_checks(d, statuses, buildings, rows)
            screen['modelChecks'] = model_checks(d, statuses, buildings, rows, atlas_root,
                                                  receipts, shards)
    finally:
        d.z.close()
    for name, pilot in pilots.items():
        key = pilot['owner']
        pilot['diagnostic'] = rows[key]
        if atlas_root:
            i,j = map(int, key.split('_'))
            cells = [grid[x,z] for x in range(i*N, i*N+N) for z in range(j*N, j*N+N)
                     if (x,z) in statuses]
            pilot['atlasTagCounts'] = tagged.get(key, {})
            pilot['ghsCentreM2'] = {year: profiles.quantiles(c['ghs'+year] for c in cells
                                                             if 'ghs'+year in c)
                                    for year in ('1990','2000','2015','2020','NRES2020')}
            pilot['worldcoverPixels'] = dict(sum((Counter({k:v for k,v in c.items() if k.endswith('Px')})
                                                   for c in cells), Counter()))
    report = dict(schema='hainan.reality.void.v2', revision=REV, origin=ingest.ORIGIN,
                  unit='m', axis='X east, Z south', overlay=OVERLAY, transport=TRANSPORT,
                  r6Water=R6, native=native, atlas=source, screen=screen, pilots=pilots,
                  credits=CREDIT if atlas_root else CREDIT[:2],
                  limits=['static screening only', 'no field confirmation', 'no runtime visibility result',
                          'no imputed geometry', 'native pre-Genesis rows with reviewed R6 water only'])
    return report, rows, statuses, clusters, receipts, grid


def external(path):
    if HERE.parent in (path.resolve(), *path.resolve().parents):
        raise ValueError('keep high-resolution diagnostic derivatives outside Git')
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--preview', required=True, type=Path, help='External Hainan-8815-Preview.* directory')
    parser.add_argument('--atlas', type=Path, help='Pinned Reality Atlas data/haikou folder')
    parser.add_argument('--out', type=Path, required=True, help='Small aggregate diagnosis JSON')
    parser.add_argument('--details', type=Path, help='External owner, cluster and review-cell JSON')
    parser.add_argument('--svg', type=Path, help='External coverage map with priority inset')
    opt = parser.parse_args()
    report, rows, statuses, clusters, receipts, grid = audit(opt.preview, opt.atlas)
    if opt.svg:
        external(opt.svg).write_text(map_svg(report, rows, statuses), encoding='utf-8')
    if opt.details:
        cells = [sample(p, grid, statuses, rows) for p in sorted(statuses)
                 if statuses[p][0] in REVIEW]
        ingest.dump(external(opt.details),
                    dict(schema='hainan.reality.void.details.v2', revision=REV, tiles=rows,
                         reviewCells=cells, clusters=clusters, inputs=receipts, credits=report['credits']))
    opt.out.parent.mkdir(parents=True, exist_ok=True)
    stamp = ingest.dump(opt.out, report)
    print(json.dumps(dict(sha256=stamp, owners=len(rows), cells=len(statuses), clusters=len(clusters),
                          issues=len(report['native']['issueOwners']), counts=report['screen']['counts']),
                     ensure_ascii=False))
    if report['native']['issueOwners']:
        raise SystemExit('native delivery issues detected, see report')


if __name__ == '__main__':
    main()
