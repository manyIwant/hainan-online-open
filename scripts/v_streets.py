"""Build a standalone IV.2-based review site. No publishing or in-place changes."""
import argparse
import hashlib
import json
import shutil
import subprocess
from pathlib import Path

from citizen_site import check, ROOT

SOURCE = ROOT / 'streets'
PIN = 'efea56594b580f1cbf16a6afbd9f9ef9b383dd78ffb6fc8e8f3912bd59853c60'
VERSION = '0.8.63-convergence.5-preview.1'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def once(src, anchor, replacement):
    if src.count(anchor) != 1:
        raise ValueError('Unsupported client: ' + anchor[:58])
    return src.replace(anchor, replacement)


def patch_worker(src, rebuild):
    box, start, end, supported = ('Sa','X','j','_') if rebuild else ('Q2','V','X','E')
    if f'function {box}(t,e,o,n,s,r,a,i,l,A,c,h=!0)' not in src:
        raise ValueError('Missing wall builder')
    # Detail is added to the renderer's existing near batch. None enters the physics arrays.
    call = (f'if(o&&{supported}&&we&&!t.glazedEdges?.has(le)&&'
            f'(k||le===t.frontFace))hnStreetDetail({box},e,{start},{end},C,B,b.id,k,A);')
    src = once(src, 'we&&te.add(le);', 'we&&te.add(le);' + call)
    # The 33 -> 11 remapping in IV.2 remains authoritative, including arcade recesses.
    endpoint, lintel = ('P','_') if rebuild else ('N','E')
    marker = 'if(C&&R===Q){const[te,'
    src = once(src, marker, 'if(C&&R===Q){' +
               f'if(n&&c===go.qilou)hnStreetDetail({box},e,D,{endpoint},r,h,33,false,A,{lintel});const[te,')
    # Ground fixtures are pre-existing and already oriented by the road worker.
    # Add two shallow frame rails and a centre support inside the same footprint.
    iron, slot = ('Hi','Ua') if rebuild else ('Ni','O2')
    plate = f't.box(e,0,.012,0,.75,.024,.45,{iron});'
    src = once(src, plate, plate +
               f'for(const z of [-.193,.193])t.box(e,0,.026,z,.72,.007,.025,{slot},!1);'
               f't.box(e,0,.029,0,.73,.006,.028,{iron},!1);')
    return src + '\n' + (SOURCE / 'frontage.js').read_text()


def compose(site):
    files = {}
    info = json.loads((site / 'build-info.json').read_text())
    manifest = (site / 'iv/assets.json').read_bytes()
    if info['index'] != PIN or sha(manifest) != PIN or info['version'] != '0.8.63-convergence.4.2':
        raise ValueError('Expected verified IV.2')
    index = json.loads(manifest)
    def read(key):
        data = (site / key).read_bytes()
        if [sha(data), len(data)] != index[key]:
            raise ValueError('Baseline changed: ' + key)
        return data.decode()

    files['__own/v-street.mjs'] = (SOURCE / 'surface.mjs').read_text()
    key = '__own/fronts.mjs'
    src = once(read(key), 'paint.assign(mix(wall, own, r.a)',
               '''const exposed = px.a.sub(.63).div(.37).clamp(0,1).mul(c.oneMinus())
      const face = cladding(T, q, wall, exposed, wear)
      paint.assign(mix(face, own, r.a)''')
    files[key] = "import {cladding} from './v-street.mjs'\n" + src
    key = '__own/surfaces.mjs'
    src = once(read(key), 's.colorNode = vec4(c.rgb.mul(mix(1, cfg.tar, tar))',
               '''const paving = pavement(T, c.rgb, a, grain, tar, dry, normalWorld)
    s.colorNode = vec4(paving.mul(mix(1, cfg.tar, tar))''')
    files[key] = "import {pavement} from './v-street.mjs'\n" + src
    for key in ('assets/tile.worker-CLVxuCzz.js','assets/rebuild.worker-cHpRAae2.js'):
        files[key] = patch_worker(read(key), 'rebuild' in key)
    packs = json.loads(read('sw.js').splitlines()[1].split(' = ',1)[1])
    if packs.keys() & files.keys():
        raise ValueError('Changed modules require fresh transport bundles')
    files['index.html'] = once(read('index.html'), 'launch.mjs?v=' + info['version'], 'launch.mjs?v=' + VERSION)
    return files


def build(site, out):
    site, out = site.resolve(), out.resolve()
    if out.exists() or site in out.parents:
        raise ValueError('Use an empty new output path outside the source tree')
    files = compose(site)
    shutil.copytree(site, out)
    index = json.loads((out/'iv/assets.json').read_text())
    for name, contents in files.items():
        data = contents.encode()
        check(name, data)
        (out/name).write_bytes(data)
        index[name] = [sha(data),len(data)]
    manifest = json.dumps(index, sort_keys=True, separators=(',',':')).encode()
    (out/'iv/assets.json').write_bytes(manifest)
    info = json.loads((site/'build-info.json').read_text())
    info.pop('published', None)
    listing = [p for p in out.rglob('*') if p.is_file()]
    info.update(index=sha(manifest), files=len(listing), version=VERSION, baseIndex=PIN,
                commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip())
    total = sum(p.stat().st_size for p in listing if p!=out/'build-info.json')
    for _ in range(3):
        data = (json.dumps(info,indent=2)+'\n').encode()
        info['bytes'] = total + len(data)
    (out/'build-info.json').write_bytes(data)
    print(json.dumps(info))


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('base', type=Path)
    cli.add_argument('output', type=Path)
    args = cli.parse_args()
    build(args.base, args.output)
