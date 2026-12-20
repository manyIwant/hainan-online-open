"""Static native geometry measurements; no model, route or collision edits.

Use world metres throughout. A frontage clearance here is a 2-D distance to a
road edge, not a cadastral setback or proof of a door, sidewalk or shop.
"""
from collections import Counter, defaultdict
from math import floor, hypot, inf, ceil
from typing import NamedTuple


def ring(tile, flat):
    if len(flat) < 6 or len(flat) % 2:
        raise ValueError('invalid flat ring')
    x, z = tile['ix'] * 1000, tile['iz'] * 1000
    return [(x + u / 10, z + v / 10) for u, v in zip(flat[::2], flat[1::2])]


def bounds(points):
    xs, zs = zip(*points)
    return min(xs), min(zs), max(xs), max(zs)


def area(points):
    if len(points) < 3:
        return 0.
    # Translate first to avoid subtracting products of large world coordinates.
    ox, oz = points[0]
    return abs(sum((x - ox) * (v - oz) - (z - oz) * (u - ox)
                   for (x, z), (u, v) in zip(points, points[1:] + points[:1]))) / 2


def quantiles(values):
    values = sorted(values)
    if not values:
        return {'n': 0}
    return dict(n=len(values), **{
        'p' + str(q): round(values[ceil(q * len(values) / 100) - 1], 2)
        for q in (10, 25, 50, 75, 95, 100)
    })


def _point_distance(p, a, b):
    x, z = a
    u, v = b[0] - x, b[1] - z
    dx, dz = p[0] - x, p[1] - z
    f = max(0., min(1., (dx * u + dz * v) / (u*u + v*v or 1.)))
    return hypot(dx - f*u, dz - f*v)


def _cross(a, b, c):
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def ring_distance(points, a, b):
    """Minimum closed polygon/segment distance, including contained segments."""
    inside = False
    distance = inf
    x, z = a
    for c, d in zip(points, points[1:] + points[:1]):
        if ((c[1] > z) != (d[1] > z)
                and x < c[0] + (z - c[1]) * (d[0] - c[0]) / (d[1] - c[1])):
            inside = not inside
        if (_cross(a, b, c) * _cross(a, b, d) < 0
                and _cross(c, d, a) * _cross(c, d, b) < 0):
            return 0.
        distance = min(distance, _point_distance(c, a, b),
                       _point_distance(a, c, d), _point_distance(b, c, d))
    return 0. if inside else distance


class Road(NamedTuple):
    owner: str
    row: int
    way: str
    start: tuple
    end: tuple
    template: int
    width: float
    walk: float
    bike: float
    flags: int
    elevated: bool

    @property
    def reach(self):
        # Team real_shell.corridor_reach. The worker can still clip differently.
        extra = max(.35, min(1.5, self.walk - self.bike)) if 2 <= self.template <= 5 else .35
        return self.width / 2 + self.bike + extra


def roads(tile, streets):
    """Validate parallel arrays before joining lane metadata with geometry."""
    ox, oz = tile['ix'] * 1000, tile['iz'] * 1000
    key = f"{tile['ix']}_{tile['iz']}"
    rp, ri = streets['rp'], streets['ri']
    if len(ri) != len(tile['r']) or len(rp) != 9 * len(ri):
        raise ValueError('road and profile count mismatch ' + key)
    for i, r in enumerate(tile['r']):
        tpl, width, flags, ax, az, ay, bx, bz, by = r
        idx, typ, _, walk, bike, *_ = rp[9*i:9*i+9]
        if idx != i or typ != tpl or width <= 0 or min(walk, bike) < 0:
            raise ValueError('invalid road profile ' + key)
        yield Road(key, i, ri[i], (ox + ax/10, oz + az/10), (ox + bx/10, oz + bz/10),
                   tpl, width/10, walk/10, bike/10, flags, bool(ay or by))


def _bins(box, radius=0.):
    x1, z1, x2, z2 = box
    for x in range(floor((x1-radius) / 50), floor((x2+radius) / 50) + 1):
        for z in range(floor((z1-radius) / 50), floor((z2+radius) / 50) + 1):
            yield x, z


