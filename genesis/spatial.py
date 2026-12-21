"""Deterministic spatial occupancy and collision constraints for 8815 tiles.

The native renderer remains the owner of meshes and collision delivery.  This
module operates on the same world-metre coordinates before a generated object
is appended to a tile.  It provides a small, dependency-free broad phase,
geometry predicates, conflict reports, and conservative repair for generated
objects.  Source/native objects are never silently moved or deleted.

Schema: ``hainan.spatial-constraints.v1``.
"""
from __future__ import annotations

from dataclasses import dataclass, field, replace
from math import cos, floor, hypot, isfinite, pi, sin
from typing import Callable, Iterable, Iterator, Mapping, MutableMapping, Optional, Sequence, Tuple

Point = Tuple[float, float]
Polygon = Tuple[Point, ...]
Terrain = Callable[[float, float], float]

SCHEMA = "hainan.spatial-constraints.v1"
_EPS = 1e-8


def _bounds(points: Sequence[Point], pad: float = 0.0) -> tuple[float, float, float, float]:
    if not points:
        raise ValueError("empty geometry")
    xs = [p[0] for p in points]
    zs = [p[1] for p in points]
    return min(xs) - pad, min(zs) - pad, max(xs) + pad, max(zs) + pad


def _cross(a: Point, b: Point, c: Point) -> float:
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def _point_segment_distance(p: Point, a: Point, b: Point) -> float:
    dx, dz = b[0] - a[0], b[1] - a[1]
    den = dx * dx + dz * dz
    if den <= _EPS:
        return hypot(p[0] - a[0], p[1] - a[1])
    t = max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dz) / den))
    return hypot(p[0] - (a[0] + t * dx), p[1] - (a[1] + t * dz))


def segment_distance(a: Point, b: Point, c: Point, d: Point) -> float:
    """Minimum 2-D distance between two closed segments."""
    if _segments_intersect(a, b, c, d):
        return 0.0
    return min(_point_segment_distance(a, c, d), _point_segment_distance(b, c, d),
               _point_segment_distance(c, a, b), _point_segment_distance(d, a, b))


def _segments_intersect(a: Point, b: Point, c: Point, d: Point) -> bool:
    def orient(p: Point, q: Point, r: Point) -> float:
        return _cross(p, q, r)

    def on(p: Point, q: Point, r: Point) -> bool:
        return (min(p[0], r[0]) - _EPS <= q[0] <= max(p[0], r[0]) + _EPS and
                min(p[1], r[1]) - _EPS <= q[1] <= max(p[1], r[1]) + _EPS)

    o1, o2, o3, o4 = orient(a, b, c), orient(a, b, d), orient(c, d, a), orient(c, d, b)
    if ((o1 > _EPS and o2 < -_EPS) or (o1 < -_EPS and o2 > _EPS)) and \
       ((o3 > _EPS and o4 < -_EPS) or (o3 < -_EPS and o4 > _EPS)):
        return True
    return ((abs(o1) <= _EPS and on(a, c, b)) or (abs(o2) <= _EPS and on(a, d, b)) or
            (abs(o3) <= _EPS and on(c, a, d)) or (abs(o4) <= _EPS and on(c, b, d)))


def point_in_polygon(point: Point, polygon: Sequence[Point]) -> bool:
    """Even-odd point test, with boundary included."""
    if len(polygon) < 3:
        return False
    x, z = point
    inside = False
    for a, b in zip(polygon, (*polygon[1:], polygon[0])):
        if _point_segment_distance(point, a, b) <= _EPS:
            return True
        if (a[1] > z) != (b[1] > z):
            hit = (b[0] - a[0]) * (z - a[1]) / (b[1] - a[1]) + a[0]
            if x < hit:
                inside = not inside
    return inside


