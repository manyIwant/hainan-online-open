#!/usr/bin/env python3
"""Mount a reviewed Project ICONS bundle on an isolated private 8815 origin."""
import argparse
import gzip
import hashlib
import json
import pathlib
import re
import secrets
import tempfile
import sys
import urllib.parse
from dataclasses import dataclass

PIN = 'df3303200f4c205958c9883e26f1c33273dfeba843c2171db4fe868f6e52f7c8'
import os
PORT = int(os.environ.get('GENESIS_PORT','8818'))
if PORT not in (8818,8822):
    raise ValueError('unsupported loopback port')
URL_PREFIX = '/__icons/'
MANIFEST = 'manifest.json'
ENTRY = 'runtime/entry.mjs'
AREAS = {'bridge', 'sky', 'clock', 'runtime'}
SUFFIX_MIME = {'.mjs':'text/javascript; charset=utf-8', '.json':'application/json',
               '.glb':'model/gltf-binary', '.css':'text/css; charset=utf-8',
               '.webp':'image/webp', '.png':'image/png'}
NAME = re.compile(r'^[A-Za-z0-9][A-Za-z0-9._-]{0,99}$')
SHA = re.compile(r'^[a-f0-9]{64}$')
ENTRY_TAG = b'<script type="module" src="/__icons/runtime/entry.mjs"></script>'

@dataclass(frozen=True)
class Asset:
    file: pathlib.Path
    sha256: str
    size: int
    mime: str

def key_parts(key):
    if key == MANIFEST:
        return (key,)
    parts = key.split('/')
    if len(parts) != 2 or parts[0] not in AREAS or not NAME.fullmatch(parts[1]):
        raise ValueError('invalid reviewed route: ' + str(key))
    if pathlib.PurePosixPath(parts[1]).suffix not in SUFFIX_MIME:
        raise ValueError('unsupported bundle type')
    return tuple(parts)

def json_file(p, limit):
    if p.is_symlink() or not p.is_file() or p.stat().st_size > limit:
        raise ValueError('invalid JSON input file: ' + p.name)
    return json.loads(p.read_bytes())

def reviewed_bundle(root):
    if root.is_symlink() or not root.is_dir():
        raise ValueError('bundle folder missing or symlinked')
    root = root.resolve()
    registry = json_file(root / 'allowlist.json', 1024*1024)
    if set(registry) != {'schema', 'routes'} or registry['schema'] != 'hainan.project-icons.allowlist.v1':
        raise ValueError('unexpected allowlist schema')
    rows = registry['routes']
    if not isinstance(rows, dict) or len(rows) > 120 or not {MANIFEST, ENTRY} <= rows.keys():
        raise ValueError('allowlist missing manifest or entry point')
    routes = {}
    total = 0
    for key, row in rows.items():
        parts = key_parts(key)
        if (not isinstance(row, dict) or set(row) != {'sha256','bytes'}
            or not SHA.fullmatch(row['sha256']) or type(row['bytes']) is not int
            or not 0 < row['bytes'] <= 45*1024**2):
            raise ValueError('invalid pinned asset receipt: ' + key)
        p = root
        for part in parts:
            p /= part
            if p.is_symlink():
                raise ValueError('bundle contains symlink')
        if not p.is_file() or p.stat().st_size != row['bytes']:
            raise ValueError('bundle asset size mismatch: ' + key)
        with p.open('rb') as f:
            h = hashlib.sha256()
            for block in iter(lambda: f.read(65536), b''):h.update(block)
        if h.hexdigest() != row['sha256']:
            raise ValueError('bundle asset digest mismatch: ' + key)
        total += row['bytes']
        routes[key] = Asset(p,h.hexdigest(),row['bytes'],SUFFIX_MIME[p.suffix])
    if total > 95*1024**2:raise ValueError('non-minimal bundle exceeds review cap')
    m = json_file(routes[MANIFEST].file, 1024*1024)
    if m.get('schema') != 'hainan.project-icons.v1':
        raise ValueError('unexpected landmark manifest schema')
    ids = set()
    for icon in m.get('icons', []):
        key = icon.get('id')
        if key not in AREAS-{'runtime'} or key in ids:
            raise ValueError('unknown/repeated landmark')
        ids.add(key)
        a = icon.get('anchor')
        if not (isinstance(a,list) and len(a)==2 and 110.2<a[0]<110.5 and 19.9<a[1]<20.2):
            raise ValueError('landmark anchor outside Haikou')
        for field in ['geometry','collision','farGeometry']:
            x=icon.get(field)
            if x is None and field in ('collision','farGeometry'):continue
            entries=x if isinstance(x,list) else [x]
            for x in entries:
                u=x.get('url','')
                if not u.startswith(URL_PREFIX+key+'/'):
                    raise ValueError('landmark output URL violates route policy')
                route=routes.get(u.removeprefix(URL_PREFIX))
                if not route or route.sha256!=x.get('sha256'):
                    raise ValueError('manifest disagrees with pinned route')
    if not ids:raise ValueError('no production landmark in bundle')
    return routes,ids,total

