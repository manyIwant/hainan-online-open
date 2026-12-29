"""Thin 8815 minimap adapter, shared by Mac and Pages. Geometry comes from active tile rows."""
import gzip
import json
import struct
from pathlib import Path
from pages_audit import sha

ROOT=Path(__file__).resolve().parents[1]
REVIS='648759104e4518b8'
MINI='haikou-ui/components/minimap.js'
GEO='haikou-ui/map-geometry.js'
MODULE='haikou-ui/mini-roads.mjs'
LEVELS={'footway':0,'steps':0,'path':0,'track':0,'service':1,'cycleway':1,'pedestrian':1,
        'residential':2,'unclassified':2,'living_street':2,'tertiary':3,'secondary':4,
        'primary':4,'trunk':5,'motorway':5}


def roads(read):
    ix=read('city/index.bin.gz')
    if ix['revision']!=REVIS or ix['tileSize']!=1000 or len(ix['tiles'])!=2394:
        raise ValueError('unknown Haikou revision')
    overview=read('city/overview-map-roads.bin.gz')['mapRoads']
    ids={r['id']:(n,LEVELS[r['kind']]) for n,r in enumerate(overview)}
    if len(ids)!=len(overview) or len(ids)!=12104:
        raise ValueError('unreviewed road metadata')
    keys=set(read('city/streets/index.bin.gz')['tiles'])
    out=bytearray(8)
    seen=set()
    for x,z,*_ in sorted(ix['tiles']):
        owner=f'{x}_{z}'
        t=read('city/tiles/'+owner+'.bin.gz')
        if (t['ix'],t['iz'])!=(x,z):
            raise ValueError('wrong owner '+owner)
        ri=read('city/streets/'+owner+'.json')['ri'] if owner in keys else []
        if len(t['r'])!=len(ri):
            raise ValueError('misaligned street '+owner)
        for road,source in zip(t['r'],ri):
            _,width,_,ax,az,_,bx,bz,_=road
            ordinal,level=ids[source]
            if not 0<width<256:
                raise ValueError('invalid nominal width')
            # Preserve the signed, tile-local endpoints as integer world decimetres.
            # Segments can extend beyond tile bounds. Do not round or clamp them.
            out.extend(struct.pack('<iihhBBH',10000*x+ax,10000*z+az,bx-ax,bz-az,width,level,ordinal))
            seen.add(source)
    count=(len(out)-8)//16
    if seen!=ids.keys() or count!=92194:
        raise ValueError('incomplete road coverage')
    struct.pack_into('<4sI',out,0,b'HNR1',count)
    return gzip.compress(bytes(out),compresslevel=6,mtime=0)


def patch(raw,geo,packed):
    if (sha(raw)!='758b127fcad4818ff6bb641ad223cc9f5177f92c9fe9b48f81a89e0644ce4023'
        or sha(geo)!='0b668838699445dc29a6f0f56a65708dba7286b94f9fbcb6e88fc1a8cc139038'):
        raise ValueError('review the updated minimap adapter')
    digest=sha(packed)
    filename='roads-'+digest[:16]+'.bin.gz'
    s=raw.decode()
    s="import {drawRoads,loadRoads} from '../mini-roads.mjs';\n"+s
    s=s.replace('  let dpr = 1;', '''  let dpr = 0;
  let nativeRoads = null;
  let disposed = false;''')
    s=s.replace('    if (d !== dpr || canvas.width !== Math.round(SIZE * d)) {',
                '''    if (d !== dpr || canvas.width !== Math.round(SIZE * d) ||
        base.width !== Math.round(BASE * d) || base.height !== Math.round(BASE * d)) {''')
    s=s.replace('    const s = niceScale(view.mpp, 56);', '''    const css = canvas.clientWidth || SIZE;
    const s = niceScale(view.mpp * SIZE / css, css < 176 ? 36 : 54);''')
    s=s.replace('    const r = SIZE / 2 - 12;', '    const r = (canvas.clientWidth || SIZE) / 2 - 12;')
    s=s.replace('    if (!force && pose.x === last.x', '''    resize();
    if (!force && !baseDirty && pose.x === last.x''')
    s=s.replace('Math.abs(angle - last.a) < 0.002', 'Math.abs(pose.viewYaw - last.a) < 0.002')
    s=s.replace('a: angle, m: metres};\n    resize();','a: pose.viewYaw, m: metres};')
    s=s.replace('      const minClass = metres', '''      if (nativeRoads) {
        drawRoads(ctx,view,nativeRoads,toScreen);
      } else {
      const minClass = metres''')
    s=s.replace('      ctx.setLineDash([]);\n    }','      ctx.setLineDash([]);\n      }\n    }')
    s=s.replace('        a.ring.forEach', '        for(const ring of a.rings){\n        ring.forEach')
    s=s.replace('        ctx.closePath(); ctx.fill();', "        ctx.closePath(); } ctx.fill('evenodd');")
    s=s.replace('    baseDirty = true;\n  }\n\n  function zoomLabel', '''    baseDirty = true;
    if (bridge.state.pose) draw(true);
  }

  function zoomLabel''')
    s=s.replace('  return {root, draw, setIndex, destroy() {', '''  const observer = new ResizeObserver(() => { baseDirty = true; draw(true); });
  observer.observe(canvas);
  canvas.dataset.source='overview';
  loadRoads('FILE','HASH').then(roads=>{
    if (disposed) return;
    nativeRoads=roads;
    canvas.dataset.source='8815';
    canvas.dataset.segments=String(roads.count);
    baseDirty=true;
    draw(true);
  }).catch(error=>console.warn('[8815] 小地图暂用概览',error));
  return {root, draw, setIndex, destroy() { disposed=true; observer.disconnect();'''.replace('FILE',filename).replace('HASH',digest))
    geo=geo.decode().replace('ring, box: bbox(ring)','ring, rings:poly, box: bbox(ring)')
    return {MINI:s.encode(),GEO:geo.encode(),MODULE:(ROOT/'pages/mini-roads.mjs').read_bytes(),
            'haikou-ui/'+filename:packed}


def stage(site,assets):
    def read(rel):
        h,n=assets[rel]
        data=(site/'assets/public'/h/rel).read_bytes()
        if len(data)!=n or sha(data)!=h:
            raise ValueError('invalid road data '+rel)
        return json.loads(gzip.decompress(data) if data[:2]==b'\x1f\x8b' else data)
    delivery=patch((site/MINI).read_bytes(),(site/GEO).read_bytes(),roads(read))
    for key,raw in delivery.items():
        (site/key).write_bytes(raw)
    print('Native minimap prepared',[(k,len(v)) for k,v in delivery.items()])
