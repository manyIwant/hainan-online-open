"""Project the reviewed 8815 pilots into Cognition's haikou-world-v1 import format.

The external city pack is the source of logical geometry. The render geometry
binds gameplay rows to those same IDs. No client, source index or snapshot is
written into the repository. Use Python 3.10+, pyproj and shapely.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import gzip
import hashlib
import json
import math
from pathlib import Path
import re
import sys

from pyproj import Transformer
from shapely.geometry import Point, Polygon, box, shape
from shapely.ops import transform

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
from genesis.ingest import ORIGIN, dump, lonlat, tile, wgs
from genesis.mount import REV, OWNERS, compound_fingerprint

# Only selected open layer heads participate. Other layers can evolve separately.
HEADS = '6e3d2b207a63f019f76f2d73d2cc85bcc137b4a4aa17d031ed2a3fbcd66a47aa'
SOURCES = '86f7adc0590a5ac875db2630116f9dc7a46f77eef2b4cced721941ef4c1fd549'
LAYOUT = '81ae9d01c5a326cf01f0008079320ffd6b5fe67beacc40932c01c19382805505'
# Independent of the tree, facade, waterfront, life and street-profile layers.
ROWS = {
    '-4_3': '00c3ab92f9113d1a3951ec938711244fb35a2fbff36f45a6633b272de35a0cdf',
    '-6_-4': '95bdde0950e8aac6cbbfabd8432dce2cce44c5ed30223ab4c6b0db47116362af',
    '-8_-3': '41708b42a76b080b8b6d41cd3fd6a6a5f59ffbb6878c64fff3e943d5414f8e41',
}
OSM = 'osm-geofabrik-20261212'
BFP = 'globfp-v2-2020'
LAYERS = {'access', 'road', 'building', 'building_part', 'building_candidate'}
OPEN = {'release_with_obligations', 'release_ok'}
# E levels are categorical provenance, never calibrated probabilities.
STATUS = {'E5': ('verified','A'), 'E4': ('public_record','B'),
          'E3': ('estimate','C'), 'E2': ('inference','D'),
          'E1': ('inference','D'), 'E0': ('design','D')}
WORLD = 'EPSG:32649'
PROJECT = Transformer.from_crs(4326, 32649, always_xy=True)
INVERSE = Transformer.from_crs(32649, 4326, always_xy=True)


def check(ok, label):
    if not ok:
        raise ValueError(label)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def digest(value):
    return sha(json.dumps(value, ensure_ascii=False, sort_keys=True,
                          separators=(',', ':'), allow_nan=False).encode())


def stable(kind, key):
    """Use exactly the WorldModel namespace/type/sourceKey convention."""
    return 'haikou:' + kind + ':' + sha(f'haikou|{kind}|{key}'.encode())[:24]


def native(e, n):
    return wgs(*INVERSE.transform(e, n, errcheck=True))


def utm(x, z):
    return PROJECT.transform(*lonlat(x, z), errcheck=True)


def read(path, expected=None, packed=False):
    data = path.read_bytes()
    if expected:
        check(sha(data) == expected, 'compiled asset changed: ' + path.name)
    return json.loads(gzip.decompress(data) if packed else data)


def obj(region, h):
    check(re.fullmatch('[0-9a-f]{32}', h), 'invalid pack digest')
    buf = gzip.decompress((region / 'objects' / h[:2] / (h+'.json.gz')).read_bytes())
    check(sha(buf)[:32] == h, 'pack hash mismatch: '+h)
    return json.loads(buf)


def sources_and_index(packs):
    registry = read(packs/'sources-haikou.json')
    sources = {s:registry[s] for s in (OSM, BFP)}
    check(digest(sources)==SOURCES, 'unreviewed source catalogue')
    open_city = packs/'open/haikou'
    heads = {}
    for path in sorted(open_city.glob('*/HEAD.json')):
        heads[path.parent.name] = {k:h for k,h in read(path)['layers'].items() if k in LAYERS}
    check(digest(heads)==HEADS, 'unreviewed city pack, check open channel and revisions')
    return sources, heads


def rows(packs, heads, needed):
    """Read only required source chunks. Access has no native b/r index."""
    for district, head in heads.items():
        region = packs/'open/haikou'/district
        for layer in sorted(head):
            idx = obj(region, head[layer])
            check(idx['layer']==layer, 'wrong pack layer')
            selected = set(idx['records']) if layer=='access' else needed.intersection(idx['records'])
            for cell in sorted({idx['records'][k][1] for k in selected}):
                chunk = obj(region, idx['chunks'][cell])
                check((chunk['tile'],chunk['layer'])==(cell,layer), 'wrong UTM chunk')
                for r in chunk['records']:
                    key = r['id']
                    if key not in selected:
                        continue
                    check(r['layer']==layer and r['clearance'] in OPEN, 'disallowed record '+key)
                    check(idx['records'][key] == [digest(r)[:32],cell,r['source']], 'stale record '+key)
                    yield r


def bindings(build, compiled, owners):
    """Use the team's preserved native row order. Never identify buildings by proximity."""
    city = build/'real-shell/city'
    index = read(city/'index.bin.gz', packed=True)
    check(index['revision']==REV and index['tileSize']==1000
          and [index['origin'][k] for k in ('lon','lat')]==list(ORIGIN), 'wrong 8815 frame')
    data = gzip.decompress((city/'appearance/layout.json.gz').read_bytes())
    check(sha(data)==LAYOUT, 'source ordering changed')
    layout = json.loads(data)
    check(layout['tileRevision']==REV, 'wrong row map version')
    check(read(compiled/'city/life/index.bin.gz', packed=True)['tileRevision']==REV, 'wrong compiled revision')
    links, receipts, geometry = defaultdict(list), {}, {}
    for owner in owners:
        report = read(compiled/(owner+'.json'))
        check(report['owner']==owner, 'invalid owner')
        a,b = 'city/tiles/'+owner+'.bin.gz','city/streets/'+owner+'.json'
        t = read(compiled/a, report['changes'][a], packed=True)
        s = read(compiled/b, report['changes'][b], packed=True)
        check(f"{t['ix']}_{t['iz']}"==owner and digest([t['b'],t['r']])==ROWS[owner],
              'native rows changed '+owner)
        ox,oz = t['ix']*1000,t['iz']*1000
        ids = layout['tiles'][owner]
        check(ids['r']==s['ri'] and len(s['rp'])==9*len(t['r']), 'street order drift')
        check(digest([t[k] for k in ('b','r','a','w','g')])==report['protected'], 'native layer drift')
        c = read(compiled/f'city/compounds/{owner}.bin.gz', packed=True)
        check(c['v']==1 and c['tile']==compound_fingerprint(t), 'invalid compound binding')
        receipts[owner] = dict(geometry=ROWS[owner], street=report['changes'][b],
                               protected=report['protected'], compound=digest(c))
        for table in ('b','r'):
            check(len(ids[table])==len(t[table]), 'row count drift')
            for i, (key, row) in enumerate(zip(ids[table], t[table])):
                link = dict(owner=owner, table=table, row=i)
                if table == 'b':
                    link.update(renderHeightM=row[1]/10, roofCode=row[0])
                else:
                    rp = s['rp'][9*i:9*i+9]
                    check(rp[:2]==[i,row[0]], 'street profile mismatch')
                    link.update(template=row[0], widthM=row[1]/10, lanes=rp[2],
                                walkM=rp[3]/10, cycleM=rp[4]/10)
                dx = 2 if table=='b' else 3
                offset = 4 if table=='b' else 3
                geometry[owner,table,i] = [utm(ox+x/10,oz+z/10) for x,z in
                                           zip(row[offset::dx],row[offset+1::dx])]
                links[key].append(link)
        # Only direct OSM feature IDs can contribute an access-layer binding.
        for i, r in enumerate(c['c']):
            if re.fullmatch('osm:[wnr][0-9]+', r['id']):
                links[r['id']].append(dict(owner=owner, table='c', row=i))
    return links, receipts, geometry


