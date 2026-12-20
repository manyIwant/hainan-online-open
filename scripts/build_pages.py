"""Build the project-path Pages tree from verified browser bytes, never the Mac preview folder."""
import argparse
from datetime import datetime, timezone
import gzip
import json
from pathlib import Path
import re
import sys
import subprocess
from pages_audit import (ADDRESS, ROOT, SITE, BASE, VERSION, PIN, INDEX, git,
                         check_content, check_path, sha)

sys.path.insert(0,str(ROOT/'8815'))
from launch_icons import reviewed_bundle
from mount_material import split
from web_bundles import bundle_site

LOADER = 'assets/GLTFLoader-6nDolQch.js'
WORLD = '648759104e4518b8'
EXTRAS = ('bootstrap.js','launch.mjs','pilot.mjs','sw.js','overlay.css','credits.txt','manifest.webmanifest',
          'notosanssc-OFL.txt','barlowcondensed-OFL.txt','dmsans-OFL.txt',
          'meshoptimizer-LICENSE.txt','three-LICENSE.txt')
R6 = ('manifest.json','runtime/entry.mjs','runtime/core.mjs','runtime/city.mjs',
      'runtime/frame-context.mjs','runtime/capture.mjs')
PROOF = """const base=new URL('../../',import.meta.url);
 if (!['SITE','http://127.0.0.1:8831/hainan-online-open/'].includes(base.href) ||
     location.origin!==base.origin || !location.pathname.startsWith(base.pathname))throw Error('未知发布路径');
 const proof=await fetch(new URL('LOADER',base),{mode:'same-origin',redirect:'error'});
 const actual=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',await proof.arrayBuffer())),n=>n.toString(16).padStart(2,'0')).join('');
 if(!proof.ok||actual!=='DIGEST'||PIN!=='PARENT')throw Error('客户端版本校验失败');
 """
HEAD = """<meta name="referrer" content="no-referrer">
    <meta http-equiv="Content-Security-Policy" content="default-src 'self'; img-src 'self' blob: data:; media-src 'self' blob: data:; script-src 'self' 'wasm-unsafe-eval' blob:; style-src 'self' 'unsafe-inline'; font-src 'self' data:; worker-src 'self' blob:; connect-src 'self' blob: data:; object-src 'none'; base-uri 'none'; form-action 'none'">
    <link rel="stylesheet" href="./overlay.css">
    <script src="./bootstrap.js"></script>"""
LOADING = """<div id="web-loading" role="status"><b>海南 Online</b><span>正在载入海口 · 8815</span><i></i></div>
    <div id="web-retry" role="alert">游戏文件未载入，请检查网络。<a href="./">重新加载</a></div>"""


def replace(s, before, after):
    if s.count(before) != 1:
        raise ValueError('source changed at '+before[:55])
    return s.replace(before,after)


def adapt(key, raw, meta, loader_hash):
    if key.startswith('assets/public/') or Path(key).suffix not in {'.js','.mjs','.css','.html','.json'}:
        return raw
    if key.startswith(('city/', 'fonts/')) or key==INDEX:
        return raw
    s=raw.decode()
    if key=='index.html':
        s=replace(s,'<head>','<head>\n    '+HEAD)
        s=replace(s,'<body>','<body>\n    '+LOADING)
        s=replace(s,'<link rel="icon" type="image/png" sizes="32x32" href="./favicon-32.png" />','')
        s,n=re.subn(r'<script type="module"(?: crossorigin)? src=', '<script type="application/x-8815" data-engine-src=', s)
        if n!=4:
            raise ValueError('native module list changed')
        s=replace(s,'</body>','<script type="module" src="./launch.mjs"></script></body>')
        s=s.replace('src="/','src="./')
    elif key=='haikou-ui/config.json':
        ui=json.loads(s)
        ui['overviewUrl']=BASE+ui['overviewUrl'].lstrip('/')
        ui.pop('note',None)
        s=json.dumps(ui,ensure_ascii=False)
    elif key.startswith('native/'):
        s=s.replace("'/native/", "'"+BASE+"native/").replace("'/assets/", "'"+BASE+"assets/")
    elif key=='assets/startGame-BHCmz2UI.js':
        # Equivalent to the original loopback server's 204 response for offline SSE.
        s=replace(s,'const t=this.stream=new EventSource(new URL("v1/announcements",this.endpoint));',
                  'if(location.pathname.startsWith("'+BASE+'"))return;const t=this.stream=new EventSource(new URL("v1/announcements",this.endpoint));')
    elif key=='__icons/runtime/entry.mjs':
        old=s[s.index("if(!['127.0.0.1'"):s.index('const m=validCatalog')]
        if 'X-HO-Dev-Overlay-SHA256' not in old or '8818' not in old:
            raise ValueError('unexpected Icons proof')
        s=replace(s,old,PROOF.replace('SITE',SITE).replace('LOADER',LOADER)
                  .replace('DIGEST',loader_hash).replace('PARENT',PIN))
        s=s.replace("fetch('/__icons/", "fetch('"+BASE+"__icons/")
        s=replace(s,'details.open=true','details.open=false')
        s=replace(s," const opts=()=>",''' if(new URLSearchParams(location.search).has('spatial')){
   const {pilotButtons}=await import('../../pilot.mjs');
   pilotButtons({state,controls,button,details,status,summary});
 }
 const opts=()=>''')
        s=replace(s,'海口城市名片 · 摄影','城市摄影 · 8815')
        label='v'+meta['version']+'  ·  '+meta['commit'][:12]+'  ·  '+meta['buildTime']
        s=replace(s,'details.append(summary);',"""details.append(summary);
 const info=text('small',LABEL+'  ·  '),license=text('a','作品署名');
 license.href='./credits.txt';license.target='_blank';license.rel='noopener';info.append(license);details.append(info);""".replace('LABEL',json.dumps(label)))
        start = s.index("if(upload&&window.__iconsCaptureToken)")
        suffix = "}else {receipt.downloadFallbackRequested=true;downloadTake();}"
        end = s.index(suffix, start)+len(suffix)
        s = s[:start] + 'downloadTake();' + s[end:]

    elif key=='__icons/runtime/core.mjs':
        s=replace(s,'fetch(d.url,',"fetch('"+BASE+"'+d.url.slice(1),")
    elif key=='__genesis/horizon.mjs':
        old="window.location.hostname==='127.0.0.1' &&\n    ['8818','8822'].includes(window.location.port)"
        s=replace(s,old,"window.location.pathname.startsWith('"+BASE+"')")
    if key.startswith('__icons/runtime/'):
        s=s.replace("import('/assets/","import('"+BASE+"assets/")
    if key.endswith(('.js','.css')) and '/ui/' in s:
        s=re.sub(r"""(["'`(])/ui/""",r"\1"+BASE+'ui/',s)
    return s.encode()


