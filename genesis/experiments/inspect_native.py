#!/usr/bin/env python3
"""Read authenticated 8815 pilot roads and draw native terrain profiles.

Outputs JSON and SVG under --out. Heights are native terrain plus native road
vertex offsets. They are diagnostic samples, not mesh or collision proof.
"""
import argparse, json, math, struct, sys
from pathlib import Path
from collections import Counter
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from genesis.void_diagnosis import Delivery
from genesis.mount import OWNERS
from genesis.road_geometry import load_segments,continuity_report

def terrain_decoder(data):
    magic,nx,nz,enc=struct.unpack_from('<4sIIB',data)
    if magic!=b'TER1' or enc!=1: raise ValueError('unexpected terrain format')
    p=16; grid=[]; previous=[0]*nx
    for _ in range(nz):
        row=[]; acc=0
        for j in range(nx):
            v=shift=0
            while True:
                q=data[p];p+=1;v|=(q&127)<<shift
                if not q&128:break
                shift+=7
                if shift>35:raise ValueError('invalid terrain varint')
            acc+=(v>>1)^-(v&1); previous[j]+=acc; row.append(previous[j]*.1)
        grid.append(row)
    if p!=len(data):raise ValueError('terrain trailing bytes')
    return grid

def terrain_at(grid,meta,x,z):
    nx,nz=meta['nx'],meta['nz'];cell=meta['cell']
    u=(x-meta['minX'])/cell;v=(z-meta['minZ'])/cell
    if not (0<=u<nx-1 and 0<=v<nz-1):return None
    i,j=math.floor(u),math.floor(v);a,b=u-i,v-j
    return (grid[j][i]*(1-a)+grid[j][i+1]*a)*(1-b)+(grid[j+1][i]*(1-a)+grid[j+1][i+1]*a)*b

def figure(path, title, samples, width):
    vals=[p[1] for p in samples]+[p[2] for p in samples]
    lo=min(vals)-1;hi=max(vals)+1;end=max(samples[-1][0],1)
    def point(x,y):return f'{80+x/end*760:.1f},{360-(y-lo)/(hi-lo)*280:.1f}'
    terrain=' '.join(point(x,y) for x,y,_ in samples);road=' '.join(point(x,y) for x,_,y in samples)
    path.write_text(f'''<svg xmlns="http://www.w3.org/2000/svg" width="900" height="430" viewBox="0 0 900 430"><rect width="900" height="430" fill="white"/><text x="35" y="28" font-family="sans-serif" font-size="17">{title}</text><text x="35" y="50" font-family="sans-serif" font-size="12">native endpoint interpolation and DEM samples · width {width:.1f} m · no surface authority</text><path d="M80 80V360H840" fill="none" stroke="#555"/><polyline points="{terrain}" fill="none" stroke="#aa6738" stroke-width="2"/><polyline points="{road}" fill="none" stroke="#2464bb" stroke-width="2"/><text x="80" y="392" font-family="sans-serif" font-size="12">0 m</text><text x="790" y="392" font-family="sans-serif" font-size="12">{end:.1f} m</text><text x="15" y="85" font-family="sans-serif" font-size="11">{hi:.1f} m</text><text x="15" y="360" font-family="sans-serif" font-size="11">{lo:.1f} m</text><text x="80" y="415" fill="#aa6738" font-family="sans-serif" font-size="12">DEM</text><text x="150" y="415" fill="#2464bb" font-family="sans-serif" font-size="12">native road estimate</text></svg>''')

def main():
    a=argparse.ArgumentParser();a.add_argument('--preview',type=Path,required=True);a.add_argument('--out',type=Path,required=True);args=a.parse_args();args.out.mkdir(parents=True,exist_ok=True)
    d=Delivery(args.preview);meta=d.get('city/terrain-meta.bin.gz'); grid=terrain_decoder(d.raw('city/terrain.bin.gz'))
    if len(grid)!=meta['nz'] or len(grid[0])!=meta['nx']:raise ValueError('terrain size mismatch')
    allrows=[];pilotrows=[];report={'scope':'native 8815 three pilot tiles only','method':'raw road endpoint offsets plus bilinear terrain, no worker mesh sampling','regions':{}}
    for name,owner in OWNERS.items():
        t=d.get(f'city/tiles/{owner}.bin.gz'); st=d.get(f'city/streets/{owner}.json'); rows=load_segments(t,st);allrows.extend(rows);pilotrows.extend(rows)
        rr=sorted([r for r in rows if r.length_m>15],key=lambda r:r.length_m,reverse=True)
        offsets=[p[2] for r in rows for p in (r.start,r.end)]
        r=rr[0];n=max(2,math.ceil(r.length_m/5)); samples=[]
        for i in range(n+1):
            f=i/n;x=r.start[0]*(1-f)+r.end[0]*f;z=r.start[1]*(1-f)+r.end[1]*f;y=terrain_at(grid,meta,x,z)
            if y is None:raise ValueError('outside terrain grid')
            offset=r.start[2]*(1-f)+r.end[2]*f;samples.append((f*r.length_m,y,y+offset))
        figure(args.out/(name+'-longitudinal.svg'),name+' '+r.way+' · selected longest segment',samples,r.width_m)
        midx=(r.start[0]+r.end[0])/2;midz=(r.start[1]+r.end[1])/2;dx=(r.end[0]-r.start[0])/r.length_m;dz=(r.end[1]-r.start[1])/r.length_m
        cross=[]
        for j in range(41):
            off=(j-20)*r.width_m/20;x=midx-dz*off;z=midz+dx*off;y=terrain_at(grid,meta,x,z)
            if y is None:raise ValueError('outside terrain grid')
            center=terrain_at(grid,meta,midx,midz)+(r.start[2]+r.end[2])/2
            cross.append((off+r.width_m,y,center))
        figure(args.out/(name+'-cross-section.svg'),name+' '+r.way+' · midpoint cross section',cross,r.width_m)
        report['regions'][name]={'owner':owner,'rows':len(rows),'ways':len({r.way for r in rows}),'raw_endpoint_offsets_m':dict(Counter(str(o) for o in offsets)),'selected':{'way':r.way,'row':r.row,'length_m':r.length_m,'width_m':r.width_m},'selected_dem_minus_assumed_surface':{'min_m':min(y-h for _,y,h in cross),'max_m':max(y-h for _,y,h in cross)},'terrain_model':'native raster, offsets are encoded elevations; bridge clearance and exact worker mesh unknown'}
    # Include immediate neighbor owners. Cross-tile residuals require both sides.
    known={f'{i}_{j}' for i,j,*_ in d.get('city/index.bin.gz')['tiles']}
    neighbors=set()
    for owner in OWNERS.values():
        i,j=map(int,owner.split('_'))
        neighbors.update(f'{i+dx}_{j+dz}' for dx in (-1,0,1) for dz in (-1,0,1))
    for owner in sorted((neighbors & known)-set(OWNERS.values())):
        try:
            t=d.get(f'city/tiles/{owner}.bin.gz');st=d.get(f'city/streets/{owner}.json')
            allrows.extend(load_segments(t,st))
        except KeyError:
            continue
    report['native_endpoint_continuity']=continuity_report(allrows)
    report['native_endpoint_continuity']['scope']='pilot tiles and indexed neighbors, raw offsets only, zeros are not measured seam clearance'
    report['missing_evidence']=['before/after native screenshots','native worker A/B','walking and driving video','real road mesh intersections','grass intrusion','real physical collision','terrain-road authority integration']
    (args.out/'native-report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
if __name__=='__main__':main()