def access_kind(row):
    cls = row['attrs']['class']
    if cls.startswith('entrance=') and cls!='entrance=no':
        return 'entrance'
    if cls in {'barrier=gate','barrier=lift_gate','barrier=swing_gate'}:
        return 'gate'
    if cls.startswith('barrier='):
        return 'barrier'
    return None


def pilot_boxes(owners):
    boxes = {}
    for owner in owners:
        i,j = map(int, owner.split('_'))
        boxes[owner] = box(1000*i, 1000*j, 1000*(i+1), 1000*(j+1))
    return boxes


def access_owners(geom, boxes):
    g = shape(geom)
    if g.geom_type=='Point':
        key = tile(*native(g.x,g.y))
        return [key] if key in boxes else []
    # Shapely first attempts a vector call. Convert all points to the exact
    # 8815 frame, including line features crossing a pilot without a vertex in it.
    def convert(e,n):
        if hasattr(e,'__iter__'):
            return tuple(zip(*(native(x,y) for x,y in zip(e,n))))
        return native(e,n)
    local = transform(convert, g)
    return sorted(k for k,bounds in boxes.items() if bounds.intersects(local))


def evidence(source, grade, **extra):
    status, rank = STATUS[grade]
    return dict(sourceId=source, status=status, level=grade, grade=rank, **extra)


