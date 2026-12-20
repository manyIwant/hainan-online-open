"""Three-owner opt-in. Compile against the authenticated local 8815 overlay."""
import gzip, hashlib, json, os
from pathlib import Path
from .topology import WORKER, PILOTS
from .void_diagnosis import Delivery
from .road_geometry import fit_network, load_segments

MAIN = '/assets/Terrain-l67Rsm7c.js'
PINS = {MAIN:'19c12d29d4bf21f33e96c6f4e832f6256a6b155f74dec51502c8fdfc45c06222',
        WORKER:'1360495bad231421a987e74412a8bc5cda9113d7d50190e9b532e6e7a4946e47'}
sha=lambda b:hashlib.sha256(b).hexdigest()

def compile_pilots(home,atlas,overlay):
    from .experiments.inspect_native import terrain_decoder,terrain_at
    d=Delivery(home)
    meta=d.get('city/terrain-meta.bin.gz')
    if meta.get('pads') or meta['encoding']!='rg16-decimetres':
        raise ValueError('unsupported terrain')
    grid=terrain_decoder(d.raw('city/terrain.bin.gz'))
    audit=json.loads((atlas/'reality3/roads/audit.json').read_text())
    tags={}
    for district in ('longhua','meilan','qiongshan','xiuying'):
        rel=f'roads/osm/{district}.geojson.gz'
        raw=(atlas/rel).read_bytes()
        if sha(raw)!=audit['inputs'][rel]: raise ValueError(rel)
        for item in json.loads(gzip.decompress(raw))['features']:
            tags['osm:'+item['id']]=item['properties']['tags']
    rows=[]; widths={}
    for owner in sorted(PILOTS):
        path=f'city/streets/{owner}.json'
        streets=overlay(path)
        tile=overlay(f'city/tiles/{owner}.bin.gz')
        if tile['r']!=d.get(f'city/tiles/{owner}.bin.gz')['r'] or any(k not in tags for k in streets['ri']):
            raise ValueError('identity or source drift')
        rows.extend(load_segments(tile,streets,tags))
        rp=streets['rp']
        for off in range(0,len(rp),9):
            j,_,_,walk,bike,*_=rp[off:off+9]
            widths[owner,j]=(walk+bike)*.1
    if len(rows)!=649:raise ValueError('pilot changed')
    profiles=fit_network(rows,lambda x,z:terrain_at(grid,meta,x,z))
    masks=[];roads=[]
    for r in rows:
        rec=[r.owner,r.row,*r.start[:2],*r.end[:2],r.width_m/2,widths.get(r.key,0)]
        if r.structure!='ground' or r.layer!=0:
            masks.append(rec)
            continue
        ps=profiles[r.key].samples
        roads.append(rec+[[[q.distance_m,q.design_m,q.grade] for q in ps]])
    return dict(roads=roads,masks=masks)

def once(raw,a,b):
    if raw.count(a)!=1:raise ValueError('unknown 8815 binding '+str(a))
    return raw.replace(a,b)

def mount(view,routes):
    flag=os.environ.get('GENESIS_ROAD_SURFACE','0')
    if flag=='0':return routes
    if flag!='1':raise ValueError('GENESIS_ROAD_SURFACE must be 0 or 1')
    from .mount import SCRIPT,encode
    from mount_material import split
    table,_=split(routes[SCRIPT][0])
    def read(rel):
        h,size=table[rel]
        b=routes['/assets/public/'+h+'/'+rel][0]
        if len(b)!=size or sha(b)!=h:raise ValueError(rel)
        return json.loads(gzip.decompress(b))
    data=compile_pilots(Path(os.environ['HAIKOU_8815_HOME']),
          Path(os.environ.get('HAIKOU_ATLAS',str(Path.home()/'Downloads/Haikou-ANG-45c7bf0-local/atlas/data/haikou'))),read)
    cfg=encode(data)
    shared=Path(__file__).with_suffix('.js').read_bytes().replace(b'/*PILOT_ROWS*/null',cfg)
    mounted=dict(routes)
    report=dict(owners=sorted(PILOTS),ground=len(data['roads']),excluded=len(data['masks']),
                schema='hainan.road-surface.2',profilesSHA256=sha(cfg),bytes=len(cfg),modules={})
    for path,name in ((WORKER,b'D4'),(MAIN,b'it')):
        if path in routes:raw=routes[path][0]
        else:
            with view.resource('game'+path) as (fp,_):raw=fp.read()
        if sha(raw)!=PINS[path]:raise ValueError('unexpected module '+path)
        modified=raw
        if path==WORKER:
            # Install before the first tile assembly. Grass and tree masks use
            # the same width and structure policy as both terrain readers.
            marker=b'c=n(r,a,i);if(l===null){if(c!==null&&i!==void 0)'
            modified=once(modified,marker,b'c=n(r,a,i);if(l===null){if(A!==null&&o.hoCarriageway){const h=o.hoCarriageway(r,a,A,s,c,i);if(h!==null)return h}if(c!==null&&i!==void 0)')
            # Match transverse and longitudinal mesh spacing to the contact field.
            marker=b'he=vre(he,se,Re?c?2.6:8:c?6:h?40:20,c?.04:.12,c?1.5:4,De)'
            modified=once(modified,marker,b'he=c&&hoRoad.owner(t.tileKey)?vre(he,se,1.6,.012,.65,De):'+marker[3:])
            marker=b'Math.ceil((He-Fe)/4)'
            modified=once(modified,marker,b'Math.ceil((He-Fe)/(c&&hoRoad.owner(t.tileKey)?1.25:4))')
            marker=b'if(v(ce,re)||!Ue&&d0(ce,re)'
            modified=once(modified,marker,b'if(hoRoad.excludes(ce,re,.35))return;'+marker)
            marker=b'const w=o.ix===3&&o.iz===-2&&n.isFullElevation'
            modified=once(modified,marker,b'if(i&&hoRoad.owner(t.tileKey))hoRoad.refine(m,h,Mt);'+marker)
        result=modified+b'\n'+shared+b'\nhoRoad.bind('+name+b');\n'
        report['modules'][path]=dict(original=sha(raw),served=sha(result),bytes=len(result))
        mounted[path]=(result,'text/javascript; charset=utf-8')
    path='/assets/SilhouetteGeometry-BhZ3Hbly.js'
    if path in routes:raw=routes[path][0]
    else:
        with view.resource('game'+path) as (fp,_):raw=fp.read()
    if sha(raw)!='36a2a964bcff80b7a2839c8771d1da23473dff0ff078e9b115c7c8aa7650fb45':
        raise ValueError('unexpected 8815 collision module')
    result=once(raw,b'c=e(o,i,a);if(l===null){if(c!==null&&a!==void 0)',
        b'c=e(o,i,a);if(l===null){if(f!==null&&n.hoCarriageway){const h=n.hoCarriageway(o,i,f,s,c,a);if(h!==null)return h}if(c!==null&&a!==void 0)')
    mounted[path]=(result,'text/javascript; charset=utf-8')
    report['modules'][path]=dict(original=sha(raw),served=sha(result),bytes=len(result))
    horizon='/__genesis/horizon.mjs'
    script,mime=mounted[horizon]
    mounted[horizon]=(script+b'\n;{\n'+Path(__file__).with_name('road_visit.mjs').read_bytes()+b'\n}\n',mime)
    mounted['/__genesis/surface.json']=(encode(report),'application/json')
    print(json.dumps(report),flush=True)
    return mounted
