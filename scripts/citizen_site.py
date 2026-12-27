"""新市民第一天的整站：在开发机上打好，切成分片放进 release，CI 只核对、展开、发布。

  python3 -B scripts/citizen_site.py pack <打好的网站> <分片文件夹>     生成分片和 citizen.lock.json
  python3 -B scripts/citizen_site.py unpack <分片文件夹> _site          按 pages/citizen.lock.json 核对后展开
"""
import argparse
from collections import Counter
from datetime import datetime, timezone
import gzip
import hashlib
import io
import json
from pathlib import Path
import re
import subprocess
import zipfile

ROOT = Path(__file__).resolve().parents[1]
LOCK = ROOT / 'pages/citizen.lock.json'
CHUNK = 48 * 1024 * 1024
NAME = re.compile(r'[a-zA-Z0-9_./-]{1,280}')
KIND = {'.js', '.mjs', '.css', '.html', '.json', '.txt', '.webmanifest', '.svg', '.png', '.jpg', '.webp', '.woff2', '.glb', '.gz', '.bin', '.mp3', '.ogg', '.pack', '.wasm', '.ktx2'}
TOP = {'assets', 'city', 'models', 'audio', 'garage', 'meiyijia', 'textures', 'fonts', 'loading', 'native', 'haikou', 'haikou-ui', 'culture', 'ui', 'brand',
       '__genesis', 'interface', 'firstday', 'civitas', 'bundles'}
from pages_audit import BANNED, SENSITIVE  # noqa: E402

sha = lambda b: hashlib.sha256(b).hexdigest()


def check(name, data):
    parts = name.split('/')
    if not NAME.fullmatch(name) or any(not p or p.startswith('.') for p in parts) or BANNED.search(name) or Path(name).suffix not in KIND:
        raise ValueError('unsafe path ' + name)
    if len(parts) > 1 and parts[0] not in TOP:
        raise ValueError('unexpected folder ' + name)
    if not 0 < len(data) < 50_000_000:
        raise ValueError('size ' + name)
    m = re.fullmatch(r'assets/public/([0-9a-f]{64})/.+', name)
    if m and sha(data) != m[1]:
        raise ValueError('content address mismatch ' + name)
    body = gzip.decompress(data) if data[:2] == b'\x1f\x8b' and len(data) < 8_000_000 else data
    if SENSITIVE.search(body) or b'/Users/' in body or b'/home/claude' in body or b'GBA-NC' in body or b'b:gba:' in body:
        raise ValueError('restricted material in ' + name)


def pack(site, out):
    out.mkdir(parents=True, exist_ok=False)
    buf, count = io.BytesIO(), Counter()
    with zipfile.ZipFile(buf, 'w') as z:
        for f in sorted(p for p in site.rglob('*') if p.is_file()):
            name, data = f.relative_to(site).as_posix(), f.read_bytes()
            check(name, data)
            e = zipfile.ZipInfo(name)
            e.create_system, e.external_attr = 3, 0o100644 << 16
            z.writestr(e, data, zipfile.ZIP_STORED if f.suffix in {'.gz', '.webp', '.woff2', '.mp3', '.ogg', '.png', '.jpg', '.pack', '.ktx2'} else zipfile.ZIP_DEFLATED, 6)
            count[name.split('/')[0]] += 1
    body = buf.getvalue()
    lock = {'schema': 'hainan.citizen.site/1', 'version': json.loads((site / 'build-info.json').read_text())['version'], 'sha256': sha(body), 'files': sum(count.values()), 'tag': 'web-citizen-' + sha(body)[:12], 'parts': []}
    for i in range(0, len(body), CHUNK):
        q, name = body[i:i + CHUNK], 'site-%03d.pack' % (i // CHUNK)
        (out / name).write_bytes(q)
        lock['parts'].append({'file': name, 'sha256': sha(q), 'bytes': len(q)})
    (out / 'citizen.lock.json').write_text(json.dumps(lock, indent=2) + '\n')
    print(lock['tag'], lock['files'], 'files', len(body), 'bytes', len(lock['parts']), 'parts', dict(count))


def unpack(src, out):
    lock = json.loads(LOCK.read_text())
    if lock['schema'] != 'hainan.citizen.site/1' or out.exists() and any(out.iterdir()):
        raise ValueError('bad lock or folder in use')
    body = b''
    for p in lock['parts']:
        q = (src / p['file']).read_bytes()
        if len(q) != p['bytes'] or sha(q) != p['sha256']:
            raise ValueError('part ' + p['file'])
        body += q
    if sha(body) != lock['sha256']:
        raise ValueError('whole site')
    with zipfile.ZipFile(io.BytesIO(body)) as z:
        names = z.namelist()
        if len(names) != len(set(names)) or len(names) != lock['files']:
            raise ValueError('file list')
        for n in names:
            data = z.read(n)
            check(n, data)
            q = out / n
            q.parent.mkdir(parents=True, exist_ok=True)
            q.write_bytes(data)
    info = json.loads((out / 'build-info.json').read_text())
    info |= {'commit': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(), 'published': datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace('+00:00', 'Z')}
    (out / 'build-info.json').write_text(json.dumps(info, indent=2) + '\n')
    print('展开', len(names), '个文件', info['version'], info['commit'][:12])


if __name__ == '__main__':
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument('do', choices=('pack', 'unpack'))
    a.add_argument('source', type=Path)
    a.add_argument('out', type=Path)
    n = a.parse_args()
    (pack if n.do == 'pack' else unpack)(n.source, n.out)
