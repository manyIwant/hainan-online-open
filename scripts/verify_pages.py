"""Check the deployed project URL or a freshly staged directory, including native streaming bytes."""
import argparse
import gzip
import json
from pathlib import Path
import re
import sys
from urllib.request import urlopen, Request
from pages_audit import SITE, ROOT, PIN, INDEX, sha, check_content, git
sys.path.insert(0,str(ROOT/'8815'))
from mount_material import split


def require(value, message):
    if not value:
        raise ValueError(message)


def verify(folder=None):
    head=git('rev-parse','HEAD').decode().strip()
    def read(name):
        if folder:
            return (folder/name).read_bytes()
        url=SITE+name+'?build='+head[:12]
        with urlopen(Request(url,headers={'Cache-Control':'no-cache','Accept-Encoding':'identity'}),timeout=35) as r:
            require(r.status==200 and r.url==url, 'unexpected response '+name)
            if name.endswith(('.mjs','.js')):
                require('javascript' in r.headers.get('Content-Type',''), 'module MIME '+name)
            return r.read()
    m=json.loads(read('build-info.json'))
    require(m['commit']==head and m['overlay']==PIN and m['site']==SITE and m['engine']=='8815',
            'deployed build differs from checkout')
    html=read('index.html' if folder else '').decode()
    require('id="app"' in html and 'assets/siteEntry-' in html and '127.0.0.1' not in html, 'no native entry')
    names=re.findall(r'(?:src|href)="\./([^"]+)"', html)
    require(len(names)>=10, 'incomplete launch page')
    for name in names:
        require(bool(read(name)),'empty '+name)
    assets, collision=split(read(INDEX))
    require(len(assets)==m['publicAssets'] and bool(json.loads(collision)), 'incomplete delivery')
    def address(key):
        h,n=assets[key]
        data=read('assets/public/'+h+'/'+key)
        require(len(data)==n and sha(data)==h,'invalid public address '+key)
        return data
    ix=json.loads(gzip.decompress(address('city/index.bin.gz')))
    require(ix['revision']==m['revision'] and len(ix['tiles'])==m['tiles']==2394,'wrong city')
    for key in ('-4_3','-6_-4','-8_-3','-4_0'):
        tile=json.loads(gzip.decompress(address('city/tiles/'+key+'.bin.gz')))
        require(f"{tile['ix']}_{tile['iz']}"==key,'owner mismatch')
    require('localPlay' in read('bootstrap.js').decode(),'bad startup configuration')
    require(html.count('data-engine-src=')==4 and './launch.mjs' in html, 'native module order')
    worker=read('sw.js').decode()
    require('/* BUNDLE_TABLE */' not in worker and 'resolveAsset' in worker,'missing transport')
    table=json.loads(next(line for line in worker.splitlines() if line.startswith('const table = ')).split(' = ',1)[1])
    if not folder:
        for h in {row[0] for row in table.values()}:
            require(sha(read('bundles/'+h+'.pack'))==h,'remote bundle metadata changed')
    require('GLTFLoader' in read('__icons/runtime/city.mjs').decode(), 'missing R6')
    for name in ('native/m05.glb','native/v5.glb','native/palm-lod2.glb'):
        require(read(name)[:4]==b'glTF','invalid '+name)
    minimap=read('haikou-ui/components/minimap.js').decode()
    detail=re.search(r"loadRoads\('(roads-[a-f0-9]{16}\.bin\.gz)','([a-f0-9]{64})'\)",minimap)
    require(detail is not None and b'drawRoads' in read('haikou-ui/mini-roads.mjs'),'minimap not installed')
    roads=read('haikou-ui/'+detail[1])
    require(sha(roads)==detail[2] and len(gzip.decompress(roads))==8+16*92194,'minimap index mismatch')
    pilot=json.loads(read('__genesis/forest-report.json'))
    require(pilot['scope']==['-4_3','-6_-4','-8_-3'] and len(pilot['samples'])==3,'unexpected experiment scope')
    require(sha(read('assets/tile.spatial-'+pilot['worker'][:16]+'.js'))==pilot['worker'],'pilot worker drift')
    require(sha(read('assets/tile.worker-CLVxuCzz.js'))==pilot['source'],'default worker drift')
    if folder:
        from web_bundles import verify as verify_bundles
        verify_bundles(folder)
        size=0
        for path in folder.rglob('*'):
            require(not path.is_symlink(),'symlink in output')
            if not path.is_file():
                continue
            key=path.relative_to(folder).as_posix()
            require(not any(p.startswith('.') for p in path.relative_to(folder).parts),'hidden file '+key)
            size+=path.stat().st_size
            if not key.startswith('assets/public/'):
                check_content(key,path.read_bytes())
        require(size<1_000_000_000,'Pages site limit')
        print('Staged bytes',size)
    print('8815 static delivery verified',head,len(assets),len(ix['tiles']))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--folder',type=Path)
    verify(p.parse_args().folder)
