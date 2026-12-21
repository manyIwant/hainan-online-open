"""Compare keyed roads and exact quantized footprints against an external 8815 build."""
import argparse
from collections import defaultdict
import gzip
import hashlib
import json
import math
from pathlib import Path
import zipfile
if __package__:
    from .ingest import dump, ORIGIN
else:
    from ingest import dump, ORIGIN


def distance(pt, a, b):
    dx, dz = b[0]-a[0], b[1]-a[1]
    t = ((pt[0]-a[0])*dx+(pt[1]-a[1])*dz)/(dx*dx+dz*dz or 1)
    t = max(0, min(1, t))
    return math.hypot(pt[0]-a[0]-t*dx, pt[1]-a[1]-t*dz)


def canonical(pts):
    # Allow cyclic shifts and reversed winding, but never sort away edge topology.
    return min(seq[i:]+seq[:i] for seq in (pts, pts[::-1]) for i in range(len(pts)))


def quantiles(values):
    a = sorted(values)
    return [round(a[math.ceil(p*len(a))-1],4) for p in (.5,.95,1)] if a else []


def compare(data, tile, streets):
    ox, oz = tile['ix']*1000, tile['iz']*1000
    footprints = defaultdict(list)
    candidates = defaultdict(list)
    def cell(ring):
        return tuple(math.floor(min(axis)/5) for axis in zip(*ring))
    def deviation(a,b):
        return max(min(distance(q,u,v) for u,v in zip(b,b[1:]+b[:1])) for q in a)
    deviations = []
    modeled = []
    for layer in ('buildings','osm_buildings'):
        for row in data[layer]:
            if not row['holes']:
                candidates[cell(row["ring"])].append(row)
                signature = canonical(tuple((round((x-ox)*10),round((z-oz)*10)) for x,z in row['ring']))
                footprints[signature].append(row)
    counts = defaultdict(int)
    heights = []
    for b in tile['b']:
        if b[0]!=0:
            raise ValueError('unsupported multi-ring encoding')
        matches = footprints[canonical(tuple(zip(b[4::2],b[5::2])))]
        pts = [(ox+x/10,oz+z/10) for x,z in zip(b[4::2],b[5::2])]
        cx,cz = cell(pts)
        close = []
        for i in range(cx-1,cx+2):
            for j in range(cz-1,cz+2):
                for row in candidates.get((i,j),[]):
                    other = row['ring']
                    delta = max(deviation(pts,other),deviation(other,pts))
                    if delta <= .75:
                        close.append((row,delta))
        if len(close)==1:
            row,d = close[0]
            deviations.append(d)
            if row.get('height_m') is not None:
                modeled.append(abs(b[1]/10-row['height_m']))
        if len(matches)!=1:
            counts['ambiguous' if matches else 'unmatched']+=1
        elif 'height_basis' in matches[0]:
            counts['globfp']+=1
            heights.append(abs(b[1]/10-matches[0]['height_m']))
        else:
            counts['osm']+=1
    roads = {'osm:'+r['id']:r['points'] for r in data['roads']}
    if len(streets['ri'])!=len(tile['r']):
        raise ValueError('road identity mismatch')
    distances = []
    found = 0
    for r, fid in zip(tile['r'],streets['ri']):
        if fid not in roads:
            continue
        found+=1
        points = roads[fid]
        for x,z in zip(r[3::3],r[4::3]):
            pt = (ox+x/10,oz+z/10)
            distances.append(min(distance(pt,a,b) for a,b in zip(points,points[1:])))
    return dict(near=len(deviations),nearDistM=quantiles(deviations),modeled=len(modeled),modelDiffM=quantiles(modeled),b=len(tile['b']),match=dict(counts),r=len(tile['r']),roadIdsFound=found,
                samples=len(distances),roadDistM=quantiles(distances),heightDeltaM=quantiles(heights))


def run(preview, folder):
    with zipfile.ZipFile(preview/'CONVERGENCE-III-8815-dev-router.private.zip') as archive:
        names = set(archive.namelist())
        script = archive.read('blobs/2fd037321679a71f16877fbf0a5351d88e0819f2fe26d11d9f17f487e1caa908')
        delivery = json.loads(script.split(b'=',1)[1].split(b';')[0])

        def get(path):
            sha, size = delivery[path]
            name = 'blobs/'+sha
            raw = archive.read(name) if name in names else (preview/'8814-verified-for-preview/game/assets/public'/sha/path).read_bytes()
            if hashlib.sha256(raw).hexdigest()!=sha or len(raw)!=size:
                raise ValueError(path)
            return json.loads(gzip.decompress(raw) if raw.startswith(bytes([31,139])) else raw)

        index = get('city/index.bin.gz')
        if index['origin']!={'lon':ORIGIN[0], 'lat':ORIGIN[1]} or index['tileSize']!=1000:
            raise ValueError('wrong coordinate frame')
        report = {}
        for key, stamp in json.loads((folder/'sources.json').read_bytes())['outputs'].items():
            raw = (folder/(key+'.json')).read_bytes()
            if hashlib.sha256(raw).hexdigest()!=stamp:
                raise ValueError(key)
            report[key] = compare(json.loads(raw), get('city/tiles/'+key+'.bin.gz'), get('city/streets/'+key+'.json'))
        dump(folder/'comparison.json',report)
        print(json.dumps(report,ensure_ascii=False))


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--preview',required=True,type=Path)
    p.add_argument('--folder',required=True,type=Path)
    a = p.parse_args()
    run(a.preview,a.folder)
