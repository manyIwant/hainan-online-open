"""Fail closed on unexpected release routes. Audit the commit graph separately from the artifact."""
from collections import Counter
import gzip
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
BASE = '/hainan-online-open/'
SITE = 'https://manyiwant.github.io' + BASE
VERSION = '0.8.63-8815.3'
PIN = 'df3303200f4c205958c9883e26f1c33273dfeba843c2171db4fe868f6e52f7c8'
INDEX = 'assets/delivery-index-a4d5994c55cc8c8a117e94e3.js'
ADDRESS = re.compile(r'assets/public/([0-9a-f]{64})/((?:city|audio|garage|meiyijia|models|textures|fonts|loading)/.+)')
STATIC = re.compile(r'(?:assets/land-cover\.bin-BVjgRdOn\.gz|assets/[A-Za-z0-9_-][A-Za-z0-9_.-]*\.(?:js|css|webp|glb|woff2|jpg|png)|'
                    r'city/(?:massing-patches|styles/-?\d+_-?\d+)\.json|'
                    r'native/[\w.-]+\.(?:js|glb)|haikou/(?:population\.js|population-config\.json)|'
                    r'haikou-ui/(?:[\w.-]+/)?[\w.-]+\.(?:js|css|json|woff2|txt)|'
                    r'culture/(?:engine/[\w-]+\.mjs|index\.json|haikou\.release\.json)|'
                    r'fonts/[\w.-]+\.(?:woff2|css)|(?:ui|loading)/[\w./-]+\.webp|'
                    r'brand/icon-192\.png|apple-touch-icon\.png|favicon\.svg|index\.html)')
BANNED = re.compile(r'(?i)(?:^|/)(?:\.env(?:\..*)?|\.ssh|\.git|credentials(?:\.\w+)?|id_(?:rsa|dsa|ed25519)|'
                    r'cookies?(?:\.\w+)?|secrets?(?:\.\w+)?|.*\.(?:pem|pfx|p12|key|keystore|mobileprovision|private\.zip|sqlite|db))$')
# Only report the path and object ID. Never echo matching values.
SENSITIVE = re.compile(rb'-----BEGIN (?:[A-Z0-9]+ )*PRIVATE KEY-----|'
                       rb'\b(?:gh[pousr]_[A-Za-z0-9]{35,}|github_pat_[A-Za-z0-9_]{60,}|AKIA[A-Z0-9]{16})\b|'
                       rb'(?:https?://)[^/\s:@]{1,100}:[^/\s@]{6,}@|'
                       rb'(?i:(?:api[_-]?key|client[_-]?secret|access[_-]?token|password)["\x27 ]{0,3}[:=]\s*["\x27][a-z0-9._+/=-]{16,}["\x27])')
BINARY = {'.gz','.bin','.glb','.webp','.woff2','.ttf','.mp3','.ogg','.png','.jpg','.json'}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def check_path(name):
    if (not re.fullmatch(r'[a-zA-Z0-9_./-]+', name) or len(name)>280 or
        any(not p or p.startswith('.') for p in name.split('/')) or BANNED.search(name)):
        raise ValueError('unsafe path '+name)
    address = ADDRESS.fullmatch(name)
    if address and PurePosixPath(name).suffix in BINARY:
        return
    if not STATIC.fullmatch(name):
        raise ValueError('not in browser delivery '+name)


def check_content(name, data):
    if not (0 < len(data) < 50_000_000) or data.startswith(b'version https://git-lfs.'):
        raise ValueError('invalid runtime file '+name)
    m = ADDRESS.fullmatch(name)
    if m and sha(data) != m[1]:
        raise ValueError('content address mismatch '+name)
    if data[:2]==b'\x1f\x8b':
        data=gzip.decompress(data)
    if SENSITIVE.search(data) or b'/Users/' in data or b'/.ssh/' in data:
        raise ValueError('restricted material in '+name)


def git(*args):
    return subprocess.check_output(['git',*args],cwd=ROOT)


def history():
    if git('rev-parse','--is-shallow-repository').strip()!=b'false':
        raise ValueError('full history required')
    objects = {}
    for line in git('-c','core.quotePath=false','rev-list','--objects','--all').splitlines():
        oid, _, name = line.partition(b' ')
        objects[oid] = name.decode('utf-8','replace')
    # Paths can share a blob, so check historical file names independently.
    names=set(git('log','--all','--format=','--name-only','-z').decode().split('\0'))-{''}
    forbidden=[n for n in names if BANNED.search(n)]
    if forbidden:
        raise ValueError('restricted historical paths '+str(forbidden[:5]))
    counts=Counter()
    with subprocess.Popen(['git','cat-file','--batch'],cwd=ROOT,stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE) as batch:
        for oid, name in objects.items():
            batch.stdin.write(oid+b'\n')
            batch.stdin.flush()
            _, kind, size = batch.stdout.readline().split()
            data=batch.stdout.read(int(size))
            if len(data)!=int(size) or batch.stdout.read(1)!=b'\n':
                raise ValueError('incomplete historical audit')
            counts[kind.decode()]+=1
            if kind in (b'blob',b'commit',b'tag'):
                if data.startswith(b'\x1f\x8b'):
                    data=gzip.decompress(data)
                if SENSITIVE.search(data):
                    raise ValueError('restricted content '+oid[:12].decode()+' '+name)
        batch.stdin.close()
        if batch.wait():
            raise RuntimeError('git audit failed')
    print(json.dumps(dict(history=counts, paths=len(names),
                          historicalAurora=sum(n.startswith('aurora/') for n in names))))


if __name__=='__main__':
    history()