class RoadGrid:
    """Retain segment ownership but search across tile boundaries."""
    def __init__(self):
        self.index = defaultdict(list)
        self.pad = 0.

    def extend(self, rows):
        for row in rows:
            if row.template > 6 or row.elevated:
                continue
            self.pad = max(self.pad, row.reach)
            box = bounds([row.start, row.end])
            for key in _bins(box):
                self.index[key].append((box, row))

    def distances(self, points, radius=None):
        outer = self.pad if radius is None else radius
        box = bounds(points)
        x1, z1, x2, z2 = box
        seen = set()
        for key in _bins(box, outer):
            for (l, t, r, b), row in self.index.get(key, ()):
                if (r < x1-outer or b < z1-outer or l > x2+outer or t > z2+outer
                        or row in seen):
                    continue
                seen.add(row)
                value = ring_distance(points, row.start, row.end)
                if value <= outer:
                    yield row, value


def suggestions(tile, streets, profile):
    """Bound an existing design hypothesis on default, local streets only.

    No use of 3.2 m as measured evidence. The returned limit is advisory and
    may be applied only by an explicitly selected Genesis pilot.
    """
    base = float(profile['max_walk_m'])
    if not 1.5 <= base <= 3.2:
        raise ValueError('unexpected local sidewalk bound')
    index = RoadGrid()
    index.extend(r for r in roads(tile, streets)
                 if r.template == 5 and r.flags == 0 and r.walk == 3.2 and not r.bike)
    near = {}
    for building in tile['b']:
        for r, d in index.distances(ring(tile, building[4:]), radius=15):
            near[r] = min(near.get(r, inf), d - r.width / 2)
    # Crossings are for review, never for squeezing the path into the wall.
    # Never extrapolate a narrow row's clearance to the rest of the district.
    ox, oz = tile['ix'] * 1000, tile['iz'] * 1000
    caps = {}
    conflicts = 0
    boundary = 0
    for r, gap in near.items():
        if gap < 1.8:
            conflicts += 1
            continue
        if any(not (ox+15 < x < ox+985 and oz+15 < z < oz+985)
               for x, z in (r.start, r.end)):
            boundary += 1
            continue
        limit = max(15, floor((gap - .3) * 10 + 1e-8))
        if limit < round(base * 10):
            caps[str(r.row)] = limit
    return dict(max_walk_m=base, base_max_walk_m=base, sample_rows=len(near)-conflicts,
                conflict_rows=conflicts, boundary_rows=boundary, row_caps_dm=caps,
                evidence='D', reason='local_clearance_minus_0.3m' if caps else 'retain_design_limit')


def measure(tile, streets, appearance, config, road_grid):
    buildings = tile['b']
    if len(appearance['b']) != len(buildings):
        raise ValueError('unbound appearance')
    rows = list(roads(tile, streets))
    plots = [ring(tile, b[4:]) for b in buildings]
    surfaces = [area(shape) for shape in plots]
    heights = [b[1] / 10 for b in buildings]
    edge_gaps = []
    for shape in plots:
        nearest = min((d - r.width / 2 for r, d in road_grid.distances(shape, 50)), default=None)
        if nearest is not None:
            edge_gaps.append(nearest)
    return {
        'owner': f"{tile['ix']}_{tile['iz']}",
        'nativeHeightM': quantiles(heights),
        'footprintM2': quantiles(surfaces),
        'footprintSumM2': round(sum(surfaces), 1),
        'extrusionVolumeM3': round(sum(a*h for a, h in zip(surfaces, heights)), 1),
        'heightBandsM': {
            'le12': sum(h <= 12 for h in heights),
            'gt12le24': sum(12 < h <= 24 for h in heights),
            'gt24le60': sum(24 < h <= 60 for h in heights),
            'gt60': sum(h > 60 for h in heights),
        },
        'nativeRoofCode': Counter(str(row[0]) for row in buildings),
        'nativeAppearanceBasis': Counter((a[3] or 'unknown') if a else 'unknown'
                                         for a in appearance['b']),
        'nativeRoadWidthM': quantiles(r.width for r in rows),
        'nativeWalkM': quantiles(r.walk for r in rows),
        'roadSegmentSumM': round(sum(hypot(r.end[0]-r.start[0], r.end[1]-r.start[1])
                                     for r in rows), 1),
        'roadTemplates': Counter(str(r.template) for r in rows),
        'nearestRoadEdgeWithin50m': quantiles(edge_gaps),
        'nonpositiveRoadEdgeGaps': sum(g <= 0 for g in edge_gaps),
        'nativeTreePoints': len(tile['t']) // 3,
        'advisory': suggestions(tile, streets, config),
        'unknown': ['surveyHeight', 'frontageShopShare', 'legalSetback', 'constructionYear',
                    'actualRoof', 'cladding', 'gateAccess', 'treeSpecies', 'streetFurniture'],
    }