def polygon_segment_distance(polygon: Sequence[Point], a: Point, b: Point) -> float:
    if point_in_polygon(a, polygon) or point_in_polygon(b, polygon):
        return 0.0
    return min(segment_distance(c, d, a, b)
               for c, d in zip(polygon, (*polygon[1:], polygon[0])))


def _polygon_polyline_distance(polygon: Sequence[Point], line: Sequence[Point]) -> float:
    return min(polygon_segment_distance(polygon, a, b)
               for a, b in zip(line, line[1:]))


def polygon_distance(a: Sequence[Point], b: Sequence[Point]) -> float:
    if not a or not b:
        return float("inf")
    if any(point_in_polygon(p, b) for p in a) or any(point_in_polygon(p, a) for p in b):
        return 0.0
    return min(segment_distance(x, y, u, v)
               for x, y in zip(a, (*a[1:], a[0]))
               for u, v in zip(b, (*b[1:], b[0])))


def _normalise_polygon(points: Iterable[Point]) -> Polygon:
    out = tuple((float(x), float(z)) for x, z in points)
    if len(out) >= 2 and out[0] == out[-1]:
        out = out[:-1]
    if len(set(out)) < 3 or not all(isfinite(v) for p in out for v in p):
        raise ValueError("polygon needs at least three points")
    return out


@dataclass(frozen=True)
class Feature:
    """A collision/occupancy feature in world metres.

    ``geometry`` is a polygon for area features, a line for roads/facilities,
    and one point for trees or point equipment.  ``width`` applies to line
    features.  Tree crowns are represented by ``crown_radius`` around the
    point.  Generated features may be repaired.  Native/source features are
    immutable constraints and are never changed by :func:`repair`.
    """

    id: str
    kind: str
    geometry: Tuple[Point, ...]
    z_min: float = 0.0
    z_max: float = 0.0
    width: float = 0.0
    trunk_radius: float = 0.0
    crown_radius: float = 0.0
    clearance: float = 0.0
    generated: bool = False
    ground_z: Optional[float] = None
    allow_water: bool = False
    metadata: Mapping[str, object] = field(default_factory=dict, compare=False)

    holes: Tuple[Polygon, ...] = ()
    root_radius: float = 0.0
    crown_base: Optional[float] = None

    def __post_init__(self) -> None:
        if not self.id or not all(isfinite(v) for v in (self.z_min, self.z_max, self.width,
                                                        self.trunk_radius, self.crown_radius,
                                                        self.root_radius, self.clearance)):
            raise ValueError("invalid occupancy dimensions")
        if self.ground_z is not None and not isfinite(self.ground_z):
            raise ValueError("invalid base")
        if self.crown_base is not None and not self.z_min <= self.crown_base <= self.z_max:
            raise ValueError("invalid canopy height")
        if self.kind == 'tree' and len(self.geometry) != 1:
            raise ValueError("tree requires a single root")
        if self.holes and self.kind not in {'water','building','yard','green'}:
            raise ValueError("holes require an area")
        object.__setattr__(self, "holes", tuple(_normalise_polygon(r) for r in self.holes))
        if self.kind in {"building", "water", "yard", "green"}:
            object.__setattr__(self, "geometry", _normalise_polygon(self.geometry))
        else:
            points = tuple((float(x), float(z)) for x, z in self.geometry)
            if not points or not all(isfinite(v) for p in points for v in p):
                raise ValueError("invalid point or line")
            object.__setattr__(self, "geometry", points)
        if self.root_radius < 0 or self.width < 0 or self.trunk_radius < 0 or self.crown_radius < 0 or self.clearance < 0:
            raise ValueError("negative occupancy radius")
        if self.z_max < self.z_min:
            raise ValueError("invalid vertical extent")

    @property
    def center(self) -> Point:
        if len(self.geometry) == 1:
            return self.geometry[0]
        return (sum(p[0] for p in self.geometry) / len(self.geometry),
                sum(p[1] for p in self.geometry) / len(self.geometry))

    @property
    def is_area(self) -> bool:
        return self.kind in {"building", "water", "yard", "green"} and len(self.geometry) >= 3

    @property
    def is_line(self) -> bool:
        return self.kind in {"road", "bridge", "sidewalk", "fence", "rail", "facility"} and len(self.geometry) >= 2

    @property
    def bounds(self) -> tuple[float, float, float, float]:
        pad = max(self.width / 2, self.trunk_radius, self.crown_radius, self.root_radius) + self.clearance
        return _bounds(self.geometry, pad)


