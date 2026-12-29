"""Derive a long westbound test corridor from signed Haikou lanes, without moving any actors."""
from collections import defaultdict
import argparse
import gzip
import hashlib
import json
from math import atan2, dist, pi
from pathlib import Path
import re

REV='648759104e4518b8'
START=('15_11',12,'osm:w945618152')
END=('-27_9',0,'osm:w164352033')
TABLE='assets/delivery-index-a4d5994c55cc8c8a117e94e3.js'


def load(root):
    script=(root/TABLE).read_bytes()
    match=re.fullmatch(rb'export const publicAssets=(.+?);\s*export const collisionDelivery=.+;\s*',script,re.S)
    if not match:
        raise ValueError('invalid asset table')
    assets=json.loads(match[1])

    def read(key):
        digest,length=assets[key]
        if not re.fullmatch('[a-f0-9]{64}',digest):
            raise ValueError('invalid content address')
        raw=(root/'assets/public'/digest/key).read_bytes()
        if len(raw)!=length or hashlib.sha256(raw).hexdigest()!=digest:
            raise ValueError('asset drift '+key)
        return json.loads(gzip.decompress(raw) if raw[:2]==b'\x1f\x8b' else raw)

    if read('city/index.bin.gz')['revision']!=REV or read('city/streets/index.bin.gz')['tileRevision']!=REV:
        raise ValueError('different city')
    for name in sorted(assets):
        match=re.fullmatch(r'city/streets/(-?\d+_-?\d+)\.json',name)
        if not match:
            continue
        key=match[1]
        ix,iz=map(int,key.split('_'))
        # The westbound corridor is confined to this strip in revision 648759104e4518b8.
        if not (-28<=ix<=16 and 4<=iz<=16):
            continue
        tile,street=read('city/tiles/'+key+'.bin.gz'),read(name)
        if (ix,iz,len(street['ri']))!=(tile['ix'],tile['iz'],len(tile['r'])):
            raise ValueError('road ID mismatch')
        for n,(row,way) in enumerate(zip(tile['r'],street['ri'])):
            cls,width,flags,x,z,y,u,v,h=row
            if cls!=1 or flags!=49218 or width<60 or y or h:
                continue
            a,b=[(ix*10000+x)/10,(iz*10000+z)/10],[(ix*10000+u)/10,(iz*10000+v)/10]
            if a!=b:
                yield dict(tile=key,row=n,way=way,a=a,b=b,width=width/10)


def identity(r):
    return r['tile'],r['row'],r['way']


def build(rows):
    def heading(r):
        return atan2(r['b'][1]-r['a'][1],r['b'][0]-r['a'][0])
    start=defaultdict(list)
    initial=None
    for r in rows:
        start[tuple(round(a*10) for a in r['a'])].append(r)
        if identity(r)==START:
            initial=r
    if initial is None:
        raise ValueError('cannot locate reviewed first segment')
    r=initial
    visited=set()
    road=[]
    station=0
    while identity(r) not in visited:
        road.append(dict(r,station=station))
        station+=dist(r['a'],r['b'])
        visited.add(identity(r))
        if identity(r)==END:
            break
        a=heading(r)
        x,z=(round(v*10) for v in r['b'])
        viable=[]
        for i in range(x-2,x+3):
            for j in range(z-2,z+3):
                for t in start[i,j]:
                    if dist(t['a'],r['b'])>.21:
                        continue
                    delta=abs((heading(t)-a+pi)%(2*pi)-pi)
                    if delta<=.35:
                        viable.append((delta+(.05 if t['way']!=r['way'] else 0),identity(t),t))
        if not viable:
            raise ValueError('unconnected at '+str(identity(r)))
        r=min(viable)[-1]
    if identity(r)!=END or len(road)!=369 or abs(station-45852.13517)>.01:
        raise ValueError('unreviewed route geometry')
    return dict(name='海口高速段西行',revision=REV,segments=road,length=station)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('site',type=Path)
    parser.add_argument('out',type=Path)
    args=parser.parse_args()
    if any(p in args.out.resolve().parents for p in (args.site.resolve(),Path(__file__).resolve().parents[1])):
        raise ValueError('write outside repository and delivery')
    route=build(load(args.site))
    payload=json.dumps(route,ensure_ascii=False,separators=(',',':')).encode()+b'\n'
    with args.out.open('xb') as f:
        f.write(payload)
    print('Route only',len(route['segments']),route['length'],hashlib.sha256(payload).hexdigest())
