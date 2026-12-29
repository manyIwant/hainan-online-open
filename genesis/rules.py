"""Haikou visual inferences for the native v1 city tile and its sidecars.

Inputs are fresh, verified 8815 rows with the R6 coast already mounted.
No reseeding, geometry editing, road reordering or change of field precision.
"""
import hashlib
import json
import math

try:
    from .spatial import repair_tile_trees
except ImportError:  # pragma: no cover - allows direct local tooling
    from spatial import repair_tile_trees


def _pairs(flat):
    return list(zip(flat[::2], flat[1::2]))


def _box(flat):
    return min(flat[::2]), min(flat[1::2]), max(flat[::2]), max(flat[1::2])


def _distance(x, z, ax, az, bx, bz):
    dx, dz = bx-ax, bz-az
    f = max(0, min(1, ((x-ax)*dx + (z-az)*dz) / max(1, dx*dx+dz*dz)))
    return math.hypot(x-ax-f*dx, z-az-f*dz)


def _wet(x, z, ring):
    # Include a four metre shore buffer. Conservatively treat islands as wet.
    inside = False
    for (ax, az), (bx, bz) in zip(ring, ring[1:]+ring[:1]):
        if _distance(x,z,ax,az,bx,bz) < 40:
            return True
        if (az>z) != (bz>z) and x < (bx-ax)*(z-az)/(bz-az)+ax:
            inside = not inside
    return inside


