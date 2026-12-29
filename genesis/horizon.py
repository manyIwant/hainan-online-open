"""Small, opt-in HLD2 additions for Haikou. The signed source stays immutable.

Format: team haikou-online/pipeline/hlod.py and 8815 Kh1. Only the existing
Genesis building and style rows are used. Coordinates below are in decimetres.
"""
import gzip
import json
import math
import os
import struct

from .mount import BINARY, REV, SCRIPT, digest, encode
from .rules import _distance, _pairs, _wet

REL = 'city/hlod-compact.bin.gz'
SOURCE = '39987e31de562b13505cb82914ea67dfd07859eb033555b0d0b9c087cb3258d2'
# Digests of [b,r,a,w,g], after mounting R6 water. Bind to these pilots only.
PROTECTED = {
    '-4_3': 'ebf4258125758ccc9223b2fb3a6b157b059f8dd37e17aae5704883949b9259ed',
    '-6_-4': '1a0cb1fab47b46b88d005252e89d971c0e7dd53d8a752f0c64206b5d88852c16',
    '-8_-3': 'e99a6dacff97ac372be2943651da532ec6dfec6c71a11991473a526611a4606f',
}
MAX_PER_TILE = 96


def _corners(record):
    x, z, ux, uz, vx, vz = record[:6]
    return [(x,z), (x+ux,z+uz), (x+ux+vx,z+uz+vz), (x+vx,z+vz)]


def _overlap(a, b):
    # Separating axes for the two convex footprints, including rotated boxes.
    for p in (a,b):
        for (x,z),(u,v) in zip(p,p[1:]+p[:1]):
            nx, nz = z-v, u-x
            aa = [i*nx+j*nz for i,j in a]
            bb = [i*nx+j*nz for i,j in b]
            if max(aa) < min(bb) or max(bb) < min(aa):
                return False
    return True


def _proxy(row):
    if len(row) != 12 or row[0] != 0 or not 80 <= row[1] < 180:
        return None
    pts = _pairs(row[4:])
    p, a, c, b = pts
    ux, uz = a[0]-p[0], a[1]-p[1]
    vx, vz = b[0]-p[0], b[1]-p[1]
    area = ux*vz-uz*vx
    if area < 0:
        pts.reverse()
        ux, uz, vx, vz, area = vx, vz, ux, uz, -area
    # The native build already retains large or tall proxies. Fit only
    # approximately rectangular footprints, not irregular roofs or courtyards.
    if (not 5000 <= area < 14500 or abs(ux*vx+uz*vz) > area*.04 or
            min(math.hypot(ux,uz),math.hypot(vx,vz)) < 40 or
            math.hypot(p[0]+ux+vx-c[0],p[1]+uz+vz-c[1]) > 3):
        return None
    record = (round(p[0]+.03*(ux+vx)), round(p[1]+.03*(uz+vz)),
              round(.94*ux), round(.94*uz), round(.94*vx), round(.94*vz), row[1])
    # Quantization must never let a proxy extend beyond the native building.
    for x,z in _corners(record):
        if not 40 <= x <= 9960 or not 40 <= z <= 9960:
            return None
        if any((v-i)*(z-j) < (w-j)*(x-i) for (i,j),(v,w) in zip(pts,pts[1:]+pts[:1])):
            return None
    return record


def _additions(tile, styles, existing):
    water = [_pairs(p[0]) for p in tile['w']]
    water.extend(_pairs(a[2]) for a in tile['a'] if a[0] == 1)
    footprints = [_corners(r) for r in existing]
    candidates = []
    for i, row in enumerate(tile['b']):
        r = _proxy(row)
        if r:
            score = (r[2]*r[5]-r[3]*r[4])*r[6]
            candidates.append((-score,i,r))
    added, rows = [], []
    for _,i,r in sorted(candidates):
        poly = _corners(r)
        x,z = (poly[0][0]+poly[2][0])/2, (poly[0][1]+poly[2][1])/2
        radius = max(math.hypot(u-x,v-z) for u,v in poly)
        if any(_wet(x,z,ring) or any(_distance(x,z,*a,*b) <= radius+10
               for a,b in zip(ring,ring[1:]+ring[:1])) for ring in water):
            continue
        if any(_distance(x,z,ax,az,bx,bz) <= radius+width/2+10
               for _,width,_,ax,az,_,bx,bz,_ in tile['r']):
            continue
        if any(_overlap(poly,old) for old in footprints):
            continue
        palette = styles['b'][4*i+1]
        wall = styles['p'][palette][0]
        # Wall sRGB to a linear colour approximation for HLD2 vertex data.
        rgb = tuple(round(255*((wall >> shift & 255)/255)**2.2) for shift in (16,8,0))
        added.append((*r,*rgb,128))
        rows.append(i)
        footprints.append(poly)
        if len(added) >= MAX_PER_TILE:
            break
    return added, rows


