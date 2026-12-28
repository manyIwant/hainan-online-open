#!/usr/bin/env python3
"""Puts this folder's work into a laid-out copy of the public page.

  python3 -B put_site.py SITE LOOKDIR [--also NAME=DIR ...]

SITE: made with scripts/citizen_site.py unpack and scripts/iv_release.py of the public repository (commit e1dd9b9). It should be a copy: files are replaced, never written through, so hard links are cut.
LOOKDIR and DIR: pictures as the drawing scripts leave them (facade-library*.bin.gz, g-*.webp, lite/, the twenty walls and roofs).
--also clean=DIR, --also original=DIR lay a second and a third set beside the first, under iv/looks/NAME. Address of the page: nothing = B, fronts=A = clean, fronts=0 = the walls the game came with.

public/iv_look.py uses the same functions while the public release is being put together: a finished release has its programs in bundles, so a picture trial is all that this command is good for."""
import argparse, hashlib, json, re, shutil
from pathlib import Path
H = Path(__file__).resolve().parent


def write(p, b):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.unlink(missing_ok=True)
    p.write_bytes(b)


def once(p, old, new):
    s = p.read_text()
    if new in s:
        return
    assert s.count(old) == 1, (p.name, old[:60], s.count(old))
    write(p, s.replace(old, new).encode())


def pictures(look, assets, replace):
    """Every picture of the folder that the client knows by name takes the place of the old one."""
    n = 0
    for f in sorted(look.rglob('*')):
        key = 'city/textures/' + f.relative_to(look).as_posix()
        if f.is_file() and key in assets:
            replace(key, f.read_bytes())
            n += 1
    return n


def programs(site, src=H / 'src', patch=H / 'patch.json', start=H / 'start.public.mjs'):
    for f in src.iterdir():
        if f.name != 'three-host.mjs':
            write(site / '__own' / f.name, f.read_bytes())
    write(site / '__own/start.mjs', start.read_bytes())
    # lane arrows, one clock per crossing and countdowns: the edits of roads/make_patch.py; the page's programs carry changes of their own, so every edit has to fit exactly once
    for f, q in json.loads(patch.read_text())['files'].items():
        for e in q['edits']:
            if e.get('roads'):
                once(site / 'assets' / f, e['old'], e['new'])
    # the set of pictures is chosen before the first one is asked for. The other sets lie outside every folder that the client looks up in its own list, so their addresses stay as they are
    P, W = site / 'assets/Petting-CBnkSCHP.js', site / 'assets/facadeTextures.worker-B1WqAMrk.js'
    once(P, 'i=`${a}city/textures/`,d=Ja("entry.facades",()=>Fi(l,new URL(a,location.href).href))', 'iv=globalThis.__own?.from?.(a),i=iv??`${a}city/textures/`,d=Ja("entry.facades",()=>Fi(l,new URL(iv??a,location.href).href))')
    for f, name, rev in ((P, 'o', 'y6'), (W, 'e', 'wt')):
        once(f, '`${a}city/textures/${%s}?r=${%s.revision}`' % (name, rev), '`${a.includes("/iv/looks/")?a:a+"city/textures/"}${%s}?r=${%s.revision}`' % (name, rev))


def beside(site, name, files):
    """files: {path under city/textures: bytes}. What a look does not change is the same in every set."""
    base, out = site / 'city/textures', site / 'iv/looks' / name / 'walls'
    shutil.rmtree(out, ignore_errors=True)
    for f in base.rglob('*.*'):
        if f.is_file() and not {'landmarks', 'lite'} & set(f.parts) and 'facade-library' not in f.name:
            write(out / f.relative_to(base), f.read_bytes())
    for k, b in files.items():
        if not k.startswith('lite/'):                                 # the client keeps small pictures for its own folder only
            write(out / k, b)


def folder(d):
    return {f.relative_to(d).as_posix(): f.read_bytes() for f in Path(d).rglob('*') if f.is_file()}


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument('site', type=Path)
    a.add_argument('look', type=Path)
    a.add_argument('--also', action='append', default=[])
    n = a.parse_args()
    S = n.site
    index = next((S / 'assets').glob('delivery-index-*.js'))
    src = index.read_text()
    m = re.search(r'publicAssets=(\{.*?\});', src)
    assets = json.loads(m[1])

    def replace(key, b):
        old, h = assets[key][0], hashlib.sha256(b).hexdigest()
        if old != h:
            (S / 'assets/public' / old / key).unlink(missing_ok=True)
        assets[key] = [h, len(b)]
        write(S / 'assets/public' / h / key, b)
        write(S / key, b)
    done = pictures(n.look, assets, replace)
    write(index, (src[:m.start(1)] + json.dumps(assets, separators=(',', ':')) + src[m.end(1):]).encode())
    programs(S)
    for q in n.also:
        name, d = q.split('=', 1)
        beside(S, name, folder(d))
    print(done, 'pictures', len(n.also), 'more sets')


if __name__ == '__main__':
    main()
