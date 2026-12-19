"""Build an original Aurora large-area preview from separately licensed source layers."""
import collections, gzip, json, math, pathlib, struct, hashlib, re, shutil
ROOT=pathlib.Path(__file__).resolve().parents[1]
S=ROOT/'city-sources'; OUT=ROOT/'assets/scenes/haikou-city'; CORE=ROOT/'assets/scenes/haikou-1km'
LON,LAT=110.3919995,20.0293935
M=6378137*math.pi/180; ML=M*math.cos(math.radians(LAT))
SIZE=512; HALF=16384; N=17
def local(c): return ((c[0]-LON)*ML+5660,(LAT-c[1])*M+1805)
def ll(x,z):return (LON+(x-5660)/ML,LAT-(z-1805)/M)
def tid(x,z):return math.floor(x/SIZE),math.floor(z/SIZE)
def inside(t):return all(-HALF//SIZE<=v<HALF//SIZE for v in t)
def core(t):return all(v in (-1,0) for v in t)
def dump(p,v):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(v,ensure_ascii=False,separators=(',',':')),encoding='utf8')
def bounds(t):
 x,z=t;return dict(minX=x*SIZE,maxX=(x+1)*SIZE,minZ=z*SIZE,maxZ=(z+1)*SIZE)
def roundpt(p):return [round(p[0],2),round(p[1],2)]
# Read the Copernicus near grid: WGS84 0.05° inclusive point grid, north-to-south.
rasters={}
for p in (S/'terrain').glob('*.i16.gz'):
 m=re.fullmatch(r'hx(\d+)-y(\d+)\.i16\.gz',p.name)
 a=struct.unpack('<32761h',gzip.decompress(p.read_bytes()));rasters[tuple(map(int,m.groups()))]=a
assert len(rasters)==134
unknown=0
def height(x,z):
 global unknown
 lon,lat=ll(x,z); i,j=math.floor(lon*20),math.floor(lat*20); a=rasters.get((i,j))
 if a is None:unknown+=1;return 0.0
 u=(lon*20-i)*180;v=(j+1-lat*20)*180
 ix=max(0,min(179,int(u)));iy=max(0,min(179,int(v)));fx=max(0,min(1,u-ix));fy=max(0,min(1,v-iy))
 vals=[a[iy*181+ix],a[iy*181+ix+1],a[(iy+1)*181+ix],a[(iy+1)*181+ix+1]]
 if min(vals)==-32768:unknown+=1;return 0.0
 return round(((1-fy)*((1-fx)*vals[0]+fx*vals[1])+fy*((1-fx)*vals[2]+fx*vals[3]))/10,2)
core_world=json.loads((CORE/'world.aurora.json').read_text()); core_data=[json.loads((CORE/'tiles'/f'tile_{i}_{j}.aurora.json').read_text()) for i in range(4) for j in range(4)]
def coreedge(x,z):
 x=max(-512,min(512,x));z=max(-512,min(512,z))
 for t in core_data:
  b=t['bounds']
  if b['minX']<=x<=b['maxX'] and b['minZ']<=z<=b['maxZ']:
   a=t['terrain']; u=(x-a['minX'])/a['cellSize'];v=(z-a['minZ'])/a['cellSize'];ix=max(0,min(a['nx']-2,int(u)));iz=max(0,min(a['nz']-2,int(v)));f=u-ix;g=v-iz;n=a['nx'];h=a['heights'];k=iz*n+ix
   return (1-g)*((1-f)*h[k]+f*h[k+1])+g*((1-f)*h[k+n]+f*h[k+n+1])
 return 0
def ground(x,z):
 raw=height(x,z);dist=max(abs(x)-512,abs(z)-512,0)
 if dist<128:
  w=dist/128;raw=w*raw+(1-w)*coreedge(x,z)
 return round(raw,2)