EXACT_ROUTE = 'runtime/exact-buildings.json'
EXACT_CONTRACT = 'a00dcdc0b11f126e2e92230f56f552f513194bfb4b3c5e1fc914e76ad354a737'
CITY_INDEX = '9253509cd0e42a3014a065af0578438b3892d2d372c579a0af0aa98548a477c9'
OLD_MASSING = '116905af6e3754b9f57c7c0d56ed3a9c76cd2e4bf782d2628f944c92e6ff1931'

def exact_mask(view, active, routes):
    reviewed=routes.get(EXACT_ROUTE)
    if reviewed is None:return None
    contract=reviewed.file.read_bytes()
    if (active != PIN or hashlib.sha256(contract).hexdigest() != EXACT_CONTRACT
            or reviewed.sha256 != EXACT_CONTRACT):
        raise ValueError('Icons exact replacement cannot prove safety for this build/contract')
    lineage=json.loads(contract)
    def read_content(rel, digest, zipped):
        key=f'game/assets/public/{digest}/{rel}'
        with view.resource(key) as (f, identity):
            if identity[0] != digest or not 1<=identity[1]<=200_000:raise ValueError('unexpected 8815 resource identity')
            b=f.read(200_001)
        if hashlib.sha256(b).hexdigest()!=digest:raise ValueError('8815 replacement input bytes changed')
        if zipped:
            import io
            with gzip.GzipFile(fileobj=io.BytesIO(b)) as f:b=f.read(2_000_001)
            if len(b)>2_000_000:raise ValueError('unexpected expanded 8815 resource')
        return json.loads(b)
    ix=read_content('city/index.bin.gz',CITY_INDEX,True)
    revision=ix['revision']
    if revision!=lineage['tileRevision'] or lineage['overlay']!=active:
        raise ValueError('unknown city building order revision')
    # Under the pinned 8815 index this old secondary data is rejected by the native worker.
    # Refuse to shadow an existing applicable massing patch rather than wiping its rows.
    if read_content('city/massing-patches.json',OLD_MASSING,False)['tileRevision']==revision:
        raise ValueError('not replacing any active native massing data')
    def canon(v):
        return hashlib.sha256(json.dumps(v,separators=(',',':'),allow_nan=False).encode()).hexdigest()
    tiles={}
    for key,source in lineage['tiles'].items():
        tile=read_content(f'city/tiles/{key}.bin.gz',source['signedBlobSHA256'],True)
        row=source['row'];entries=tile['b']
        if (f"{tile['ix']}_{tile['iz']}"!=key or len(entries)!=source['buildingCount']
                or not 0<=row<len(entries) or canon(entries)!=source['canonicalListSHA256']
                or canon(entries[row])!=source['canonicalRowSHA256']):
            raise ValueError('building source ID no longer matches signed tile row: '+key)
        tiles[key]={'s':[row]}
    return json.dumps({'v':1,'tileRevision':revision,'tiles':tiles},sort_keys=True,separators=(',',':')).encode()

def display_labels(text):
    # Keep internal IDs, worker data and attribution untouched.
    for old,new in (('南宁伞具店','海南伞具店'),('青秀雨巷','椰城雨巷'),
                    ('北海限定','滨海限定'),('邕江 / 世纪大桥','海甸溪 / 世纪大桥'),
                    ('NANNING PARASOL ATELIER','HAINAN PARASOL ATELIER')):
        text=text.replace(old,new)
    return text


def haikou_map(text, routes):
    """Supply local places through the pinned UI's existing location list."""
    from genesis.ingest import wgs
    catalog=json.loads(routes[MANIFEST].file.read_bytes())
    places=[]
    for icon in catalog['icons']:
        x,z=wgs(*icon['anchor'])
        places.append(dict(id='ho-'+icon['id'], name=icon['name'], en='Hainan Online',
                           x=x,z=z,kind='bridge' if icon['id']=='bridge' else 'place',
                           order=len(places),teleport=False))
    # The overview and user search still read the native Haikou search index.
    # Individual coordinates from the host city's baked-in POI arrays are not portable.
    expr = r'this\.places=\(e\.id==="nanning"\?jd:xo\)\(t,\[.*?\]\),this\.minimap\.setWorld'
    text,n=re.subn(expr,lambda m:'this.places='+json.dumps(places,ensure_ascii=False)+',this.minimap.setWorld',text)
    if n!=1:
        raise ValueError('unexpected 8815 place list')
    text,n=re.subn(r'Math\.hypot\(e-Ei\[0\],t-Ei\[1\]\)<=45\?\{[^}]+\}:ad\(this.searchIndex,e,t\)',
                   'ad(this.searchIndex,e,t)',text)
    if n!=1 or text.count('qa[fa(e,t)]')!=2:
        raise ValueError('unexpected district fallback')
    return text.replace('qa[fa(e,t)]','({zh:"海口",en:"HAIKOU"})')


