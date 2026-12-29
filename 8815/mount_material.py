#!/usr/bin/env python3
"""Mount a strictly bounded official asphalt replacement on an already verified R4 private view."""
import hashlib,json,re,struct
NATIVE_SLOT='g-asphalt-worn'
TRANSPORT='/assets/delivery-index-a4d5994c55cc8c8a117e94e3.js'
OVERLAY='df3303200f4c205958c9883e26f1c33273dfeba843c2171db4fe868f6e52f7c8'
STOCK_CATALOG='da122d56cf77f111a78eb85c287bd9e5bffd1da06efd3ea4984a4e61fb2163c3'
NATIVE_ABI={
'Petting-CBnkSCHP.js':'923cf63b2e67323c52d52261dc4fadd25cd48451c255a1202a06e84a55639402',
'TextureTier-hLhfQLlw.js':'f59da711054599469f6821b12dd4bdf70eebe9a4571cb7456d09a629a374d715',
'NativeMaterialRegistry-BNnbpXf7.js':'c05092f843f5e943466957b29a038918706666482077b4aaf7c1ef4548901843'
}
REPL={
'standard':('city/textures/g-asphalt-worn.webp','e851ca09da13227332836ffd244d0114ef7764b60f6a36c814a9229f1162905e',512,'asphalt-standard.webp'),
'lite':('city/textures/lite/g-asphalt-worn.webp','e4477cf429525d820b0df51d4d755cd5a0225149aba1c0ad60c9d034f0fd0292',256,'asphalt-lite.webp')
}
def sha(b):return hashlib.sha256(b).hexdigest()
def split(data):
 m=re.fullmatch(rb'export const publicAssets=(.+);\s*export const collisionDelivery=(.+);\s*',data,re.S)
 if m is None:raise ValueError('faulty 8815 asset table')
 return json.loads(m[1]), m[2]
def read(view,path,pin,max_size):
 with view.resource(path) as (r,identity):
  if identity[0]!=pin or not 0<identity[1]<=max_size:raise ValueError('unverified stock bytes '+path)
  b=r.read(max_size+1)
 if len(b)!=identity[1] or sha(b)!=pin:raise ValueError('stock asset hash did not match '+path)
 return b
def parse_webp(b):
 if len(b)<30 or len(b)>800000 or b[:4]!=b'RIFF' or b[8:12]!=b'WEBP' or struct.unpack_from('<I',b,4)[0]+8!=len(b):raise ValueError('invalid compact WebP')
 cursor=12;sizes=[];allowed={b'VP8 ',b'VP8L',b'VP8X'}
 while cursor+8<=len(b):
  tag=b[cursor:cursor+4];n=struct.unpack_from('<I',b,cursor+4)[0];p=cursor+8
  if tag not in allowed or p+n>len(b):raise ValueError('reject metadata, alpha, animation or external dependencies')
  if tag==b'VP8 ':
   if n<10 or b[p+3:p+6]!=b'\x9d\x01\x2a':raise ValueError('invalid lossy image')
   w,h=struct.unpack_from('<HH',b,p+6);sizes.append((w&16383,h&16383))
  elif tag==b'VP8L':
   if n<5 or b[p]!=47:raise ValueError('invalid lossless image')
   bits=struct.unpack_from('<I',b,p+1)[0]
   if bits&(1<<28):raise ValueError('lossless alpha disallowed')
   sizes.append(((bits&16383)+1,((bits>>14)&16383)+1))
  elif n!=10 or b[p]!=0:raise ValueError('unexpected extended WebP feature')
  cursor=p+n+(n%2)
 if cursor!=len(b) or len(sizes)!=1:raise ValueError('exactly one static opaque image required')
 return sizes[0]