def _mix(a, b):
    return sum((((a>>s & 255)*3 + (b>>s & 255)*2)//5)<<s for s in (0,8,16))


def _facades(rows, styles, config, stats):
    # The 8815 worker binds style v2 to all building integers in row order.
    h = 2166136261
    for b in rows:
        for v in [len(b), *b]:
            h = (h ^ v) * 16777619 & 0xffffffff
    data, palettes = styles['b'], styles['p']
    if styles['v'] != 2 or len(data) != len(rows)*4 or styles['tile'] != f'{h:08x}':
        raise ValueError('unbound facade table')
    lookup = {tuple(p):i for i,p in enumerate(palettes)}
    for i,row in enumerate(rows):
        j = i*4
        word, palette, group, meta = data[j:j+4]
        category = word>>10 & 31
        model = word & 63
        if meta>>6 & 3 or category not in (1,2,4) or model == 33:
            continue
        # Only replace an implausible tower module on an inferred low-rise.
        if 20 <= model <= 31 and row[1] <= 120 and group < 0:
            choices = config['low_modules']
            seed = sum(row[4:]) & 0xffffffff
            data[j] = word & ~63 | choices[seed % len(choices)]
            stats['lowrise_module'] += 1
        p = list(palettes[palette])
        for channel, name in enumerate(('wall','trim')):
            p[channel] = _mix(p[channel], int(config[name],16))
        if tuple(p) not in lookup:
            lookup[tuple(p)] = len(palettes)
            palettes.append(p)
        data[j+1] = lookup[tuple(p)]
        stats['facade_tint'] += 1


def apply(tile, district, config, styles=None, streets=None, life=None):
    key = f"{tile['ix']}_{tile['iz']}"
    if tile['v'] != 1 or len(tile['t'])%3:
        raise ValueError('unexpected 8815 tile')
    if district == 'century' and key == '-8_-3' and not tile['w']:
        raise ValueError('mount the R6 water layer before landscaping')
    stats = dict(facade_tint=0, lowrise_module=0, trees_added=0, props_added=0,
                 walk_fitted=0, reject_water=0, reject_building=0, reject_road=0,
                 reject_spacing=0, spatial_repaired=0, spatial_dropped=0,
                 spatial_unresolved=0, spatial_unresolved_errors=0,
                 spatial_unresolved_warnings=0)
    if styles is not None:
        _facades(tile['b'], styles, config, stats)
    ox, oz = tile['ix']*1000, tile['iz']*1000
    roads = tile['r']
    if any(len(r)!=9 for r in roads):
        raise ValueError('unexpected road segmentation')
    rp = streets['rp'] if streets is not None else None
    if rp is not None and (len(rp)!=9*len(roads) or rp[::9]!=list(range(len(roads)))):
        raise ValueError('street index drift')
    boxes = [_box(b[4:]) for b in tile['b']]
    water = [_pairs(poly[0]) for poly in tile['w']]
    water.extend(_pairs(a[2]) for a in tile['a'] if a[0]==1)
    trees = tile['t']
    generated_tree_start = len(trees) // 3
    occupied = list(zip(trees[::3],trees[1::3]))

    if life is not None:
        if life['tile']!=key or life['v']!=1:
            raise ValueError('wrong life owner')
        if life['plans']:
            raise ValueError('Genesis requires an empty life sidecar')
    if streets:
        bus = streets.get('bus',[])
        occupied += list(zip(bus[::5],bus[1::5]))
    corridors = []
    candidates = []
    for i,r in enumerate(roads):
        tpl,width,flags,ax,az,ya,bx,bz,yb = r
        j = i*9
        walk,bike = rp[j+3:j+5] if rp is not None else (0,0)
        if tpl==5 and flags==0 and walk==32 and rp is not None:
            # Bound inferred local-street footways; keep the full traffic corridor.
            cap = config.get('row_caps_dm', {}).get(str(i), 32)
            if not isinstance(cap, int) or not 15 <= cap <= 32:
                raise ValueError('invalid measured clearance bound')
            walk = min(walk,round(config['max_walk_m']*10),cap)
            rp[j+3] = walk
            stats['walk_fitted'] += int(walk!=32)
        radius = width/2 + max(walk,bike) + 17
        corridors.append((ax,az,bx,bz,radius))
        length = math.hypot(bx-ax,bz-az)
        if tpl not in (4,5) or flags not in (0,2) or ya or yb or length<180 or walk<15:
            continue
        n = max(1,int(length/(10*config['tree_spacing_m'])))
        for m in range(n):
            t = (m+.5)/n
            for side in (-1,1):
                x = round(ax+t*(bx-ax)-side*(bz-az)*(radius+8)/length)
                z = round(az+t*(bz-az)+side*(bx-ax)*(radius+8)/length)
                if 220<x<9780 and 220<z<9780:
                    rank = hashlib.sha256(f'{key}/{x}/{z}'.encode()).digest()
                    candidates.append((rank,x,z,math.degrees(math.atan2(bz-az,bx-ax))))
    props = []
    for rank,x,z,yaw in sorted(candidates):
        if stats['trees_added'] >= config['max_trees']:
            break
        if any(_wet(x,z,r) for r in water):
            stats['reject_water'] += 1
        elif any(a-30<x<c+30 and b-30<z<d+30 for a,b,c,d in boxes):
            stats['reject_building'] += 1
        elif any(_distance(x,z,a,b,c,d)<rad for a,b,c,d,rad in corridors):
            stats['reject_road'] += 1
        elif any(math.hypot(x-a,z-b)<10*config['tree_spacing_m'] for a,b in occupied):
            stats['reject_spacing'] += 1
        else:
            occupied.append((x,z))
            if life is not None and len(life['plans'])<40 and len(props)<config['max_props'] and rank[1]%5==0:
                props.append(dict(look=config['shade'],at=[ox+x/10,oz+z/10],
                                  yaw=round(yaw,1),collide=False))
            else:
                trees.extend([x,z,65 + rank[0] % 41])
                stats['trees_added'] += 1
    # Run one shared constraint pass after candidate generation.  The native
    # points stay immutable. Only new triples can move. An impossible placement
    # fails the build rather than reducing density or publishing a trunk conflict.
    if len(trees) // 3 > generated_tree_start:
        spatial = repair_tile_trees(tile, generated_tree_start,
                                    max_shift_m=float(config.get('tree_repair_radius_m', 8.0)))
        if any(c['repairable'] and c['severity']=='error' for c in spatial['unresolved']):
            raise ValueError('unresolved Genesis placement '+key)
        stats['spatial_repaired'] = sum(a['action'] in ('shift', 'raise_to_terrain')
                                       for a in spatial['actions'])
        stats['spatial_dropped'] = spatial['droppedTrees']
        stats['spatial_unresolved'] = len(spatial['unresolved'])
        stats['spatial_unresolved_errors'] = sum(x['severity'] == 'error'
                                                for x in spatial['unresolved'])
        stats['spatial_unresolved_warnings'] = sum(x['severity'] == 'warning'
                                                  for x in spatial['unresolved'])
    if life is not None:
        plans = life['plans']
        if props:
            plans.append(dict(version=1,id='life-genesis-'+key,name='海口街道 · 推断布置',
                          tile=key,district=district,type='open-community',anchor=props[0]['at'],
                          floors=[],props=props,parking=[],trees=[],bikes=[],clear=[[[props[0]['at'][0]-.5,props[0]['at'][1]-.5],[props[0]['at'][0]+.5,props[0]['at'][1]-.5],[props[0]['at'][0]+.5,props[0]['at'][1]+.5],[props[0]['at'][0]-.5,props[0]['at'][1]+.5]]]))
        life['hash'] = hashlib.sha256(json.dumps(plans,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()[:12]
        stats['props_added'] = len(props)
    return stats
