"""Keep the worker's raw fetch and content-addressed transport in the same city."""
import hashlib
import re
from urllib.parse import urlsplit

# These are data families, not the native library's textures or models.
FAMILIES = frozenset(('tiles', 'streets', 'styles', 'appearance', 'life', 'compounds',
                      'roads', 'road-signs', 'tunnels', 'riverfront', 'nanhu-park', 'shops'))
ROOT = frozenset(('index.bin.gz', 'search-places.json', 'overview-lite.bin.gz',
                  'overview-map-roads.bin.gz', 'terrain.bin.gz', 'terrain-meta.bin.gz',
                  'hlod-compact.bin.gz'))
PUBLIC = re.compile(r'^/assets/public/([0-9a-f]{64})/(city/[^?#]+)$')


def restrict(assets, index, read):
    """Whitelist native geometry by its owner's index, never by filename alone."""
    rev = index['revision']
    owners = {f'{x}_{z}': b for x, z, b, *_ in index['tiles']}
    if len(owners) != len(index['tiles']):
        raise ValueError('duplicate owner in delivery index')
    streets = read('city/streets/index.bin.gz')
    roads = read('city/roads/index.bin.gz')
    signs = read('city/road-signs/index.bin.gz')
    tunnels = read('city/tunnels/index.bin.gz')
    styles = read('city/styles/index.json')
    appearance = read('city/appearance/index.json.gz')
    life = read('city/life/index.bin.gz')
    compounds = read('city/compounds/index.bin.gz')
    if {streets['tileRevision'], roads['version'], signs['version'], tunnels['revision'],
        styles['tileRevision'], appearance['tileRevision'], life['tileRevision'],
        life.get('compoundRevision'), compounds['tileRevision'],
        compounds.get('sourceTileRevision')} != {rev} or roads['tiles'] or signs['tiles'] or tunnels['tunnels']:
        raise ValueError('new native transport needs review')
    if not set(streets['tiles']) <= owners.keys():
        raise ValueError('foreign street key')
    allowed = {'city/'+f for f in ROOT}
    allowed.update(f'city/{f}/index.bin.gz' for f in
                   ('streets','roads','road-signs','tunnels','compounds','life'))
    allowed.update(('city/styles/index.json','city/appearance/index.json.gz'))
    allowed.update('city/streets/'+k+'.json' for k in streets['tiles'])
    for k, count in owners.items():
        allowed.add('city/tiles/'+k+'.bin.gz')
        allowed.add('city/appearance/'+k+'.json.gz')
        if count:
            allowed.add('city/styles/'+k+'.bin.gz')
    if not allowed <= assets.keys():
        raise ValueError('missing native data: '+str(sorted(allowed-assets.keys())[:3]))
    for rel in list(assets):
        if rel.startswith('city/') and rel.split('/')[1] in FAMILIES and rel not in allowed:
            del assets[rel]
    # The signed client contains an old secondary massing table. The exact
    # reviewed replacement is served by launch_icons.py at the raw route, so
    # neither its old root object nor its old content hash may remain public.
    assets.pop('city/massing-patches.json', None)
    return owners


def decorate(handler, view, routes, port):
    from mount_material import split
    from .mount import SCRIPT, BINARY
    assets, _ = split(routes[SCRIPT][0])

    class Haikou(handler):
        def _serve(self, write):
            u = urlsplit(self.path)
            if u.netloc or u.scheme or self.headers.get('Host') != f'127.0.0.1:{port}':
                return self.send_error(403)
            raw = u.path
            alias = PUBLIC.fullmatch(raw)
            rel = alias[2] if alias else raw[1:]
            if (not rel.startswith('city/') or
                    (rel[5:] not in ROOT and rel.split('/')[1] not in FAMILIES)):
                return super()._serve(write)
            if not alias and raw in routes:
                return super()._serve(write)
            # A content address is immutable. Never alias a superseded hash.
            if rel not in assets or (alias and alias[1] != assets[rel][0]):
                return self.send_error(404, 'Not in Haikou delivery')
            if alias:
                return super()._serve(write)
            digest, size = assets[rel]
            source = '/assets/public/'+digest+'/'+rel
            try:
                if source in routes:
                    buf = routes[source][0]
                else:
                    with view.resource('game'+source) as (stream, identity):
                        if identity[0] != digest or identity[1] != size:
                            raise ValueError(rel)
                        buf = stream.read(size+1)
                if len(buf) != size or hashlib.sha256(buf).hexdigest() != digest:
                    raise ValueError(rel)
                mime = 'application/json' if rel.endswith('.json') and buf[:2]!=b'\x1f\x8b' else BINARY
                return self._bytes(buf, mime, write, digest)
            except (BrokenPipeError, ConnectionResetError):
                return
            except (OSError, ValueError, KeyError):
                return self.send_error(422, 'Unverified Haikou delivery')
    return Haikou
