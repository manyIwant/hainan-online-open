"""Content-pinned Pages build dependency, assembled on a Mac and consumed by CI."""
import argparse
import io
import json
from pathlib import Path
import re
import sys
import tempfile
import zipfile
from pages_audit import ROOT, INDEX, check_path, check_content, sha, PIN

sys.path.insert(0, str(ROOT/'8815'))
from mount_material import split

REPO='manyIwant/hainan-online-open'
LOCK=ROOT/'pages/runtime.lock.json'
CHUNK=12*1024*1024
# These are font build inputs, never requested by the game. Keep WOFF2 only.
OFFLINE={'fonts/DMSans.ttf','fonts/BarlowCondensed-BoldItalic.ttf',
         'fonts/BarlowCondensed-Bold.ttf','fonts/SOURCES.json'}


def pack(src, out):
    out.mkdir(parents=True,exist_ok=False)
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,'w',compression=zipfile.ZIP_DEFLATED) as archive:
        for f in sorted(src.rglob('*')):
            if f.is_symlink():
                raise ValueError('no links')
            if not f.is_file():
                continue
            key=f.relative_to(src).as_posix()
            check_path(key)
            if key.startswith('assets/public/') and key.split('/',3)[-1] in OFFLINE:
                continue
            data=f.read_bytes()
            if key==INDEX:
                a, collision=split(data)
                for name in OFFLINE:
                    a.pop(name)
                data=(b'export const publicAssets='+json.dumps(a,ensure_ascii=False,separators=(',',':')).encode()
                      +b';\nexport const collisionDelivery='+collision+b';\n')
            check_content(key,data)
            entry=zipfile.ZipInfo(key)
            entry.create_system=3
            entry.external_attr=0o100644 << 16
            archive.writestr(entry,data,compress_type=zipfile.ZIP_DEFLATED,compresslevel=6)
    payload=buf.getvalue()
    digest=sha(payload)
    lock=dict(schema='haikou.8815.web.v1',parent=PIN,sha256=digest,
              files=len(archive.filelist),tag='web-8815-'+digest[:12],parts=[])
    for i in range(0,len(payload),CHUNK):
        data=payload[i:i+CHUNK]
        name='web-%03d.pack'%(i//CHUNK)
        (out/name).write_bytes(data)
        lock['parts'].append(dict(file=name,sha256=sha(data),bytes=len(data)))
    (out/'runtime.lock.json').write_text(json.dumps(lock,indent=2)+'\n')
    print(lock['tag'],lock['files'],len(payload),'bytes',len(lock['parts']),'parts')


def unpack(folder, dest, lock_path=LOCK):
    lock=json.loads(lock_path.read_text())
    if (lock.get('schema')!='haikou.8815.web.v1' or lock['parent']!=PIN or
        not re.fullmatch('[a-f0-9]{64}',lock['sha256']) or lock['tag']!='web-8815-'+lock['sha256'][:12]
        or not 1<=len(lock['parts'])<=32):
        raise ValueError('bad lock')
    dest.mkdir(parents=True,exist_ok=False)
    with tempfile.TemporaryFile() as fp:
        import hashlib
        h=hashlib.sha256()
        for i,part in enumerate(lock['parts']):
            if part['file']!='web-%03d.pack'%i or not 0<part['bytes']<=CHUNK:
                raise ValueError('unexpected pack')
            path=folder/part['file']
            if path.is_symlink() or path.stat().st_size!=part['bytes']:
                raise ValueError('invalid part size')
            data=path.read_bytes()
            if sha(data)!=part['sha256']:
                raise ValueError('invalid part identity')
            h.update(data)
            fp.write(data)
        if h.hexdigest()!=lock['sha256']:
            raise ValueError('web payload mismatch')
        with zipfile.ZipFile(fp) as z:
            if (not 1<=len(z.filelist)==lock['files']<=15000 or
                sum(i.file_size for i in z.filelist)>450_000_000):
                raise ValueError('invalid browser delivery size')
            for info in z.filelist:
                name=info.filename
                check_path(name)
                if info.external_attr>>16!=0o100644 or info.file_size>50_000_000:
                    raise ValueError('invalid entry')
                path=dest/name
                path.parent.mkdir(parents=True,exist_ok=True)
                with path.open('xb') as f:
                    f.write(z.read(info))
    print('Verified',lock['tag'],lock['files'])


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode',choices=['pack','unpack'])
    parser.add_argument('input',type=Path)
    parser.add_argument('out',type=Path)
    args=parser.parse_args()
    if args.mode=='pack':
        pack(args.input,args.out)
    else:
        unpack(args.input,args.out)
