"""Reduce concurrent requests without changing any resource bytes delivered to the engine."""
from collections import defaultdict
import gzip
import json
from pages_audit import sha


def bundle_site(site, assets):
    groups=defaultdict(list)
    for p in sorted((site/'assets').iterdir()):
        if (p.is_file() and p.suffix in {'.css','.js'} and p.stat().st_size<=250_000
            and '.worker-' not in p.name):
            groups['modules'].append(p)
    for rel, (h,n) in sorted(assets.items()):
        if rel.startswith('city/textures/landmarks/') and rel.endswith('.webp'):
            groups['textures'].append(site/'assets/public'/h/rel)

    index={}
    for group, paths in groups.items():
        blob=bytearray()
        items=[]
        def flush():
            if not items:
                return
            data=gzip.compress(bytes(blob),compresslevel=6,mtime=0) if group=='modules' else bytes(blob)
            digest=sha(data)
            name='bundles/'+digest+'.pack'
            dst=site/name
            dst.parent.mkdir(exist_ok=True)
            dst.write_bytes(data)
            for key,offset,count in items:
                index[key]=[digest,offset,count]
            items.clear()
            blob.clear()
        for path in paths:
            key=path.relative_to(site).as_posix()
            raw=path.read_bytes()
            if len(blob)+len(raw)>(3_500_000 if group=='modules' else 2_000_000):
                flush()
            items.append((key,len(blob),len(raw)))
            blob.extend(raw)
        flush()
    worker=site/'sw.js'
    content=worker.read_text()
    if content.count('/* BUNDLE_TABLE */{}')!=1:
        raise ValueError('missing bundle index')
    worker.write_text(content.replace('/* BUNDLE_TABLE */{}',json.dumps(index,separators=(',',':'))))
    verify(site)
    print('Bound',len(index),'unchanged ES modules, CSS and textures to',len({r[0] for r in index.values()}),'packs')


def verify(site):
    line=next(l for l in (site/'sw.js').read_text().splitlines() if l.startswith('const table = '))
    records=json.loads(line.split(' = ',1)[1])
    groups=defaultdict(list)
    for key,(digest,offset,count) in records.items():
        groups[digest].append((key,offset,count))
    if not groups:
        raise ValueError('empty bundles')
    for digest,rows in groups.items():
        block=(site/'bundles'/(digest+'.pack')).read_bytes()
        if sha(block)!=digest:
            raise ValueError('wrong pack digest')
        if rows[0][0].endswith(('.js','.css')):
            block=gzip.decompress(block)
        end=0
        for key,offset,count in sorted(rows,key=lambda i:i[1]):
            if offset!=end or count<1 or (site/key).read_bytes()!=block[offset:offset+count]:
                raise ValueError('sliced asset mismatch '+key)
            end+=count
        if end!=len(block):
            raise ValueError('unreferenced pack bytes')