def decorate(stock, view, active, port, routes, capture_dir=None, capture_token=None):
    massing=exact_mask(view,active,routes)
    motors={}
    root=pathlib.Path(__file__).resolve().parent/'motor'
    for alias,model in [('m01','m01_ebike'),('m02_scooter_lod1','m02_scooter'),('m03','m03_rickshaw'),('m05','m05_micro')]:
        uri='/native/'+alias+'.glb'
        payload=(root/model/(model+'_lod1.glb')).read_bytes()
        with view.resource('game'+uri) as (_,identity):
            if hashlib.sha256(payload).hexdigest()!=identity[0]:
                raise ValueError('MOTOR geometry differs from approved 8815 rig: '+model)
        motors[uri]=payload
    class Icons(stock(view,active,port)):
        def _bytes(self, data, mime, write, signature=None):
            self.send_response(200)
            self.send_header('Content-Length', str(len(data)))
            self.send_header('Content-Type',mime)
            self.send_header('Cache-Control','no-store')
            self.send_header('X-Content-Type-Options','nosniff')
            self.send_header('X-HO-Dev-Overlay-SHA256', active)
            self.send_header('X-HO-Icons-SHA256',signature or 'local-review-bootstrap')
            self.end_headers()
            if write:self.wfile.write(data)
        def _serve(self,write):
            try:
                path=urllib.parse.urlsplit(self.path)
                if self.headers.get('Host')!=f'127.0.0.1:{port}' or path.netloc or path.scheme:
                    self.send_error(403);return
                raw=path.path
                if raw in motors:
                    return self._bytes(motors[raw],'model/gltf-binary',write)
                if raw in ('/assets/startGame-BHCmz2UI.js','/assets/GameUI-46ua2qt_.js'):
                    with view.resource('game'+raw) as (f,_): text=f.read().decode()
                    # UI labels only. Keep route identifiers and the original external files.
                    text=re.sub(r'<span>北海限定伞[^\n]{1,120}?</span>','<span>已收集的雨伞可在背包里切换。</span>',text)
                    text=text.replace('南宁大桥','世纪大桥').replace('NANNING BRIDGE','CENTURY BRIDGE')
                    if raw.endswith('GameUI-46ua2qt_.js'):
                        text=haikou_map(text,routes)
                    text=display_labels(text)
                    text=text.replace('海口 Online','海南 Online')
                    return self._bytes(text.encode(),'text/javascript',write)
                if raw == '/assets/LanguagePicker-DO2gxQ8w.js':
                    with view.resource('game'+raw) as (f,_): data=f.read()
                    # Only the sign-in UI, never the account rules or registration protocol.
                    data=data.replace(b'<h1>NANNING ',b'<h1>HAINAN ')
                    data=data.replace('进入南宁'.encode(),'进入海南'.encode())
                    data=data.replace('海口 Online'.encode(),'海南 Online'.encode())
                    return self._bytes(data,'text/javascript',write)
                if raw in ('/assets/GMDebugOverlay-ni4c78E4.js','/assets/NameTag-DDSvvhw-.js','/assets/main-DiIRlPxv.js'):
                    with view.resource('game'+raw) as (f,_): data=f.read()
                    data=display_labels(data.decode()).encode()
                    data=data.replace('TinyEV 敞篷车'.encode(),b'MOTOR M05').replace(b'TINYEV CONVERTIBLE',b'MOTOR M05')
                    return self._bytes(data,'text/javascript',write)
                if raw == '/native/actors.js':
                    with view.resource('game'+raw) as (f,_): data=f.read()
                    # Keep the physics hierarchy, never restore host render layers on view switches.
                    data=data.replace(b'for(const [obj,mask] of layers)obj.layers.mask=mask',b'for(const obj of layers.keys())obj.layers.disableAll()')
                    return self._bytes(data,'text/javascript',write)
                if raw == '/haikou-ui/content/zh-CN.json':
                    with view.resource('game'+raw) as (f, _):
                        content=json.load(f)
                    content['intro']['eyebrow']['text']='HAINAN ONLINE'
                    content['intro']['title']['text']='海南'
                    product=content['product']
                    for k,v in [('wordmark','海南'),('wordmarkEn','HAINAN ONLINE')]:
                        product[k].update(text=v,source='海南 Online')
                    return self._bytes(json.dumps(content).encode(),'application/json',write)
                if raw == '/motor.js':
                    return self._bytes(pathlib.Path(__file__).with_name('motor.js').read_bytes(),'text/javascript',write)
                if raw == '/v1/announcements':
                    self.send_response(204);self.end_headers();return
                if raw == '/native/adapter.js':
                    with view.resource('game/native/adapter.js') as (f,_): code=f.read()
                    code=code.replace(b"assets: query.get('assets') !== 'original'",b"assets: true")
                    code=code.replace(b"api.assets = !api.assets",b"api.assets = true")
                    marker=b's.bloom *= .68'
                    if code.count(marker)!=1:raise ValueError('unexpected light adapter')
                    patch=b'const dusk=clamp(-sun.elevation/12); s.exposure*=1+dusk*.42; s.ambientIntensity+=dusk*.55; s.envIntensity+=dusk*.24; '
                    return self._bytes(code.replace(marker,patch+marker),'text/javascript',write)
                if raw in ('/','/index.html'):
                    with view.resource('game/index.html') as (f, _):data=f.read()
                    data=data.replace('海口 Online'.encode(),'海南 Online'.encode()).replace(b'<head>',b'<head><script src="/motor.js"></script>')
                    if data.count(b'</body>')!=1:raise ValueError('8815 entrypoint no longer has unique body')
                    bootstrap=(b'<script>window.__iconsCaptureToken=' + json.dumps(capture_token).encode()
                               +b';</script>') if capture_token else b''
                    return self._bytes(data.replace(b'</body>',bootstrap+ENTRY_TAG+b'<script type="module" src="/__genesis/horizon.mjs"></script></body>'), 'text/html; charset=utf-8',write)
                if raw == '/city/massing-patches.json' and massing is not None:
                    return self._bytes(massing,'application/json',write,hashlib.sha256(massing).hexdigest())
                if raw.startswith(URL_PREFIX):
                    pinned=routes.get(raw.removeprefix(URL_PREFIX))
                    if not pinned:self.send_error(404);return
                    data=pinned.file.read_bytes()
                    if len(data)!=pinned.size or hashlib.sha256(data).hexdigest()!=pinned.sha256:
                        self.send_error(409,'Pinned landmark asset changed; rebuild bundle');return
                    if port == 8822 and pinned.file.name == 'entry.mjs':
                        guard=b"location.port!=='8818'"
                        if data.count(guard)!=1:
                            raise ValueError('unknown R6 local port guard')
                        data=data.replace(guard,b"location.port!=='8822'").replace(b' 8818',b' 8822')
                        return self._bytes(data,pinned.mime,write,hashlib.sha256(data).hexdigest())
                    return self._bytes(data,pinned.mime,write,pinned.sha256)
                return super()._serve(write)
            except (BrokenPipeError,ConnectionResetError):
                return
            except (OSError,ValueError):
                self.send_error(422,'Icons copy cannot be mounted');return
        def do_POST(self):
            host=f'127.0.0.1:{port}'
            if (self.path!='/__icons/take' or capture_dir is None or not capture_token
                or self.headers.get('Host')!=host or self.headers.get('Origin')!='http://'+host
                or not secrets.compare_digest(self.headers.get('X-Icons-Token',''),capture_token)):
                self.send_error(403);return
            mime=self.headers.get('Content-Type','').split(';')[0].strip().lower()
            ext={'video/mp4':'.mp4','video/webm':'.webm'}.get(mime)
            try:n=int(self.headers.get('Content-Length','-1'))
            except ValueError:n=-1
            label=self.headers.get('X-Icons-Label','take')
            if not NAME.fullmatch(label):label='take'
            try:
                metadata_raw=self.headers.get('X-Icons-Receipt','{}')
                metadata=json.loads(metadata_raw) if len(metadata_raw)<=4096 else None
            except (ValueError,TypeError):metadata=None
            if not ext or not 1024<=n<=240_000_000 or not isinstance(metadata,dict):
                self.send_error(400);return
            fp=None
            try:
                self.connection.settimeout(25)
                h=hashlib.sha256()
                with tempfile.NamedTemporaryFile(dir=capture_dir,prefix=label+'-',suffix=ext,delete=False) as f:
                    fp=pathlib.Path(f.name)
                    remaining=n
                    while remaining:
                        data=self.rfile.read(min(remaining,1048576))
                        if not data:raise OSError('incomplete capture body')
                        h.update(data);f.write(data);remaining-=len(data)
                conf=dict(file=fp.name,bytes=n,sha256=h.hexdigest(),parentOverlaySha256=active,capture=metadata)
                with fp.with_suffix('.receipt.json').open('x') as f:json.dump(conf,f,ensure_ascii=False)
            except OSError:
                if fp is not None:fp.unlink(missing_ok=True)
                self.send_error(422);return
            self._bytes(json.dumps(conf).encode(),'application/json',True,h.hexdigest())
    return Icons