def _columns(data):
    if data[:4] != b'HLD2':
        raise ValueError('unknown HLOD format')
    n, = struct.unpack_from('<I',data,4)
    meta = json.loads(data[8:8+n])
    start, count = 8+n+(-n)%4, meta['totalBoxes']
    if (meta['revision'] != REV or meta['tileSize'] != 1000 or
            sum(e['count'] for e in meta['tiles']) != count or
            any(e['kind'] or e['faces'] != e['count']*30 for e in meta['tiles']) or
            len(data) != start+count*18+(-count*18)%4):
        raise ValueError('unexpected HLOD directory')
    cols = []
    for size in [2]*7+[1]*4:
        end = start + size*count
        cols.append(data[start:end])
        start = end
    return meta,cols


def upgrade(original, owners):
    """Append a bounded set of new entries to each selected column, never replace geometry."""
    if digest(original) != SOURCE or not owners or not owners.keys() <= PROTECTED.keys():
        raise ValueError('unsupported HLOD source or owner')
    meta,cols = _columns(gzip.decompress(original))
    offsets, additions, receipt = [], [], {}
    offset = 0
    for entry in meta['tiles']:
        key = entry['key']
        offset += entry['count']
        if key not in owners:
            continue
        tile, styles = owners[key]
        if (key in receipt or key != f"{tile['ix']}_{tile['iz']}" or
                digest(encode([tile[k] for k in ('b','r','a','w','g')])) != PROTECTED[key]):
            raise ValueError('unreviewed tile or R6 water mismatch '+key)
        old = [struct.unpack_from('<' + str(entry['count'])+'h', col,
               (offset-entry['count'])*2) for col in cols[:7]]
        add, rows = _additions(tile, styles, zip(*old))
        receipt[key] = {'base':entry['count'], 'added':len(add), 'buildingRows':rows}
        entry['count'] += len(add)
        entry['faces'] = entry['count']*30
        if entry['count']*8 > 65536:
            raise ValueError('native uint16 index limit')
        offsets.append(offset)
        additions.append(add)
    if receipt.keys() != owners.keys():
        raise ValueError('missing owner from HLOD directory')
    meta['totalBoxes'] += sum(map(len,additions))
    meta['generator'] += ' + Haikou Genesis Horizon v1'
    head = encode(meta)
    out = bytearray(b'HLD2' + struct.pack('<I',len(head)) + head)
    out.extend(bytes(-len(out)%4))
    for j,col in enumerate(cols):
        start = 0
        fmt = '<h' if j<7 else '<B'
        for offset,add in zip(offsets,additions):
            end = offset*struct.calcsize(fmt)
            out.extend(col[start:end])
            for record in add:
                out.extend(struct.pack(fmt,record[j]))
            start = end
        out.extend(col[start:])
    out.extend(bytes(-len(out)%4))
    return gzip.compress(bytes(out),compresslevel=6,mtime=0), receipt


def mount_hlod(view, routes):
    if os.environ.get('GENESIS_HLOD', '1') == '0':
        return routes
    from mount_material import split, read
    assets, collision = split(routes[SCRIPT][0])
    if assets[REL][0] != SOURCE:
        raise ValueError('unexpected existing HLOD patch')
    source = read(view,'game/assets/public/'+SOURCE+'/'+REL,SOURCE,800000)
    def mounted(rel):
        sha,size = assets[rel]
        payload = routes['/assets/public/'+sha+'/'+rel][0]
        if len(payload) != size or digest(payload) != sha:
            raise ValueError('changed Genesis input '+rel)
        return json.loads(gzip.decompress(payload))
    selection = json.loads(routes['/__genesis/report.json'][0])
    inputs = {}
    for info in selection.values():
        key = info['owner']
        inputs[key] = (mounted(f'city/tiles/{key}.bin.gz'),mounted(f'city/styles/{key}.bin.gz'))
    result, receipt = upgrade(source,inputs)
    sha = digest(result)
    changed = dict(routes)
    assets[REL] = [sha,len(result)]
    changed['/assets/public/'+sha+'/'+REL] = (result,BINARY)
    changed[SCRIPT] = (b'export const publicAssets='+encode(assets)+
                       b';\nexport const collisionDelivery='+collision+b';\n',routes[SCRIPT][1])
    report = {'revision':REV,'source':SOURCE,'sha256':sha,'bytes':len(result),'tiles':receipt}
    changed['/__genesis/hlod.json'] = (encode(report),'application/json')
    return changed