def build_material_routes(view,active,existing_r4_routes,receipt,expected_receipt_sha,load_file):
 """Returns (all_existing_routes_plus_material, proof); load_file only receives exact allowlisted names."""
 if active!=OVERLAY or sha(receipt)!=expected_receipt_sha:raise ValueError('unexpected base build or unpinned material binding')
 cfg=json.loads(receipt)
 if cfg.get('schema')!='hainan.icons.native-asphalt-material.v1' or cfg.get('sourceLicense')!='CC0-1.0' or cfg.get('asset')!='asphalt_track' or (cfg.get('nativeLayer'),cfg.get('nativeRepeatMetres'))!=(2,10):
  raise ValueError('unexpected material source')
 if cfg.get('mapTypesApplied')!=['diffuse/albedo (sRGB)'] or cfg['sourceTileMetres']*cfg['repeatCount']!=10:raise ValueError('UV or atlas channel changed')
 if not isinstance(existing_r4_routes,dict) or TRANSPORT not in existing_r4_routes or '/assets/tile.worker-CLVxuCzz.js' not in existing_r4_routes:
  raise ValueError('asphalt must mount on the exact already built R4 water/realism routes')
 out=dict(existing_r4_routes)
 original, collision=split(existing_r4_routes[TRANSPORT][0]);new=dict(original)
 cat='city/textures/textures.json'
 raw=read(view,f'game/assets/public/{STOCK_CATALOG}/{cat}',STOCK_CATALOG,10_000)
 catalog=json.loads(raw)
 native={k:read(view,'game/assets/'+k,p,2_000_000) for k,p in NATIVE_ABI.items()}
 main=native['Petting-CBnkSCHP.js']
 if b'f.grounds.map(S=>B3(' not in main or b'groundScale={value:f.grounds.map(a0=>1/a0.metres)}' not in main or b'groundMap:["sampler2DArray",0]' not in native['NativeMaterialRegistry-BNnbpXf7.js']:
  raise ValueError('atlas consumer ABI or texture-address semantics changed')
 if original.get(cat)!=[STOCK_CATALOG,len(raw)] or catalog['grounds'][2]!={'name':NATIVE_SLOT,'metres':10}:
  raise ValueError('asphalt slot or physical UV changed in this base')
 rows=[]
 for profile,(relative,old_sha,width,filename) in REPL.items():
  stock=read(view,f'game/assets/public/{old_sha}/{relative}',old_sha,800_000)
  if original.get(relative)!=[old_sha,len(stock)] or parse_webp(stock)!=(width,width):raise ValueError('stock slot cannot be safely identified')
  new_bytes=load_file(filename);info=cfg['outputs'][profile];digest=sha(new_bytes)
  if info['file']!=filename or digest!=info['sha256'] or info['bytes']!=len(new_bytes) or parse_webp(new_bytes)!=(width,width):
   raise ValueError('new material payload failed shape/identity check')
  uri='/assets/public/'+digest+'/'+relative
  if uri in out:raise ValueError('unexpected material route collision')
  out[uri]=(new_bytes,'image/webp');new[relative]=[digest,len(new_bytes)]
  rows.append({'profile':profile,'route':uri,'oldSHA256':old_sha,'diffuseSHA256':digest,'bytes':len(new_bytes),'nativeLayer':2,'dimension':[width,width]})
 out[TRANSPORT]=(b'export const publicAssets='+json.dumps(new,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()+b';\nexport const collisionDelivery='+collision+b';\n','text/javascript; charset=utf-8')
 if [k for k in original if original[k]!=new[k]]!=[k for k in original if k in {r[0] for r in REPL.values()}]:
  raise ValueError('unexpected unrelated material edits')
 return out,{'schema':'hainan.icons.mounted-native-asphalt.v1','overlay':active,'changed':rows,'unchangedFromR4':len(existing_r4_routes)-1,'nativeCollisionDeliveryBytesPreserved':True,'nativeGroundCatalogBytesPreserved':True,'authoredLumenUntouched':True,'nativeTextureLoadABI':NATIVE_ABI,'geometryAndNavigationUnchanged':True}