def assemble(view, active, port, stock, routes, captures=None, take_token=None):
    """Use one verified mount graph for loopback and the browser distribution."""
    # Assemble the unchanged R3 exact-identity replacement before wrapping the water routes.
    parent=decorate(stock,view,active,port,routes,captures,take_token)
    water=routes.get('runtime/water-sidecar.json')
    if not water:
        raise ValueError('R4 requires a pinned native shoreline package')
    m=json_file(routes[MANIFEST].file,1024*1024)
    dsc=m.get('reviewedWaterFile',{})
    if dsc.get('url')!='/__icons/runtime/water-sidecar.json' or dsc.get('sha256')!=water.sha256:
        raise ValueError('R4 shoreline manifest disagrees with allowlist')
    import mount_water
    transport,proof=mount_water.build_mount(view,active,water.file.read_bytes(),water.sha256)
    print(json.dumps({'R4NativeCoast':True,'modifiedAssets':len(proof),'httpRoutes':len(transport),'originalOverlay':active,
                      'runtimeStarted':False,'shotsRecorded':False}),flush=True)
    material=routes.get('runtime/material-binding.json')
    descriptor=m.get('reviewedNativeMaterial',{})
    if not material or descriptor.get('url')!='/__icons/runtime/material-binding.json' or descriptor.get('sha256')!=material.sha256:
        raise ValueError('R5 asphalt binding does not match pinned catalogue')
    def load_bound(name):
        row=routes.get('runtime/'+name)
        if not row:raise ValueError('unreviewed native image slot '+name)
        data=row.file.read_bytes()
        if len(data)!=row.size or hashlib.sha256(data).hexdigest()!=row.sha256:raise ValueError('native image mutated')
        return data
    import mount_material
    transport,mat_proof=mount_material.build_material_routes(view,active,transport,material.file.read_bytes(),material.sha256,load_bound)
    print(json.dumps(dict(nativeRoadMaterial=mat_proof,recordingHold=True)),flush=True)
    sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]))
    from genesis.mount import mount
    from genesis.delivery import decorate as city_transport
    mounted = mount(view,transport)
    return city_transport(mount_water.decorate(parent,mounted,port),view,mounted,port), mounted


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--bundle', required=True,type=pathlib.Path)
    p.add_argument('--tools',type=pathlib.Path,help='Directory containing private preview dev_delta.py')
    p.add_argument('--base',type=pathlib.Path)
    p.add_argument('--signed',type=pathlib.Path)
    p.add_argument('--state',type=pathlib.Path,help='Existing 8815 isolated overlay state; keep old versions unchanged')
    p.add_argument('--captures',type=pathlib.Path,help='Explicit local directory for user-triggered game-only captures')
    p.add_argument('--check-bundle',action='store_true')
    a=p.parse_args(argv)
    routes,ids,total=reviewed_bundle(a.bundle)
    print(json.dumps(dict(port=PORT,ids=sorted(ids),files=len(routes),bytes=total,base_overlay=PIN,local_origin=f'http://127.0.0.1:{PORT}',native_engine_started=False)),flush=True)
    if a.check_bundle:return
    if not all([a.tools,a.base,a.signed,a.state]):p.error('--tools, --base, --signed and --state are required to launch')
    if 'dev_delta' not in sys.modules:
        sys.path.append(str(a.tools.resolve()))
    import dev_delta as d
    stock=d.make_handler
    take_token=None
    if a.captures:
        if a.captures.is_symlink():p.error('capture folder cannot be a symlink')
        a.captures.mkdir(mode=0o700,parents=True,exist_ok=True)
        if not a.captures.is_dir():p.error('capture folder is invalid')
        take_token=secrets.token_urlsafe(32)
    def make(view,active,port):
        return assemble(view, active, port, stock, routes, a.captures, take_token)[0]
    d.make_handler=make
    try:d.serve(a.base,a.signed,a.state,PIN,PORT,True)
    finally:d.make_handler=stock

if __name__=='__main__':main()