buildings=collections.defaultdict(list); roads=collections.defaultdict(list); source_count=0
pal=['#B3AC9B','#B9B2A4','#A8AAA6','#C2B39A','#A8A397','#B7A797']
for p in sorted((S/'buildings/globfp/data').glob('*.geojsonl.gz')):
 with gzip.open(p,'rt') as f:
  for line in f:
   obj=json.loads(line);source_count+=1; geo=obj['geometry']; props=obj['properties'];h=props.get('height_m')
   if not h or not math.isfinite(h) or h<=0:continue
   polygons=[geo['coordinates']] if geo['type']=='Polygon' else geo['coordinates'] if geo['type']=='MultiPolygon' else []
   for i,poly in enumerate(polygons):
    if not poly:continue
    ring=[roundpt(local(c)) for c in poly[0][:-1]]
    if len(ring)<3:continue
    area=abs(sum(a[0]*b[1]-b[0]*a[1] for a,b in zip(ring,ring[1:]+ring[:1])))/2
    if area<1:continue
    x=sum(c[0] for c in ring)/len(ring);z=sum(c[1] for c in ring)/len(ring);t=tid(x,z)
    if not inside(t) or core(t):continue
    key=obj['id']+(':'+str(i) if i else ''); color=pal[int(hashlib.sha256(key.encode()).hexdigest()[:4],16)%len(pal)]
    buildings[t].append(dict(id=key,source='3d_globfp',height=round(h,2),heightBasis='model_2020',floors=max(1,round(h/3.1)),roofType='parapet_flat',styleCategory='coastal_urban',baseColor=color,trimColor='#79756F',arcade=False,arcadeDepth=0,arcadeHeight=0,center=roundpt((x,z)),areaM2=round(area,2),ring=ring))
WIDTH={'motorway':15,'trunk':14.5,'primary':13.2,'secondary':10.6,'tertiary':8.4,'residential':6.6,'unclassified':6.4,'living_street':5.8,'pedestrian':7.2,'service':4.4,'footway':2.6,'path':2.2,'cycleway':2.5,'track':3}
def segments(a,b):
 ts={0.,1.}
 for k in (0,1):
  if a[k]==b[k]:continue
  lo,hi=sorted((a[k],b[k]))
  for e in range(math.floor(lo/SIZE)+1,math.ceil(hi/SIZE)):
   t=(e*SIZE-a[k])/(b[k]-a[k])
   if 0<t<1:ts.add(t)
 ts=sorted(ts)
 for v,w in zip(ts,ts[1:]):
  p=tuple(a[k]+(b[k]-a[k])*v for k in (0,1));q=tuple(a[k]+(b[k]-a[k])*w for k in (0,1));t=tid((p[0]+q[0])/2,(p[1]+q[1])/2)
  yield t,roundpt(p),roundpt(q)
road_ids=set()
for p in sorted((S/'roads/osm').glob('*.geojson.gz')):
 for f in json.loads(gzip.decompress(p.read_bytes()))['features']:
  tags=f['properties']['tags']; kind=tags.get('highway','').removesuffix('_link');geo=f['geometry']
  if kind not in WIDTH or geo['type']!='LineString' or tags.get('tunnel')=='yes' or tags.get('bridge')=='yes':continue
  width=WIDTH[kind]; paths=[]
  for a,b in zip(geo['coordinates'],geo['coordinates'][1:]):
   for t,x,y in segments(local(a),local(b)):
    if not inside(t) or core(t) or x==y:continue
    if paths and paths[-1][0]==t and paths[-1][1][-1]==x:paths[-1][1].append(y)
    else:paths.append((t,[x,y]))
  for j,(t,pts) in enumerate(paths):
   roads[t].append(dict(id=f['id']+'-view-'+str(j),name=tags.get('name',''),**{'class':kind},width=width,lanes=2 if width>5 else 1,oneway=tags.get('oneway')=='yes',sidewalkWidth=1.5 if kind in ['primary','secondary','tertiary','residential'] else 0,surface='asphalt',points=pts));road_ids.add(f['id'])