def base_entity(row, kind, links):
    key = row['id']
    allowed = {'class','type','name','height_m','levels','width_m','oneway','lanes',
               'surface','roof_shape','material','layer','bridge','tunnel'}
    attrs = {k:v for k,v in row['attrs'].items() if k in allowed}
    fields = {k:v for k,v in row['evidence'].items() if k=='geometry' or k in attrs}
    tags = row.get('raw',{}).get('tags',{})
    for field in ('access','foot','motor_vehicle','covered','wheelchair'):
        if field in tags:
            attrs[field], fields[field] = tags[field], 'E4'
    unknown = sorted(set(row['unknown']) | {'passability','rainShelter'})
    if kind=='building':
        unknown += ['publicEntrance','permittedActivity']
    # The compiled model is a rendering decision. Its width/height is never
    # promoted to a measured street section, gate or surveyed floor count.
    props = dict(sourceKey=key, layer=row['layer'], sourceRef=row['source_ref'],
                 attributes=attrs, fieldEvidence=fields, unknown=unknown,
                 nativeRows=links.get(key, []))
    if kind=='building':
        props.update(footprintM2=round(shape(row['geom']).area,2))
        fields['footprintM2']='E2'
    return dict(id=stable(kind,key), type=kind, geometry=row['geom'], properties=props,
                evidence=[evidence(row['source'],fields['geometry'], field='geometry')])


def topology(road, row, entities, owners):
    nodes = row['raw']['nodes']
    line = row['geom']['coordinates']
    check(row['geom']['type']=='LineString' and len(nodes)==len(line)>=2, 'road/node mismatch')
    ids = []
    for number, coord in zip(nodes,line):
        source = f'osm:n{number}'
        node = stable('road_node', source)
        if node in entities:
            check(entities[node]['geometry']['coordinates']==coord, 'inconsistent node '+source)
        else:
            key = tile(*native(*coord))
            entities[node] = dict(id=node, type='road_node', geometry=dict(type='Point',coordinates=coord),
                properties=dict(sourceKey=source, nativeOwner=key, inPilot=key in owners,
                                nativeRows=[], unknown=['passability','rainShelter']),
                evidence=[evidence(row['source'],'E4',field='geometry')])
        ids.append(node)
    road['properties']['nodeIds'] = ids
    # Node adjacency uses the original source order. A one-way tag is kept
    # separately and may reverse travel. No implicit edges at line crossings.
    count = Counter()
    for i,(a,b) in enumerate(zip(ids,ids[1:])):
        key = f"{row['id']}/{nodes[i]}/{nodes[i+1]}/{count[a,b]}"
        count[a,b] += 1
        yield dict(id=stable('next_on_way',key), predicate='next_on_way',
                    **{'from':a,'to':b}, properties=dict(roadId=road['id'],sourceKey=key,index=i),
                    evidence=[evidence(row['source'],'E4',field='nodes')])


