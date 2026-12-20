#!/usr/bin/env python3
"""Fit and inspect road geometry on exactly three native pilot owners.

Uses pinned 8815 delivery plus the local pinned Atlas. Results are numerical
proposals, not evidence of a modified Worker, playable game or measured roads.
"""
import argparse, gzip, hashlib, json, math, sys
from pathlib import Path
from collections import Counter
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from genesis.void_diagnosis import Delivery
from genesis.mount import OWNERS
from genesis.road_geometry import load_segments, fit_network
from genesis.experiments.inspect_native import terrain_decoder,terrain_at

def chart(path,title,samples):
    vals=[v for row in samples for v in row[1:]];lo=min(vals)-1;hi=max(vals)+1;end=max(samples[-1][0],1)
    def p(x,y):return f'{80+x/end*760:.1f},{360-(y-lo)/(hi-lo)*280:.1f}'
    lines=[]
    for col,color,label in [(1,'#aa6738','native DEM'),(2,'#a4a4a4','baseline approximation'),(3,'#1265b5','proposed')]:
        points=' '.join(p(row[0],row[col]) for row in samples)
        lines.append(f'<polyline points="{points}" fill="none" stroke="{color}" stroke-width="2"/>')
    path.write_text(f'''<svg xmlns="http://www.w3.org/2000/svg" width="900" height="430"><rect width="900" height="430" fill="white"/><text x="35" y="28" font-family="sans-serif" font-size="16">{title}</text><text x="35" y="50" font-family="sans-serif" font-size="12">Terrain, baseline and proposed · no Worker mesh evidence</text><path d="M80 80V360H840" fill="none" stroke="#555"/>{''.join(lines)}<text x="80" y="392" font-family="sans-serif" font-size="12">0 m</text><text x="790" y="392" font-family="sans-serif" font-size="12">{end:.1f} m</text><text x="15" y="85" font-family="sans-serif" font-size="11">{hi:.1f} m</text><text x="15" y="360" font-family="sans-serif" font-size="11">{lo:.1f} m</text><text x="80" y="415" fill="#aa6738" font-family="sans-serif" font-size="12">terrain</text><text x="180" y="415" fill="#888" font-family="sans-serif" font-size="12">baseline</text><text x="280" y="415" fill="#1265b5" font-family="sans-serif" font-size="12">proposed</text></svg>''')

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--preview',type=Path,required=True);ap.add_argument('--atlas',type=Path,required=True);ap.add_argument('--out',type=Path,required=True);ap.add_argument('--halo',action='store_true');args=ap.parse_args();args.out.mkdir(parents=True,exist_ok=True)
    d=Delivery(args.preview);meta=d.get('city/terrain-meta.bin.gz');grid=terrain_decoder(d.raw('city/terrain.bin.gz'))
    def terrain(x,z):
        y=terrain_at(grid,meta,x,z)
        if y is None:raise ValueError('out of bounds')
        return y
    audit=json.loads((args.atlas/'reality3/roads/audit.json').read_text());tags={}
    for district in ('longhua','meilan','qiongshan','xiuying'):
        rel=f'roads/osm/{district}.geojson.gz';raw=(args.atlas/rel).read_bytes()
        if hashlib.sha256(raw).hexdigest()!=audit['inputs'][rel]:raise ValueError('Atlas hash mismatch '+rel)
        for r in json.loads(gzip.decompress(raw))['features']:tags[r['id']]=r['properties']['tags']
    rows=[]
    for key in OWNERS.values():rows.extend(load_segments(d.get(f'city/tiles/{key}.bin.gz'),d.get(f'city/streets/{key}.json'),tags))
    if args.halo:
        indexed={f'{i}_{j}' for i,j,*_ in d.get('city/index.bin.gz')['tiles']}
        near=set()
        for key in OWNERS.values():
            i,j=map(int,key.split('_'))
            near.update(f'{i+di}_{j+dj}' for di in (-1,0,1) for dj in (-1,0,1))
        for key in sorted((near & indexed)-set(OWNERS.values())):
            try: rows.extend(load_segments(d.get(f'city/tiles/{key}.bin.gz'),d.get(f'city/streets/{key}.json'),tags))
            except KeyError:continue
    profiles=fit_network(rows,terrain,max_grade=.08,spacing_m=10.,max_curvature=.004,anchor_ends=False)
    out={'scope':'pilot plus read-only indexed neighbors' if args.halo else 'three pilot owners only','count':len(rows),'structure':dict(Counter(r.structure for r in rows)), 'regions':{}, 'method':'native bilinear DEM and independent profile solver, no worker integration'}
    # Paired endpoints sharing a layer and structure only. Compare profiles by original row order.
    cells={}; residuals=[]
    for r in rows:
        p=profiles[(r.owner,r.row)]
        for xy,q in [(r.start,p.samples[0]),(r.end,p.samples[-1])]:
            ix,iz=math.floor(xy[0]/.25),math.floor(xy[1]/.25)
            for i in range(ix-1,ix+2):
                for j in range(iz-1,iz+2):
                    for other,pt,oq in cells.get((i,j),[]):
                        if other is r or other.structure!=r.structure or other.layer!=r.layer:continue
                        if math.hypot(pt[0]-xy[0],pt[1]-xy[1])<=.25:
                            residuals.append({'same_way':r.way==other.way,'cross_owner':r.owner!=other.owner,'pilot_edge':r.owner!=other.owner and (r.owner in OWNERS.values() or other.owner in OWNERS.values()),'delta_m':abs(q.design_m-oq.design_m)})
            cells.setdefault((ix,iz),[]).append((r,xy,q))
    out['junctions']={'pairs':len(residuals),'cross_way':sum(not a['same_way'] for a in residuals),'cross_owner':sum(a['cross_owner'] for a in residuals),'pilot_edge':sum(a['pilot_edge'] for a in residuals),'pilot_edge_max_residual_m':max((a['delta_m'] for a in residuals if a['pilot_edge']),default=None),'max_residual_m':max((a['delta_m'] for a in residuals),default=None),'cross_way_max_residual_m':max((a['delta_m'] for a in residuals if not a['same_way']),default=None),'definition':'endpoint pairs within 0.25m, same layer and structure; excludes geometric interior intersections'}
    for name,key in OWNERS.items():
        local=[r for r in rows if r.owner==key]; selected=max((r for r in local if r.structure=='ground'),key=lambda r:r.length_m)
        profile=profiles[(key,selected.row)]
        a=[]
        for q in profile.samples:
            f=q.distance_m/selected.length_m
            baseline=q.terrain_m+selected.start[2]*(1-f)+selected.end[2]*f
            a.append((q.distance_m,q.terrain_m,baseline,q.design_m))
        chart(args.out/(name+'-longitudinal-ab.svg'),name+' '+selected.way+' · ground road',a)
        q=profile.samples[len(profile.samples)//2];dx=(selected.end[0]-selected.start[0])/selected.length_m;dz=(selected.end[1]-selected.start[1])/selected.length_m
        cross=[]
        for i in range(41):
            offset=(i-20)*selected.width_m/20;x=q.x-dz*offset;z=q.z+dx*offset;y=terrain(x,z)
            cross.append((offset+selected.width_m,y,q.terrain_m+(selected.start[2]+selected.end[2])/2,q.design_m))
        chart(args.out/(name+'-cross-section-ab.svg'),name+' '+selected.way+' · sample cross section',cross)
        samples=[q for r in local for q in profiles[(key,r.row)].samples]
        ground=[q for r in local if r.structure=='ground' for q in profiles[(key,r.row)].samples]
        out['regions'][name]={'owner':key,'segments':len(local),'structure':dict(Counter(r.structure for r in local)),'selected':{'row':selected.row,'way':selected.way,'length_m':selected.length_m},'samples':len(samples),'ground_samples':len(ground),'ground_relative_to_dem':{'count_below_minus_0_1m':sum(q.cut_fill_m<-.1 for q in ground),'count_above_0_1m':sum(q.cut_fill_m>.1 for q in ground),'min_m':min((q.cut_fill_m for q in ground),default=None),'max_m':max((q.cut_fill_m for q in ground),default=None)},'proposal_relative_to_dem':{'cut_below_terrain_gt_0_1m':sum(q.cut_fill_m<-.1 for q in samples),'above_terrain_gt_0_1m':sum(q.cut_fill_m>.1 for q in samples),'max_cut_m':min(q.cut_fill_m for q in samples),'max_fill_m':max(q.cut_fill_m for q in samples)},'caveat':'samples are estimates; bridge/tunnel clearance and cut/fill, mesh intrusion and vehicle collision are unverified'}
    (args.out/'profile-report.json').write_text(json.dumps(out,ensure_ascii=False,indent=2))
if __name__=='__main__':main()