def build(src,out):
    if out.exists() and (out.is_symlink() or any(out.iterdir())):
        raise ValueError('use a fresh, empty staging directory')
    out.mkdir(parents=True,exist_ok=True)
    assets, collision=split((src/INDEX).read_bytes())
    rows=reviewed_bundle(ROOT/'8815/bundle')[0]
    meta=dict(schema='hainan.pages.v2',version=VERSION,commit=git('rev-parse','HEAD').decode().strip(),
              buildTime=datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace('+00:00','Z'),
              branch='collaboration/8815-convergence',engine='8815',revision=WORLD,
              publicAssets=len(assets),tiles=2394,overlay=PIN,site=SITE,mode='single-player')
    loader_hash=sha((src/LOADER).read_bytes())
    seen=set()
    def emit(name, data):
        if name in seen:
            raise ValueError('duplicate target '+name)
        seen.add(name)
        dest=out/name
        dest.parent.mkdir(parents=True,exist_ok=True)
        data=adapt(name,data,meta,loader_hash)
        dest.write_bytes(data)
    active={'assets/public/'+h+'/'+rel:n for rel,(h,n) in assets.items()}
    for f in src.rglob('*'):
        if f.is_symlink():
            raise ValueError('linked file')
        if not f.is_file():
            continue
        name=f.relative_to(src).as_posix()
        check_path(name)
        data=f.read_bytes()
        check_content(name,data)
        address=ADDRESS.fullmatch(name)
        if address:
            if active.pop(name,None)!=len(data):
                raise ValueError('not an active address '+name)
            rel=address[2]
            # Raw worker fetches and img/audio tags use the same reviewed bytes.
            if (not rel.startswith(('city/tiles/','city/appearance/','city/styles/','city/streets/'))
                or '/index.' in rel):
                if not (src/rel).exists():
                    emit(rel,data)
        emit(name,data)
    if active:
        raise ValueError('missing delivery files '+str(list(active)[:2]))
    index=json.loads(gzip.decompress((out/'city/index.bin.gz').read_bytes()))
    owners={f'{x}_{z}' for x,z,*_ in index['tiles']}
    if (index['revision']!=WORLD or len(owners)!=2394 or len(index['tiles'])!=len(owners)
        or {'city/tiles/'+k+'.bin.gz' for k in owners} != {k for k in assets if k.startswith('city/tiles/')}):
        raise ValueError('incomplete city')
    # Only the three approved experimental owners have a Genesis life sidecar.
    if {k for k in assets if k.startswith('city/life/')} != {
        'city/life/'+k+'.bin.gz' for k in ('index','-4_3','-6_-4','-8_-3')}:
        raise ValueError('pilot scope changed')
    for name, row in rows.items():
        if name in R6 or name.split('/')[0] in ('bridge','clock','sky'):
            emit('__icons/'+name,row.file.read_bytes())
    emit('__genesis/horizon.mjs',(ROOT/'genesis/horizon.mjs').read_bytes())
    emit('motor.js',(ROOT/'8815/motor.js').read_bytes())
    emit('NOTO.txt',(ROOT/'8815/LETTERING-NOTO-LICENSE.txt').read_bytes())
    for name in EXTRAS:
        emit(name,(ROOT/'pages'/name).read_bytes())
    emit('build-info.json',(json.dumps(meta,indent=2)+'\n').encode())
    subprocess.run(['node',str(ROOT/'scripts/pilot_worker.mjs'),str(out),'--stage'],check=True)
    from minimap import stage as stage_minimap
    stage_minimap(out,assets)
    bundle_site(out,assets)
    print('Staged',len(seen),'files',json.dumps(meta))
    return meta


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('source',type=Path)
    ap.add_argument('out',type=Path)
    args=ap.parse_args()
    build(args.source,args.out)