@dataclass(frozen=True)
class Conflict:
    a: str
    b: str
    reason: str
    severity: str
    penetration_m: float = 0.0
    repairable: bool = False

    def as_dict(self) -> dict:
        return {"a": self.a, "b": self.b, "reason": self.reason,
                "severity": self.severity, "penetrationM": round(self.penetration_m, 3),
                "repairable": self.repairable}


class SpatialWorld:
    """A deterministic spatial index over one or more 8815 tiles."""

    def __init__(self, features: Iterable[Feature] = (), cell_size: float = 50.0):
        if not isfinite(cell_size) or cell_size <= 0:
            raise ValueError("cell_size must be positive")
        self.cell_size = float(cell_size)
        self.features = tuple(sorted(features, key=lambda f: f.id))
        if len({f.id for f in self.features}) != len(self.features):
            raise ValueError("duplicate feature id")
        self._bounds = {f.id: f.bounds for f in self.features}
        self._index: dict[tuple[int, int], list[Feature]] = {}
        for feature in self.features:
            x1, z1, x2, z2 = feature.bounds
            for ix in range(int(x1 // self.cell_size), int(x2 // self.cell_size) + 1):
                for iz in range(int(z1 // self.cell_size), int(z2 // self.cell_size) + 1):
                    self._index.setdefault((ix, iz), []).append(feature)

    def candidates(self, feature: Feature) -> Iterator[Feature]:
        seen = set()
        x1, z1, x2, z2 = feature.bounds
        for ix in range(int(x1 // self.cell_size), int(x2 // self.cell_size) + 1):
            for iz in range(int(z1 // self.cell_size), int(z2 // self.cell_size) + 1):
                for other in self._index.get((ix, iz), ()):
                    if other.id in seen:
                        continue
                    seen.add(other.id)
                    u, v, r, s = self._bounds[other.id]
                    if x1 <= r+_EPS and z1 <= s+_EPS and x2+_EPS >= u and z2+_EPS >= v:
                        yield other

    def with_features(self, features: Iterable[Feature]) -> "SpatialWorld":
        return SpatialWorld(features, self.cell_size)


def _line_distance(a: Feature, b: Feature) -> float:
    return min(segment_distance(x, y, u, v)
               for x, y in zip(a.geometry, a.geometry[1:])
               for u, v in zip(b.geometry, b.geometry[1:]))


def _inside_hole(area, feature):
    # All vertices inside is insufficient for a concave hole. Check every segment as well.
    for ring in area.holes:
        if not all(point_in_polygon(p,ring) for p in feature.geometry):
            continue
        edges=list(zip(ring, (*ring[1:],ring[0])))
        if len(feature.geometry)==1:
            return min(_point_segment_distance(feature.center,a,b) for a,b in edges)
        path=feature.geometry + (feature.geometry[:1] if feature.is_area else ())
        return min(segment_distance(a,b,c,d) for a,b in edges for c,d in zip(path,path[1:]))
    return None


def _feature_distance(a: Feature, b: Feature) -> float:
    if a.holes:
        distance=_inside_hole(a,b)
        if distance is not None:
            return distance
    if b.holes:
        distance=_inside_hole(b,a)
        if distance is not None:
            return distance
    if a.is_area and b.is_area:
        return polygon_distance(a.geometry, b.geometry)
    if a.is_area and b.is_line:
        return _polygon_polyline_distance(a.geometry, b.geometry)
    if b.is_area and a.is_line:
        return _polygon_polyline_distance(b.geometry, a.geometry)
    if a.is_area and len(b.geometry) == 1:
        p = b.geometry[0]
        if point_in_polygon(p, a.geometry):
            return 0.0
        return min(_point_segment_distance(p, x, y)
                   for x, y in zip(a.geometry, (*a.geometry[1:], a.geometry[0])))
    if b.is_area and len(a.geometry) == 1:
        return _feature_distance(b, a)
    if len(a.geometry) == 1 and len(b.geometry) == 1:
        return hypot(a.geometry[0][0] - b.geometry[0][0], a.geometry[0][1] - b.geometry[0][1])
    if a.is_line and b.is_line:
        return _line_distance(a, b)
    if len(a.geometry) == 1:
        return min(_point_segment_distance(a.geometry[0], x, y)
                   for x, y in zip(b.geometry, b.geometry[1:]))
    return min(_point_segment_distance(b.geometry[0], x, y)
               for x, y in zip(a.geometry, a.geometry[1:]))


def _vertical_overlap(a: Feature, b: Feature) -> bool:
    """Return whether two occupied vertical intervals can collide."""
    return min(a.z_max, b.z_max) + _EPS >= max(a.z_min, b.z_min)


def _pair_conflicts(a: Feature, b: Feature, max_crown_penetration: float) -> list[Conflict]:
    # Green space and yards are planting context, not solid blockers.
    if a.kind in ('green','yard') or b.kind in ('green','yard'):
        return []
    if a.kind==b.kind and a.kind in ('water','road','bridge'):
        return []
    if not _vertical_overlap(a, b):
        return []
    # Water and buildings/roots are hard exclusions. Bridges can opt into water.
    if "water" in (a.kind, b.kind):
        water, other = (a, b) if a.kind == "water" else (b, a)
        if other.allow_water or other.kind == "bridge":
            return []
        distance = _feature_distance(water, other)
        radius = max(other.trunk_radius,other.root_radius,other.width/2) + other.clearance
        if distance <= radius + _EPS:
            return [Conflict(a.id, b.id, "water_occupancy", "error", max(0.0, radius - distance), other.generated)]
        return []

    distance = _feature_distance(a, b)
    if a.kind == b.kind == "tree":
        limit = max(a.root_radius,a.trunk_radius)+max(b.root_radius,b.trunk_radius)+a.clearance+b.clearance
        return ([Conflict(a.id,b.id,"tree_root_spacing","error",max(0.,limit-distance),
                          a.generated or b.generated)] if distance<=limit+_EPS else [])
    if a.kind == "tree" or b.kind == "tree":
        tree, other = (a, b) if a.kind == "tree" else (b, a)
        # Roads and other linear facilities use a swept corridor.  A trunk
        # close to the carriageway is a hard conflict even when its centre is
        # outside the centreline geometry.
        corridor = other.width / 2 + other.clearance
        trunk = tree.trunk_radius + tree.clearance + corridor
        if tree.crown_base is not None and other.z_min > tree.crown_base:
            trunk = -1
        if distance <= trunk + _EPS:
            return [Conflict(a.id, b.id, "tree_trunk_occupancy", "error", max(0.0, trunk-distance), tree.generated)]
        if tree.root_radius and other.z_min<=tree.z_min<=other.z_max:
            root = tree.root_radius+tree.clearance+corridor
            if distance <= root+_EPS:
                return [Conflict(a.id,b.id,"root_occupancy","error",max(0.,root-distance),tree.generated)]
        if (tree.crown_radius and other.kind in ('building','bridge','lamp','facility') and
                (tree.crown_base is None or tree.crown_base<=other.z_max)):
            penetration = tree.crown_radius + tree.clearance + corridor - distance
            if penetration > _EPS:
                # A shallow crown overlap is permitted at an edge.  Deep
                # penetration indicates a tree wall intersection and is a hard
                # conflict.  Keep the warning so placement remains observable.
                severity = "error" if penetration > max_crown_penetration else "warning"
                return [Conflict(a.id, b.id, "tree_crown_overlap", severity,
                                 penetration, tree.generated)]
        return []

    # Roads, sidewalks, rails and fences have a swept width.  Buildings and
    # facilities cannot occupy that corridor.  Two road rows may meet at a
    # junction, therefore roads are excluded from generic road-road checks.
    if {a.kind, b.kind} <= {"road", "bridge", "sidewalk", "rail", "fence", "facility"}:
        clearance = a.width / 2 + b.width / 2 + a.clearance + b.clearance
        if distance <= clearance + _EPS:
            return [Conflict(a.id, b.id, "corridor_overlap", "error", max(0.0, clearance-distance),
                             a.generated or b.generated)]
        return []

    # Apply the swept width when a line is adjacent to an area or point.  A
    # centreline just outside a wall still occupies half the road/fence width.
    if a.is_line or b.is_line:
        line, other = (a, b) if a.is_line else (b, a)
        clearance = line.width / 2 + line.clearance + other.clearance
        if distance <= clearance + _EPS:
            return [Conflict(a.id, b.id, "corridor_overlap", "error",
                             max(0.0, clearance-distance), a.generated or b.generated)]
        return []

    if distance <= a.clearance + b.clearance + (a.width+b.width)/2 + _EPS:
        return [Conflict(a.id, b.id, "occupancy_overlap", "error",
                         max(0.0, a.clearance+b.clearance+(a.width+b.width)/2-distance), a.generated or b.generated)]
    return []


def scan(world: SpatialWorld, terrain: Optional[Terrain] = None,
         max_crown_penetration: float = 2.0) -> tuple[Conflict, ...]:
    """Return sorted conflicts, including ground/terrain penetration checks."""
    if not isfinite(max_crown_penetration) or max_crown_penetration < 0:
        raise ValueError("negative crown penetration limit")
    conflicts: list[Conflict] = []
    for a in world.features:
        for b in world.candidates(a):
            if a.id >= b.id:
                continue
            conflicts.extend(_pair_conflicts(a, b, max_crown_penetration))
        if terrain is not None and a.ground_z is not None:
            ground = _support(a, terrain)
            if a.ground_z < ground - 0.05:
                conflicts.append(Conflict(a.id, "terrain", "ground_penetration", "error",
                                          ground-a.ground_z, a.generated))
    return tuple(sorted(conflicts, key=lambda c: (c.a, c.b, c.reason)))


def _support(feature, terrain):
    heights=[terrain(*p) for p in (*feature.geometry,feature.center)]
    if not all(isfinite(y) for y in heights):
        raise ValueError('non-finite terrain height')
    return max(heights)


def placement_conflicts(world: SpatialWorld, feature: Feature,
                        max_crown_penetration: float = 2.0) -> tuple[Conflict, ...]:
    """Query just the neighbours of a proposed point, never rescan native/native pairs."""
    if not isfinite(max_crown_penetration) or max_crown_penetration<0:
        raise ValueError('invalid penetration limit')
    found=[]
    for other in world.candidates(feature):
        if feature.id == other.id:
            continue
        a,b = (feature,other) if feature.id<other.id else (other,feature)
        found.extend(_pair_conflicts(a,b,max_crown_penetration))
    return tuple(sorted(found,key=lambda c:(c.a,c.b,c.reason)))


def repair(world: SpatialWorld, terrain: Optional[Terrain] = None,
           max_shift_m: float = 8.0, max_crown_penetration: float = 2.0) -> tuple[SpatialWorld, dict]:
    """Keep every source and generated object. Explicitly report impossible placements."""
    if not isfinite(max_shift_m) or max_shift_m < 0:
        raise ValueError("invalid shift bound")
    current = {f.id:f for f in world.features}
    actions = []
    directions=[(cos(i*pi/8),sin(i*pi/8)) for i in range(16)]
    for original in world.features:
        if not original.generated or original.kind not in ('tree','lamp','facility','rail','fence'):
            continue
        def grounded(candidate):
            if terrain is None or candidate.ground_z is None:
                return candidate
            y = _support(candidate,terrain)
            delta = y - candidate.ground_z
            if abs(delta)<=.05:
                return candidate
            return replace(candidate,ground_z=y,z_min=candidate.z_min+delta,z_max=candidate.z_max+delta,
                           crown_base=None if candidate.crown_base is None else candidate.crown_base+delta)
        def safe(candidate):
            return not any(c.severity=='error' for c in placement_conflicts(world,candidate,max_crown_penetration))
        candidate=grounded(original)
        if not safe(candidate) and len(candidate.geometry)==1:
            x,z=original.center
            found=None
            for step in range(1,int(max_shift_m*2)+1):
                for dx,dz in directions:
                    point=x+dx*step/2,z+dz*step/2
                    if 'treeIndex' in original.metadata:
                        point=tuple(round(v*10)/10 for v in point)
                        if any(floor(p/1000)!=floor(q/1000) for p,q in zip(point,(x,z))):
                            continue
                    if hypot(point[0]-x,point[1]-z)>max_shift_m+_EPS:
                        continue
                    move=grounded(replace(original,geometry=(point,)))
                    if safe(move):
                        found=move
                        break
                if found is not None:
                    break
            if found is None:
                actions.append(dict(id=original.id,action='retain',reason='no_safe_position'))
                continue
            candidate=found
            actions.append({'id':original.id,'action':'shift','from':[x,z],'to':list(found.center),
                            'distanceM':round(hypot(found.center[0]-x,found.center[1]-z),3)})
        if candidate.ground_z!=original.ground_z:
            actions.append(dict(id=original.id,action='raise_to_terrain' if candidate.ground_z>original.ground_z
                                else 'lower_to_terrain',deltaM=round(candidate.ground_z-original.ground_z,3)))
        if candidate!=original:
            current[original.id]=candidate
            world=SpatialWorld(current.values(),world.cell_size)
    unresolved=[c.as_dict() for c in scan(world,terrain,max_crown_penetration)]
    return world,dict(schema=SCHEMA,actions=actions,dropped=[],unresolved=unresolved,
                      inputCount=len(current),outputCount=len(world.features))


def _flat_ring(tile: Mapping[str, object], flat: Sequence[float]) -> Polygon:
    if len(flat) < 6 or len(flat) % 2:
        raise ValueError("invalid tile ring")
    ox, oz = int(tile["ix"]) * 1000.0, int(tile["iz"]) * 1000.0
    return tuple((ox + float(x)/10.0, oz + float(z)/10.0)
                 for x, z in zip(flat[::2], flat[1::2]))


def tile_world(tile: Mapping[str, object], tree_indices: Optional[Iterable[int]] = None,
               generated_tree_indices: Optional[Iterable[int]] = None) -> SpatialWorld:
    """Adapt a native 8815 tile into the constraint world.

    ``tree_indices`` defaults to every point in ``tile['t']``.  Callers that
    know which points Genesis appended can pass ``generated_tree_indices`` so
    repair may move only those points.
    """
    features: list[Feature] = []
    key = f"{tile['ix']}_{tile['iz']}"
    for i, row in enumerate(tile.get("b", ())):
        if len(row) < 10:
            raise ValueError("malformed building row")
        features.append(Feature(f"{key}:building:{i}", "building", _flat_ring(tile, row[4:]),
                                z_min=float(row[3])/10.0, z_max=float(row[1])/10.0, clearance=0.05))
    for i, row in enumerate(tile.get("r", ())):
        if len(row) != 9:
            raise ValueError("malformed road row")
        ox, oz = int(tile["ix"])*1000.0, int(tile["iz"])*1000.0
        points = ((ox+float(row[3])/10, oz+float(row[4])/10),
                  (ox+float(row[6])/10, oz+float(row[7])/10))
        kind = "bridge" if row[5] or row[8] else "road"
        features.append(Feature(f"{key}:road:{i}", kind, points,
                                z_min=min(float(row[5]),float(row[8]))/10,
                                z_max=max(float(row[5]),float(row[8]))/10,
                                width=float(row[1])/10.0, clearance=0.1))
    water_records = list(tile.get('w', ()))
    for area in tile.get('a', ()):
        if area[0]==1:
            water_records.append([area[2]])
    for i, water in enumerate(water_records):
        if not water:
            raise ValueError('empty water ring')
        rings=water if isinstance(water[0],(list,tuple)) else [water]
        outer,*holes=(_flat_ring(tile,r) for r in rings)
        features.append(Feature(f"{key}:water:{i}","water",outer,holes=tuple(holes)))
    if len(tile.get('t',()))%3:
        raise ValueError('malformed tree triples')
    points = list(range(len(tile.get("t", ())) // 3)) if tree_indices is None else list(tree_indices)
    generated = set(generated_tree_indices or ())
    trees = tile.get("t", ())
    ox, oz = int(tile["ix"])*1000.0, int(tile["iz"])*1000.0
    if not generated.issubset(points):
        raise ValueError('generated tree index outside selection')
    for i in points:
        if i < 0 or i >= len(trees)//3:
            raise ValueError("tree index out of range")
        x, z, h = trees[3*i:3*i+3]
        features.append(Feature(f"{key}:tree:{i}", "tree", ((ox+float(x)/10, oz+float(z)/10),),
                                z_min=0.0, z_max=float(h)/10.0, trunk_radius=0.25,
                                crown_radius=2.5, clearance=0.1, generated=i in generated,
                                metadata={"treeIndex": i}))
    return SpatialWorld(features)


def repair_tile_trees(tile: MutableMapping[str, object], generated_start: int,
                      terrain: Optional[Terrain] = None, max_shift_m: float = 8.0) -> dict:
    """Repair only Genesis-appended ``tile['t']`` points in place.

    Native tree points before ``generated_start`` remain byte-for-byte
    untouched.  Moved points are quantised back to the tile's decimetre
    representation, and unresolved points retain their original order and coordinates.  The
    returned proof is suitable for the delivery report and regression tests.
    """
    trees = tile.get("t", ())
    if len(trees) % 3 or not 0 <= generated_start <= len(trees)//3:
        raise ValueError("invalid generated tree start")
    generated = set(range(generated_start, len(trees)//3))
    world = tile_world(tile, generated_tree_indices=generated)
    repaired, proof = repair(world, terrain=terrain, max_shift_m=max_shift_m)
    updated=list(trees)
    ox,oz=int(tile["ix"])*1000.0,int(tile["iz"])*1000.0
    changed=0
    for feature in repaired.features:
        if feature.kind!='tree' or not feature.generated:
            continue
        index=3*feature.metadata['treeIndex']
        point=[round((feature.center[0]-ox)*10),round((feature.center[1]-oz)*10)]
        if point!=updated[index:index+2]:
            updated[index:index+2]=point
            changed+=1
    tile['t']=updated
    proof['updatedTrees']=changed
    proof['droppedTrees']=0
    return proof


def report(world: SpatialWorld, terrain: Optional[Terrain] = None) -> dict:
    conflicts = scan(world, terrain)
    from collections import Counter
    return {"schema": SCHEMA, "featureCount": len(world.features),
            "counts": dict(sorted(Counter(f.kind for f in world.features).items())),
            "conflictCount": len(conflicts),
            "errors": sum(c.severity == "error" for c in conflicts),
            "warnings": sum(c.severity == "warning" for c in conflicts),
            "conflicts": [c.as_dict() for c in conflicts]}
