"""Read-only audit of compiled 8815 tiles, with optional density-preserving repair proposals."""
from __future__ import annotations

import argparse
from collections import Counter
import gzip
import hashlib
import json
from pathlib import Path
import re
from typing import Iterable

try:
    from .spatial import SpatialWorld, report, repair, tile_world, scan
except ImportError:
    from spatial import SpatialWorld, report, repair, tile_world, scan


def decode(raw):
    if raw[:2] == b"\x1f\x8b":
        raw = gzip.decompress(raw)
    return json.loads(raw)


def read_tile(path):
    value=decode(path.read_bytes())
    if not isinstance(value, dict) or not isinstance(value.get("t"), list):
        raise ValueError(f"not an 8815 tile object: {path}")
    return value


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('x', encoding='utf-8') as f:
        json.dump(value,f,ensure_ascii=False,allow_nan=False,sort_keys=True,separators=(',',':'))
        f.write('\n')


def audit(paths: Iterable[Path], repair_output: Path | None = None,
          generated_start: int | None = None, max_shift_m: float = 8.0) -> dict:
    rows, features = [], []
    if repair_output is not None and generated_start is None:
        raise ValueError('supply the reviewed first generated tree index, native rows are protected')
    for path in paths:
        tile=read_tile(path)
        n=len(tile['t'])//3
        start=generated_start if generated_start is not None else n
        if not 0<=start<=n:
            raise ValueError('invalid generated tree index')
        world=tile_world(tile,generated_tree_indices=range(start,n))
        rows.append({"sha256":hashlib.sha256(path.read_bytes()).hexdigest(),
                     "tile":f"{tile['ix']}_{tile['iz']}","report":report(world)})
        features.extend(world.features)
    world=SpatialWorld(features)
    result={"schema":"hainan.spatial-audit.v2","tiles":rows,"combined":report(world)}
    if repair_output is not None:
        # All supplied neighbours must participate in every proposal, including
        # already relocated trees. The source tiles are never modified.
        _,result['repair']=repair(world,max_shift_m=max_shift_m)
        write_json(repair_output,result)
    return result


def city_screen(root: Path, output: Path):
    """Audit inputs in 1 km buckets. Each pair is visited only in its first shared bucket.

    Raw outlines are candidates. The native worker clips buildings and creates
    additional trees, props and rails after this screen.
    """
    from .mount import SCRIPT, REV
    raw=(root/SCRIPT[1:]).read_bytes()
    match=re.fullmatch(rb'export const publicAssets=(.+?);\s*export const collisionDelivery=.+;\s*',raw,re.S)
    if not match:
        raise ValueError('unexpected asset table')
    table=json.loads(match[1])
    def read(key):
        h,size=table[key]
        if not re.fullmatch('[0-9a-f]{64}',h):
            raise ValueError('malformed digest')
        data=(root/'assets/public'/h/key).read_bytes()
        if len(data)!=size or hashlib.sha256(data).hexdigest()!=h:
            raise ValueError('incorrect delivery identity '+key)
        return decode(data)
    index=read('city/index.bin.gz')
    if index['revision']!=REV or index['tileSize']!=1000:
        raise ValueError('incorrect city frame')
    owners={(x,z):n for x,z,n,*_ in index['tiles']}
    if len(owners)!=2394 or len(owners)!=len(index['tiles']):
        raise ValueError('missing or duplicate owners')
    by_cell={}
    counts=Counter()
    for (x,z),n in sorted(owners.items()):
        tile=read(f'city/tiles/{x}_{z}.bin.gz')
        if (tile['ix'],tile['iz'],len(tile['b']))!=(x,z,n):
            raise ValueError('tile mismatch')
        for feature in tile_world(tile).features:
            counts[feature.kind]+=1
            x0,z0,x1,z1=feature.bounds
            for i in range(int(x0//1000),int(x1//1000)+1):
                for j in range(int(z0//1000),int(z1//1000)+1):
                    by_cell.setdefault((i,j),[]).append(feature)
    hits=Counter()
    seams=Counter()
    errors=0
    samples={}
    for cell in sorted(by_cell):
        world=SpatialWorld(by_cell.pop(cell),cell_size=24.)
        for conflict in scan(world):
            # Lexicographically smallest intersection cell of the two occupancy boxes.
            first=tuple(int(max(i,j)//1000) for i,j in zip(world._bounds[conflict.a][:2],
                                                           world._bounds[conflict.b][:2]))
            if first!=cell:
                continue
            a,ak,_=conflict.a.split(':')
            b,bk,_=conflict.b.split(':')
            key='/'.join([*sorted([ak,bk]),conflict.reason,conflict.severity])
            hits[key]+=1
            errors+=int(conflict.severity=='error')
            if a!=b:
                seams[key]+=1
            if len(samples.setdefault(key,[]))<5:
                samples[key].append(conflict.as_dict())
    result=dict(schema='hainan.spatial-screen.v1',revision=REV,owners=len(owners),
                inputManifestSHA256=hashlib.sha256(raw).hexdigest(),inputs=dict(counts),
                candidateCount=sum(hits.values()),hardCandidates=errors,counts=dict(hits),
                acrossOwners=dict(seams),examples=samples,mutatedOwners=0,
                scope='signed input outlines and explicit points, before native clipping and procedural planting')
    write_json(output,result)
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('tiles',nargs='*',type=Path)
    parser.add_argument('--city',type=Path,help='Read-only audit of an assembled Pages tree')
    parser.add_argument('--out',type=Path,help='New external audit file for --city')
    parser.add_argument('--repair',type=Path,help='New report for selected generated trees only')
    parser.add_argument('--generated-start',type=int)
    parser.add_argument('--max-shift-m',type=float,default=8.0)
    a=parser.parse_args()
    if a.city:
        if a.tiles or a.repair or a.generated_start is not None or not a.out:
            parser.error('--city requires --out and never applies repairs')
        if any(r in a.out.resolve().parents for r in (a.city.resolve(),Path(__file__).resolve().parents[1])):
            parser.error('keep reports outside the repository and the site')
        result=city_screen(a.city,a.out)
        print(json.dumps({k:v for k,v in result.items() if k!='examples'},ensure_ascii=False))
    else:
        if not a.tiles or a.out or (a.repair and a.generated_start is None):
            parser.error('supply tiles, and --generated-start with --repair')
        result=audit(a.tiles,a.repair,a.generated_start,a.max_shift_m)
        print(json.dumps(result if not a.repair else {'path':str(a.repair),
                          'actions':len(result['repair']['actions'])}, ensure_ascii=False))


if __name__=='__main__':
    main()
