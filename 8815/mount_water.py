#!/usr/bin/env python3
"""Private loopback asset data hook. Reuses 8815's loaders; never writes stock or overlay."""
import gzip,hashlib,io,json,math,re,urllib.parse
PARENT='df3303200f4c205958c9883e26f1c33273dfeba843c2171db4fe868f6e52f7c8'
REV='648759104e4518b8'
SCHEMA='hainan.icons.water-proposal.v1'
ASSET_SCRIPT='assets/delivery-index-a4d5994c55cc8c8a117e94e3.js'
INDEX='city/index.bin.gz'
OVERVIEW='city/overview-lite.bin.gz'
OVERVIEW_PIN='70bf68f487951206249de9f00c68002a141c3b3df91ed0877acff9fc04e9ff32'
NATIVE_WORKER='assets/tile.worker-CLVxuCzz.js'
WORKER_PIN='218ccc17be49c2a13ad12d19f10eb1ce99b0fed0418d223a90fc6ba305b17b5c'
TERRAIN_PIN='34034f9b8791ab01fcc7921918d25ddab5a698478f97976ead2e8616043302ca'
SUPPORT_MIME='application/octet-stream'
TILE_RE=re.compile(r'-?\d{1,2}_-?\d{1,2}')
def sha(b):return hashlib.sha256(b).hexdigest()
def canon(o):return json.dumps(o,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode()
def uncompress(b,limit):
 with gzip.GzipFile(fileobj=io.BytesIO(b)) as f: data=f.read(limit+1)
 if len(data)>limit:raise ValueError('compressed asset exceeds scoped verification cap')
 return json.loads(data)
def read_identity(view,key,size_limit=3_000_000,required=None):
 with view.resource(key) as (src,identity):
  if required is not None and identity[0]!=required:raise ValueError('manifest hash changed: '+key)
  if not 0<identity[1]<=size_limit:raise ValueError('bad manifest length: '+key)
  b=src.read(size_limit+1)
 if len(b)!=identity[1] or sha(b)!=identity[0]:raise ValueError('asset bytes changed: '+key)
 return b

def split_script(data):
 m=re.fullmatch(rb'export const publicAssets=(.+);\s*export const collisionDelivery=(.+);\s*',data,re.S)
 if m is None:raise ValueError('unknown transport module envelope')
 return m[1],m[2]

def check_ring(flat):
 if not isinstance(flat,list) or len(flat)%2 or not 6<=len(flat)<=5000:raise ValueError('invalid water ring')
 if not all(type(x)==int and 0<=x<=10000 for x in flat):raise ValueError('water ring beyond owner!')
 pts=list(zip(flat[::2],flat[1::2]))
 if len(set(pts))!=len(pts):raise ValueError('water ring has duplicate vertices')
 return sum(x*t-y*s for (x,y),(s,t) in zip(pts,pts[1:]+pts[:1]))

def install_water_datum(view,records,areas,y):
 if type(y) not in (int,float) or not .10<=y<=.20:raise ValueError('unapproved or missing signed coastal game datum')
 raw=read_identity(view,'game/'+NATIVE_WORKER,4_000_000,WORKER_PIN)
 # These hashed anchors fail closed after any engine change. The replacements do not
 # alter shaders or collision code: keep original basin/geometry composition and
 # explicitly classify only the new exact owner rows for the shared native-height call.
 def once(b,a,z):
  if b.count(a)!=1:raise ValueError('native water anchor missing, upstream changed')
  return b.replace(a,z,1)
 a=b'O=mV(R.ix,R.iz,R.w.map(se=>se.map(fe=>K(fe)))),Z=[...Vk(O.landWater),...O.authored.map(se=>se.polygon)],J=se=>{if(!o.isFullElevation)return tf;'
 z=b'iconsR4Own=iconsR4WaterStock[L]??R.w.length,O=mV(R.ix,R.iz,R.w.slice(0,iconsR4Own).map(se=>se.map(fe=>K(fe)))),iconsR4Coast=R.w.slice(iconsR4Own).map(se=>se.map(fe=>K(fe))),Z=[...Vk(O.landWater),...O.authored.map(se=>se.polygon),...iconsR4Coast],J=se=>{if(iconsR4Coast.includes(se))return iconsR4CoastY;if(!o.isFullElevation)return tf;'
 raw=once(raw,a,z)
 raw=once(raw,b'waterInput:O,waterPolygons:Z,waterHeight:J,',b'iconsR4Coast,waterInput:O,waterPolygons:Z,waterHeight:J,')
 raw=once(raw,b'};if(B)x([b],1);else if(!y)x([b],w.length?2:0);',b'};if(t.iconsR4Coast.includes(b))x([b],2);else if(B)x([b],1);else if(!y)x([b],w.length?2:0);')
 raw=once(raw,b'new r$(this.config.waterBasins,(o,n)=>e.heightAt(o,n),',b'new r$(this.config.waterBasins.filter(x=>!iconsR4IsolatedOverview.has(JSON.stringify(Array.isArray(x)?x:x.polygon))),(o,n)=>e.heightAt(o,n),')
 # Derived worker is served locally in memory. No stock source is transferred to the deliverable.
 meta=b'const iconsR4WaterStock='+canon(records)+b', iconsR4CoastY='+canon(y)+b', iconsR4IsolatedOverview=new Set('+canon(areas)+b'.map(x=>JSON.stringify(x)));\n'
 return meta+raw

def build_mount(view,active,contract_bytes,expected_contract):
 if active!=PARENT or sha(contract_bytes)!=expected_contract:raise ValueError('only explicit pinned private 8815 sidecar allowed')
 j=json.loads(contract_bytes)
 if j.get('schema')!=SCHEMA or j.get('mapRevision')!=REV or j.get('overlay')!=active:raise ValueError('unexpected sidecar envelope')
 stock=read_identity(view,'game/'+ASSET_SCRIPT,required=j['transportSHA256'])
 public,collision=split_script(stock)
 assets=json.loads(public)
 def checked(rel,expected=None,max_size=3_000_000):
  h,n=assets[rel]
  if expected is not None and h!=expected:raise ValueError('transport input hash changed: '+rel)
  b=read_identity(view,f'game/assets/public/{h}/{rel}',max_size,h)
  if len(b)!=n:raise ValueError('transport input size changed: '+rel)
  return b
 index=uncompress(checked(INDEX,j['signedIndexSHA256']),600_000)
 if index['revision']!=REV or index['tileSize']!=1000:raise ValueError('unsupported native world owner grid')
 known={f'{x}_{z}' for x,z,*_ in index['tiles']}
 routes={};proof=[];counts={}
 def append_asset(rel,obj):
  # deterministic archive; old path and old byte digest are never replaced.
  b=gzip.compress(canon(obj),compresslevel=6,mtime=0);new=sha(b)
  q=('/assets/public/'+new+'/'+rel)
  routes[q]=(b,SUPPORT_MIME);old=assets[rel][0]
  assets[rel]=[new,len(b)]
  proof.append({'source':rel,'baseSHA256':old,'mountedSHA256':new,'bytes':len(b),'publicPath':q})
  return proof[-1]
 if not 1<=len(j['tiles'])<=80:raise ValueError('scope is not a small coastal preview')
 for key,row in j['tiles'].items():
  if not TILE_RE.fullmatch(key) or key not in known:raise ValueError('unknown signed tile owner')
  rel=f'city/tiles/{key}.bin.gz'
  if f'city/tiles/{key}.compact.bin.gz' in assets:raise ValueError('compact tile would bypass sidecar')
  t=uncompress(checked(rel,row['sha256'],250_000),1_300_000)
  if f"{t['ix']}_{t['iz']}"!=key or sha(canon(t['w']))!=row['keepWaterSHA256'] or len(t['b'])!=row['originalBuildingRows']:
   raise ValueError('signed baseline water or city buildings changed')
  added=row['added']
  if not isinstance(added,list) or not 1<=len(added)<=100:raise ValueError('invalid water rows')
  for poly in added:
   if not isinstance(poly,list) or not 1<=len(poly)<=120 or check_ring(poly[0])<=0 or any(check_ring(r)>=0 for r in poly[1:]):
    raise ValueError('water ring winding or exterior changed')
  counts[key]=len(t['w']);t['w']=[*t['w'],*added]
  append_asset(rel,t).update(added=len(added),preservedWater=len(t['w'])-len(added),owner=key)
 ov=uncompress(checked(OVERVIEW,OVERVIEW_PIN),5_000_000)
 if ov['origin']!=index['origin'] or any(a.get('id')=='icons-r4-evidence-coast' for a in ov['areas']):raise ValueError('unknown overview / duplicate coast')
 op=j['overviewPolygons']
 if not 1<=len(op)<=30:raise ValueError('unsupported coastal water basin')
 for poly in op:
  if not 1<=len(poly)<=300:raise ValueError('bad overview water polygon')
  for ring in poly:
   if not 3<=len(ring)<=16000 or any(len(pair)!=2 or not all(type(v) in (int,float) and math.isfinite(v) and -16000<=v<=1000 for v in pair) for pair in ring):
    raise ValueError('overview water outside independently checked confidence area')
 ov['areas'].append({'id':'icons-r4-evidence-coast','name':'海口沿岸（8815私有核对）','kind':'sea','naturalRipples':True,'polygons':op})
 append_asset(OVERVIEW,ov).update(addedWaterBasins=len(op),preservedAreas=len(ov['areas'])-1)
 worker=NATIVE_WORKER
 if j.get('datumSignedTerrainSHA256')!=TERRAIN_PIN or assets.get('city/terrain.bin.gz',[None])[0]!=TERRAIN_PIN:
  raise ValueError('unverified shared coast datum terrain provenance')
 blob=install_water_datum(view,counts,op,j['gameWaterY'])
 routes['/'+worker]=(blob,'text/javascript; charset=utf-8')
 # Keep the exact raw collision delivery table and every other resource value intact.
 # Only inspected public resource identities point to newly keyed bytes, never to stale alias hashes.
 body=b'export const publicAssets='+canon(assets)+b';\nexport const collisionDelivery='+collision+b';\n'
 routes['/'+ASSET_SCRIPT]=(body,'text/javascript; charset=utf-8')
 return routes,proof

def decorate(handler,routes,port):
 class WaterHandler(handler):
  def _serve(self,write):
   u=urllib.parse.urlsplit(self.path)
   if self.headers.get('Host')!=f'127.0.0.1:{port}' or u.scheme or u.netloc:
    self.send_error(403);return
   selection=routes.get(u.path)
   if selection is None:return super()._serve(write)
   b,mime=selection
   self.send_response(200)
   self.send_header('Content-Type',mime)
   self.send_header('Content-Length',str(len(b)))
   self.send_header('Cache-Control','no-store')
   self.send_header('X-Content-Type-Options','nosniff')
   self.send_header('X-HO-Dev-Overlay-SHA256',PARENT)
   self.send_header('X-HO-Icons-Water-Content-SHA256',sha(b))
   self.end_headers()
   if write:self.wfile.write(b)
 return WaterHandler