def _self_test(preview, compiled):
    """Check real pinned data, hash binding, determinism, and every HLD2 prefix."""
    from contextlib import contextmanager
    from io import BytesIO
    from unittest.mock import patch
    from mount_material import split
    source = (preview/'8814-verified-for-preview/game/assets/public'/SOURCE/REL).read_bytes()
    assets = {REL:[SOURCE,len(source)]}
    routes, owners, proof = {}, {}, {}
    for key in PROTECTED:
        rows = []
        for family in ('tiles','styles'):
            rel = f'city/{family}/{key}.bin.gz'
            raw = (compiled/rel).read_bytes()
            assets[rel] = [digest(raw),len(raw)]
            routes['/assets/public/'+digest(raw)+'/'+rel] = (raw,BINARY)
            rows.append(json.loads(gzip.decompress(raw)))
        owners[key] = rows
        proof[key] = {'owner':key}
    collision = b'{"test":"opaque-delivery"}'
    routes[SCRIPT] = (b'export const publicAssets='+encode(assets)+
                      b';\nexport const collisionDelivery='+collision+b';\n','text/javascript')
    routes['/__genesis/report.json'] = (encode(proof),'application/json')

    class View:
        @contextmanager
        def resource(self,path):
            if path != f'game/assets/public/{SOURCE}/{REL}':
                raise ValueError('unexpected native read '+path)
            yield BytesIO(source),(SOURCE,len(source))
    with patch.dict(os.environ, {'GENESIS_HLOD':'0'}):
        if mount_hlod(View(), routes) is not routes:
            raise ValueError('disabled mode changed transport')
    with patch.dict(os.environ, {'GENESIS_HLOD':'1'}):
        changed = mount_hlod(View(), routes)
    public, preserved = split(changed[SCRIPT][0])
    sha, size = public.pop(REL)
    assets.pop(REL)
    if public != assets or collision != preserved:
        raise ValueError('other delivery entries changed')
    blob = changed[f'/assets/public/{sha}/{REL}'][0]
    regenerated,receipt = upgrade(source,owners)
    if not (len(blob)==size and digest(blob)==sha and blob==regenerated):
        raise ValueError('not a deterministic HLD2 mount')
    before,a = _columns(gzip.decompress(source))
    after,b = _columns(gzip.decompress(blob))
    pos, newpos = 0, 0
    if len(before['tiles']) != len(after['tiles']):
        raise ValueError('owner count changed')
    for old,new in zip(before['tiles'],after['tiles']):
        entry = receipt.get(old['key'],{'added':0})
        if old['key'] != new['key'] or new['count']-old['count'] != entry['added']:
            raise ValueError('unapproved HLOD owner')
        for j,(left,right) in enumerate(zip(a,b)):
            step = 2 if j<7 else 1
            if left[pos*step:(pos+old['count'])*step] != right[newpos*step:(newpos+old['count'])*step]:
                raise ValueError('HLOD prefix changed')
        pos += old['count']
        newpos += new['count']
    if {k:v['added'] for k,v in receipt.items()} != {'-4_3':96,'-6_-4':70,'-8_-3':35}:
        raise ValueError('review change in retained boxes')
    first = next(iter(owners))
    single,partial = upgrade(source,{first:owners[first]})
    if not set(partial)=={first} or single==regenerated:
        raise ValueError('invalid partial update')
    owners[first][0]['b'][0][1] += 1
    try:
        upgrade(source,owners)
    except ValueError as exc:
        if 'unreviewed tile' not in str(exc):
            raise
    else:
        raise ValueError('missed geometry drift')
    return {'beforeBoxes':pos,'afterBoxes':newpos,'bytes':size,'sha256':sha,
            'preservedOwners':len(before['tiles']),'incrementBytes':size-len(source)}


if __name__ == '__main__':
    import sys
    from pathlib import Path
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'8815'))
    print(json.dumps(_self_test(Path(os.environ['HAIKOU_8815_HOME']),
                                Path(os.environ['GENESIS_OUTPUT']))))
