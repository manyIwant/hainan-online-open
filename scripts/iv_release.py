"""Apply the reviewed IV changes after verifying the immutable citizen archive."""
from pathlib import Path
import hashlib
import importlib
import json
import re
import shutil
import sys

from citizen_site import check, ROOT
from web_bundles import bundle_site
from iv_arcade import apply as arcade
from iv_dealer import apply as dealer
from iv_facade import apply as surfaces, guard_delivery
from iv_haikou import apply as haikou
import iv_look as look

VERSION = '0.8.63-convergence.7'
MODULES = ('human', 'motor', 'sonata', 'carto', 'parts')
OLD_AUDIO = ('audio/music/', 'audio/easter-eggs/', 'audio/furniture/', 'audio/emote/')


def edit(path, old, new):
    src = path.read_text()
    if src.count(old) != 1:
        raise ValueError(f'Changed runtime contract in {path.name}: {old[:40]}')
    path.write_text(src.replace(old, new))


def digest(data):
    return hashlib.sha256(data).hexdigest()


def build(site):
    info = json.loads((site / 'build-info.json').read_text())
    assert info['version'] == '0.8.63-convergence.1' and info['files'] == 27253
    index = site / 'assets/delivery-index-a4d5994c55cc8c8a117e94e3.js'
    src = index.read_text()
    match = re.search(r'export const publicAssets=(\{.*?\});', src)
    assets = json.loads(match[1])
    updates = {}

    def replace(key, data):
        old = site / 'assets/public' / assets[key][0] / key
        assert digest(old.read_bytes()) == assets[key][0]
        old.unlink()
        if data is None:
            (site / key).unlink(missing_ok=True)
            del assets[key]
            return
        address = digest(data)
        assets[key] = [address, len(data)]
        new = site / 'assets/public' / address / key
        new.parent.mkdir(parents=True, exist_ok=True)
        new.write_bytes(data)
        (site / key).write_bytes(data)
        updates[key] = assets[key]

    kept = look.keep(site)
    surfaces(site, replace)
    guard_delivery(site)
    look.pictures(assets, replace)
    arcade(site)
    for key in list(assets):
        if key.startswith(OLD_AUDIO):
            replace(key, None)
    manifest = json.loads((site / 'audio/manifest.json').read_text())
    manifest.update(tracks=[], playlists=[], rules=[])
    replace('audio/manifest.json', json.dumps(manifest, separators=(',', ':')).encode())
    index.write_text(src[:match.start(1)] + json.dumps(assets, separators=(',', ':')) + src[match.end(1):])

    dealer(site)
    shutil.copytree(ROOT / 'pages/iv', site / 'iv')
    look.programs(site, kept)
    launch = []
    for name in MODULES:
        patch = 'iv_' + name
        if (ROOT / 'scripts' / (patch + '.py')).exists():
            importlib.import_module(patch).apply(site)
        assert (site / 'iv' / name / 'index.mjs').is_file(), name
        launch.append(f"import('./iv/{name}/index.mjs').catch(e => console.warn('[{name}]', e))")
    launch = "  await Promise.all([\n    " + ",\n    ".join(launch) + "\n  ]);\n"
    edit(site / 'launch.mjs', '  for (const tag', launch + '  for (const tag')
    edit(site / 'index.html', 'src="./launch.mjs"', f'src="./launch.mjs?v={VERSION}"')
    edit(site / 'bootstrap.js', "'cartoAttach', 'ui'", "'cartoAttach', 'ui', 'human', 'motor', 'sonata', 'fronts'")
    edit(site / 'firstday/client/boot.js', 'latest = ctx; bridge.tick',
         'latest = ctx; globalThis.__ivContext = ctx; globalThis.__ivHuman?.frame(ctx); globalThis.__ivParts?.(ctx); bridge.tick')
    if not any(k.startswith('city/species/index.') for k in assets):
        edit(site / '__genesis/flora/flora.mjs', "await city('species/index').catch(() => null)", 'null')
    edit(site / 'assets/startGame-BHCmz2UI.js', 'ui/housing/${n}.webp',
         'ui/housing/${n==="sofa"?"move":n}.webp')
    haikou(site)

    # Update hashes for all changed worker responses. Only immutable addresses use force-cache.
    shutil.rmtree(site / 'bundles')
    shutil.copyfile(ROOT / 'pages/sw.js', site / 'sw.js')
    # Aliases reused by the old export can still be fresh in a returning browser.
    # Revalidate only mutable modules. Keep content-addressed bundles cacheable.
    edit(site / 'sw.js', '  if (!/^(assets|native', r'''  if (!table[key] && /^(assets|native|__own|__genesis|iv|firstday|interface|cartography)\//.test(key)
      && /\.(m?js|css)$/.test(key)) {
    event.respondWith(download(new Request(request, {cache:'no-cache'})))
    return
  }
  if (!/^(assets|native''')
    bundle_site(site, assets)
    for name in ('assets/', 'firstday/client/', 'native/', '__own/', 'interface/', 'cartography/', 'iv/'):
        for f in (site / name).glob('**/*' if name != 'assets/' else '*'):
            if f.is_file() and f.suffix in ('.mjs', '.js', '.css'):
                updates[f.relative_to(site).as_posix()] = [digest(f.read_bytes()), f.stat().st_size]
    for asset in ('__own/skin.bin.gz', 'launch.mjs', 'sw.js', 'bootstrap.js', 'index.html',
                  'native/v5.glb', 'native/m01.glb', 'native/m02_scooter_lod1.glb',
                  'native/m03.glb', 'native/m05.glb', 'native/m06.glb'):
        path = site / asset
        updates[asset] = [digest(path.read_bytes()), path.stat().st_size]
    (site / 'iv/assets.json').write_text(json.dumps(updates, sort_keys=True, separators=(',', ':')))
    with (site / 'credits.txt').open('a') as f:
        f.write('\nCONVERGENCE IV · 原创立面与地面、Chen V5、MOTOR、SONATA 程序配乐。\n表面细节来自 Poly Haven (CC0) · https://polyhaven.com/license\n')
    files = sorted(p for p in site.rglob('*') if p.is_file())
    for p in files:
        key = p.relative_to(site).as_posix()
        assert not any('/' + prefix in '/' + key for prefix in OLD_AUDIO), key
        if not key.startswith('assets/public/'):
            check(key, p.read_bytes())
    info.update(version=VERSION, files=len(files), bytes=0, index=digest((site / 'iv/assets.json').read_bytes()))
    total = sum(p.stat().st_size for p in files if p != site / 'build-info.json')
    for _ in range(3):
        data = (json.dumps(info, indent=2) + '\n').encode()
        info['bytes'] = total + len(data)
    (site / 'build-info.json').write_bytes(data)
    print(info)


if __name__ == '__main__':
    build(Path(sys.argv[1]).resolve())
