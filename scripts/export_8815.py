"""Materialize only browser delivery files from a verified 8815 build, on the producer Mac."""
from contextlib import contextmanager
from pathlib import Path
from io import BytesIO
import argparse
import os
import sys
import types

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/'8815'), str(ROOT)]
from launch_icons import assemble, reviewed_bundle, PIN
from mount_material import split
from genesis.mount import SCRIPT
from pages_audit import check_path, check_content, sha

TOOL = '1a940dc51faf0bebc4bf2d23d5b1e11ff211bba14b59ebc693250fcb7e03799a'


@contextmanager
def verified(home):
    tool = home/'tools-v2/Mac-8815-Preview/dev_delta.py'
    source = tool.read_bytes()
    if sha(source) != TOOL:
        raise ValueError('8815 preview loader changed')
    d = sys.modules['dev_delta'] = types.ModuleType('dev_delta')
    d.__file__ = str(tool)
    exec(compile(source, str(tool), 'exec'), d.__dict__)
    profile = d.target_from_signed(home/'signed-8814')
    base = d.check_base(home/'8814-verified-for-preview', profile)
    with d.checked_overlay(home/'CONVERGENCE-III-8815-dev-router.private.zip',
                           PIN, profile, d.TRUST) as overlay:
        view = d.View(base, profile, overlay)
        reviewed, _, _ = reviewed_bundle(ROOT/'8815/bundle')
        handler, mounted = assemble(view, PIN, 8818, d.make_handler, reviewed)
        yield view, handler, mounted


def response(handler, key):
    # Exercise the very same GET handlers, without opening a port or trusting a live server.
    request = object.__new__(handler)
    request.path = '/' + key
    request.headers = {'Host':'127.0.0.1:8818'}
    request.wfile = BytesIO()
    def status(code, *args):
        if code != 200:
            raise ValueError(f'{code} from native delivery for {key}')
    request.send_error = request.send_response = status
    request.send_header = lambda *args: None
    request.end_headers = lambda: None
    request.do_GET()
    return request.wfile.getvalue()


def export(home, out):
    if ROOT in (out, *out.parents) or ROOT in (home, *home.parents):
        raise ValueError('keep input and output outside Git')
    if any(k.startswith('GENESIS_') for k in os.environ):
        raise ValueError('export with the default reviewed runtime settings')
    out.mkdir(mode=0o700, parents=True, exist_ok=False)
    with verified(home) as (view, handler, routes):
        assets, _ = split(routes[SCRIPT][0])
        def write(key, data):
            check_path(key)
            check_content(key, data)
            dest = out/key
            dest.parent.mkdir(parents=True, exist_ok=True)
            with dest.open('xb') as f:
                f.write(data)
        # Do not enumerate the base city's old signed aliases. Only the mounted table
        # owns the current Haikou revision and the R6 water/Genesis replacements.
        for rel, (digest, size) in sorted(assets.items()):
            key = 'assets/public/'+digest+'/'+rel
            data = response(handler, key)
            if len(data) != size or sha(data) != digest:
                raise ValueError('asset identity mismatch '+rel)
            write(key,data)
        keys = {p[5:] for p in set(view.profile) | set(view.changes) if p.startswith('game/')}
        for key in sorted(keys):
            if key.startswith(('assets/public/','city/','acceptance/','producer/')):
                continue
            if key in ('sw.js','manifest.webmanifest','culture/haikou.dev.json','brand/nanning-online-logo.png'):
                continue
            if (key.startswith('assets/') and Path(key).suffix in {'.json','.bin','.gz'}
                and key!='assets/land-cover.bin-BVjgRdOn.gz'):
                continue  # beach/lobby-only maps are outside the Haikou build
            if key == 'native/vehicle.json':
                continue
            data = response(handler, key)
            if key == 'index.html':
                import re
                data = re.sub(rb'<script type="module" src="\./(?:acceptance|producer)/[^"]+"></script>', b'', data)
            write(key,data)
        write('city/massing-patches.json',response(handler,'city/massing-patches.json'))
        for key in routes:
            if key.startswith('/city/styles/') and key.endswith('.json'):
                write(key[1:], routes[key][0])
    print('Approved browser routes:',len(assets),'content addresses')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('home',type=Path)
    parser.add_argument('output',type=Path)
    args = parser.parse_args()
    export(args.home.resolve(strict=True),args.output.resolve())