def project(build, compiled, owners):
    owners = sorted(set(owners))
    check(owners and set(owners) <= set(OWNERS.values()), 'unapproved pilot')
    packs = build/'packs'
    sources, heads = sources_and_index(packs)
    links, receipts, geometry = bindings(build, compiled, owners)
    residuals = {k:{'b':[],'r':[]} for k in owners}
    boxes = pilot_boxes(owners)
    inventory, types = Counter(), Counter()
    entities, relations, used = {}, [], set()
    for row in rows(packs, heads, set(links)):
        key, layer = row['id'], row['layer']
        check(row['source'] in sources and sources[row['source']]['clearance'] in OPEN,
              'unreviewed source')
        if layer=='access':
            kind = access_kind(row)
            if not kind:
                continue
            inventory[kind] += 1
            hits = access_owners(row['geom'],boxes)
            if not hits:
                continue
        else:
            kind = 'road' if layer=='road' else 'building'
        entity = base_entity(row,kind,links)
        if layer=='access':
            entity['properties']['pilotIntersections'] = hits
        else:
            source = shape(row['geom'])
            for link in links[key]:
                owner, table, i = link['owner'],link['table'],link['row']
                points = geometry[owner,table,i]
                if kind=='road':
                    check(table=='r', 'bad road binding')
                    error = max(source.distance(Point(p)) for p in points)
                else:
                    check(table=='b', 'bad building binding')
                    target = Polygon(points).exterior
                    parts = source.geoms if source.geom_type=='MultiPolygon' else [source]
                    error = min(poly.exterior.hausdorff_distance(target) for poly in parts)
                # Native RDP tolerances are 0.6 m (road) and 0.3 m (ring),
                # plus local dm truncation, rounded pack data and projection.
                check(math.isfinite(error) and error<.8, 'source geometry drift '+key)
                residuals[owner][table].append(error)
        check(entity['id'] not in entities, 'duplicate entity '+key)
        entities[entity['id']] = entity
        used.add(key)
        types[layer] += 1
        if kind=='road':
            relations.extend(topology(entity,row,entities,owners))
    check(links.keys()<=used, 'missing source record: '+str(sorted(links.keys()-used)[:3]))
    check(len({r['id'] for r in relations})==len(relations),'duplicate way relation')
    for key, links_for_key in links.items():
        if any(link['table']=='c' for link in links_for_key):
            check(any(entities.get(stable(kind,key)) for kind in ('gate','entrance','barrier')),
                  'unresolved access feature '+key)
    binding = dict(contract='hainan-city-data/1.0', revision=REV, origin=list(ORIGIN),
                   nativeTileSize=1000, axes='X east, Z south, metres', owners=receipts,
                   heads=HEADS, layout=LAYOUT, sources=SOURCES)
    snapshot = dict(schema='haikou-world-v1', namespace='haikou', coordinateReference=WORLD,
                    revision=0, nativeBinding=binding, bindingId=digest(binding),
                    entities=sorted(entities.values(),key=lambda x:x['id']),
                    relations=sorted(relations,key=lambda x:x['id']),
                    sources=[sources[k] for k in sorted(sources)])
    totals = Counter(e['type'] for e in entities.values())
    stats = dict(bindingId=snapshot['bindingId'], owners=owners, layers=types, entities=totals,
                 rows=Counter(q['table'] for r in links.values() for q in r),
                 wayAdjacencies=len(relations), cityAccessInventory=inventory,
                 roadNodesInPilots=sum(e['properties'].get('inPilot',False) for e in entities.values()),
                 entrancesInPilots=totals['entrance'], gatesInPilots=totals['gate'])
    stats['sameSourceResidualM'] = {
        owner:{table:dict(n=len(vals), p95=round(sorted(vals)[math.ceil(.95*len(vals))-1],4),
                          maximum=round(max(vals),4)) for table,vals in group.items() if vals}
        for owner,group in residuals.items()}
    return snapshot, stats


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--build',type=Path,required=True,help='Haikou city build with real-shell and packs')
    p.add_argument('--compiled',type=Path,required=True,help='Genesis output directory')
    p.add_argument('--owner',action='append',choices=sorted(OWNERS.values()),help='repeat --owner=-4_3 to restrict')
    p.add_argument('--out',type=Path,required=True,help='new or existing local export directory outside Git')
    args=p.parse_args()
    out = args.out.resolve()
    check(all(not (p/'.git').exists() for p in (out,*out.parents)), 'keep exports outside Git')
    check(REPO not in (out,*out.parents), 'keep derived geographic data outside Git')
    for root in (args.build.resolve(), args.compiled.resolve()):
        check(root not in (out,*out.parents), 'keep derived views separate from inputs')
    snapshot, stats = project(args.build,args.compiled,args.owner or OWNERS.values())
    out.mkdir(parents=True,exist_ok=True)
    stats['snapshotSHA256'] = dump(out/'world.json',snapshot)
    dump(out/'summary.json',stats)
    print(json.dumps(stats,ensure_ascii=False,sort_keys=True))


if __name__=='__main__':
    main()