world=dict(core_world);world.update(id='haikou-city-development-preview',name='海口城市开发预览 · 独立 Aurora',worldBounds=dict(minX=-HALF,maxX=HALF,minZ=-HALF,maxZ=HALF),tileGrid=dict(tileSizeM=SIZE,gridCountX=2*HALF//SIZE,gridCountZ=2*HALF//SIZE,totalAreaKm2=(2*HALF)**2/1e6,preloadRadiusM=280,unloadRadiusM=400))
tiles=list(core_world['tiles']); count_b=sum(len(v) for v in buildings.values());count_r=sum(len(v) for v in roads.values())
for i in range(-HALF//SIZE,HALF//SIZE):
 for j in range(-HALF//SIZE,HALF//SIZE):
  t=(i,j)
  if core(t):continue
  b=bounds(t); name=f'city_{i}_{j}'; heights=[ground(b['minX']+x*SIZE/(N-1),b['minZ']+z*SIZE/(N-1)) for z in range(N) for x in range(N)]
  data=dict(schema='aurora-city-tile-v2',id=name,tx=i,tz=j,bounds=b,terrain=dict(minX=b['minX'],minZ=b['minZ'],cellSize=SIZE/(N-1),nx=N,nz=N,heights=heights),hasSeawall=False,buildings=buildings[t],roads=roads[t],compounds=[],vegetation=[],vehicles=[],streetLights=[],props=[])
  p=OUT/'tiles'/f'{name}.aurora.json';dump(p,data)
  tiles.append(dict(id=name,tx=i,tz=j,url=f'/assets/scenes/haikou-city/tiles/{name}.aurora.json',bounds=b,bytes=p.stat().st_size,counts=dict(buildings=len(data['buildings']),roads=len(data['roads']),qilouArcades=0,vegetation=0,vehicles=0,streetLights=0,props=0)))
# Original 8815 R3 team landmarks; no old runtime modules or assets.
modelroot=ROOT/'assets/icons-r3'
landmarks=[]
for icon in json.loads((modelroot/'manifest.json').read_text())['icons']:
 ident=icon['id'];x,z=local(icon['anchor'])
 y=icon.get('absoluteWorldY',ground(x,z)+icon.get('groundOffset',0)+0.08)
 filenames=[]
 for kind in ('geometry','farGeometry'):
  entry=icon[kind];src=modelroot/entry['path'];fn=src.name
  dest=OUT/'landmarks'/fn;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(src,dest);filenames.append(fn)
 shots=[]
 for shot in icon['shots']:
  if 'eye' not in shot or 'target' not in shot:continue
  p=shot['eye'];t=shot['target']
  shots.append(dict(id='icon_'+shot['id'],name=shot['name'],pos=[x+p[0],y+p[1],z+p[2]],target=[x+t[0],y+t[1],z+t[2]],fov=shot.get('fov',45),hour=shot.get('hour',12),weather=shot.get('weather','clear')))
 landmarks.append(dict(id=ident,name=icon['name'],x=x,y=y,z=z,near=filenames[0],far=filenames[1],nearRadius=icon['lodNearM'],farRadius=icon['unloadRadiusM'],collision='visual_only',shots=shots))
world['landmarks']=landmarks
world['tiles']=tiles;world['totals']={k:sum(t['counts'].get(k,0) for t in tiles) for k in ('buildings','roads','qilouArcades','vegetation','vehicles','streetLights','props')}
world['sourceNotes']={'buildings':'3D-GloBFP CC BY 4.0, modeled 2020 heights; simplified exteriors and inferred colors','roads':'OSM ODbL 1.0, inferred widths; bridge/tunnel segments excluded','terrain':'Copernicus DSM EGM2008, visual approximation; missing samples use zero; core boundary blended','coveredRectangleNotAdministrativeBoundary':True,'unknownTerrainSamples':unknown,'sourceBuildingCandidates':source_count,'newBuildings':count_b,'newRoadSourceIds':len(road_ids)}
dump(OUT/'world.aurora.json',world)
print('Generated',len(tiles),'tiles',world['totals'],'source rows',source_count,'new roads source ids',len(road_ids),'unknown terrain samples',unknown)
