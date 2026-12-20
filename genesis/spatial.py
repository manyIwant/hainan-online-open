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
from math import atan2, cos, hypot, pi, sin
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
    if len(out) < 3:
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

    def __post_init__(self) -> None:
        if self.kind in {"building", "water", "yard", "green"}:
            object.__setattr__(self, "geometry", _normalise_polygon(self.geometry))
        else:
            points = tuple((float(x), float(z)) for x, z in self.geometry)
            if not points:
                raise ValueError("empty feature geometry")
            object.__setattr__(self, "geometry", points)
        if self.width < 0 or self.trunk_radius < 0 or self.crown_radius < 0 or self.clearance < 0:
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
        pad = max(self.width / 2, self.trunk_radius, self.crown_radius, self.clearance)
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
        if cell_size <= 0:
            raise ValueError("cell_size must be positive")
        self.cell_size = float(cell_size)
        self.features = tuple(sorted(features, key=lambda f: f.id))
        if len({f.id for f in self.features}) != len(self.features):
            raise ValueError("duplicate feature id")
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
                    if other.id not in seen:
                        seen.add(other.id)
                        yield other

    def with_features(self, features: Iterable[Feature]) -> "SpatialWorld":
        return SpatialWorld(features, self.cell_size)


def _line_distance(a: Feature, b: Feature) -> float:
    return min(segment_distance(x, y, u, v)
               for x, y in zip(a.geometry, a.geometry[1:])
               for u, v in zip(b.geometry, b.geometry[1:]))


def _feature_distance(a: Feature, b: Feature) -> float:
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
    if not _vertical_overlap(a, b):
        return []
    # Water and buildings/roots are hard exclusions. Bridges can opt into water.
    if "water" in (a.kind, b.kind):
        water, other = (a, b) if a.kind == "water" else (b, a)
        if other.allow_water or other.kind == "bridge":
            return []
        distance = _feature_distance(water, other)
        radius = other.trunk_radius if other.kind == "tree" else other.clearance
        if distance <= radius + _EPS:
            return [Conflict(a.id, b.id, "water_occupancy", "error", max(0.0, radius - distance), other.generated)]
        return []

    distance = _feature_distance(a, b)
    if a.kind == "tree" or b.kind == "tree":
        tree, other = (a, b) if a.kind == "tree" else (b, a)
        # Roads and other linear facilities use a swept corridor.  A trunk
        # close to the carriageway is a hard conflict even when its centre is
        # outside the centreline geometry.
        corridor = other.width / 2 + other.clearance if other.is_line else 0.0
        trunk = tree.trunk_radius + tree.clearance + corridor
        if distance <= trunk + _EPS:
            return [Conflict(a.id, b.id, "tree_trunk_occupancy", "error", max(0.0, trunk-distance), tree.generated)]
        if tree.crown_radius:
            penetration = tree.crown_radius + tree.clearance - distance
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
        if a.kind == b.kind == "road":
            return []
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

    if distance <= a.clearance + b.clearance + _EPS:
        return [Conflict(a.id, b.id, "occupancy_overlap", "error",
                         max(0.0, a.clearance+b.clearance-distance), a.generated or b.generated)]
    return []


def scan(world: SpatialWorld, terrain: Optional[Terrain] = None,
         max_crown_penetration: float = 2.0) -> tuple[Conflict, ...]:
    """Return sorted conflicts, including ground/terrain penetration checks."""
    if max_crown_penetration < 0:
        raise ValueError("negative crown penetration limit")
    conflicts: list[Conflict] = []
    for a in world.features:
        for b in world.candidates(a):
            if a.id >= b.id:
                continue
            conflicts.extend(_pair_conflicts(a, b, max_crown_penetration))
        if terrain is not None and a.ground_z is not None:
            ground = terrain(*a.center)
            if a.ground_z < ground - 0.05:
                conflicts.append(Conflict(a.id, "terrain", "ground_penetration", "error",
                                          ground-a.ground_z, a.generated))
    return tuple(sorted(conflicts, key=lambda c: (c.a, c.b, c.reason)))


def _safe(feature: Feature, others: Sequence[Feature], terrain: Optional[Terrain],
         max_crown_penetration: float) -> bool:
    world = SpatialWorld((*others, feature))
    # Existing native/native defects remain evidence.  They must not prevent a
    # generated candidate from finding a safe location around them.  A shallow
    # crown overlap is an allowed warning, so only hard errors reject a point.
    return not any(c.severity == "error" and (c.a == feature.id or c.b == feature.id)
                   for c in scan(world, terrain, max_crown_penetration))


def repair(world: SpatialWorld, terrain: Optional[Terrain] = None,
           max_shift_m: float = 8.0, max_crown_penetration: float = 2.0) -> tuple[SpatialWorld, dict]:
    """Repair generated objects deterministically and report every action.

    Trees and point facilities are moved on a concentric 16-direction lattice.
    When no safe point exists they are dropped.  Native/source features are
    retained even if they already conflict, and all such conflicts remain in
    ``unresolved``.  Ground penetration is corrected by raising a generated
    feature to the terrain datum when possible.
    """
    if max_shift_m < 0:
        raise ValueError("negative max_shift_m")
    current = list(world.features)
    actions: list[dict] = []
    dropped: list[str] = []
    # Process generated objects in stable id order, preserving native features.
    for original in sorted((f for f in current if f.generated), key=lambda f: f.id):
        if original not in current:
            continue
        others = [f for f in current if f.id != original.id]
        candidate = original
        if terrain is not None and original.ground_z is not None:
            target = terrain(*original.center)
            if original.ground_z < target - 0.05:
                candidate = replace(candidate, ground_z=target, z_min=candidate.z_min + target-original.ground_z,
                                    z_max=candidate.z_max + target-original.ground_z)
                actions.append({"id": original.id, "action": "raise_to_terrain",
                                "deltaM": round(target-original.ground_z, 3)})
        if _safe(candidate, others, terrain, max_crown_penetration):
            if candidate != original and original in current:
                current[current.index(original)] = candidate
            continue
        cx, cz = candidate.center
        directions = sorted((angle, dx, dz) for i in range(16)
                            for angle in (2*pi*i/16,)
                            for dx, dz in ((cos(angle), sin(angle)),))
        found = None
        steps = max(1, int(max_shift_m / 0.5))
        for step in range(1, steps + 1):
            distance = step * 0.5
            for _, dx, dz in directions:
                moved = replace(candidate, geometry=tuple((x + dx*distance, z + dz*distance)
                                                          for x, z in candidate.geometry))
                if _safe(moved, others, terrain, max_crown_penetration):
                    found = moved
                    break
            if found is not None:
                break
        if found is not None:
            current[current.index(original)] = found
            actions.append({"id": original.id, "action": "shift", "from": [round(cx,3),round(cz,3)],
                            "to": [round(found.center[0],3),round(found.center[1],3)],
                            "distanceM": round(hypot(found.center[0]-cx, found.center[1]-cz),3)})
        else:
            current.remove(original)
            dropped.append(original.id)
            actions.append({"id": original.id, "action": "drop", "reason": "no_safe_position"})
    repaired = SpatialWorld(current, world.cell_size)
    unresolved = [c.as_dict() for c in scan(repaired, terrain, max_crown_penetration)]
    return repaired, {"schema": SCHEMA, "actions": actions, "dropped": dropped,
                      "unresolved": unresolved, "inputCount": len(world.features),
                      "outputCount": len(repaired.features)}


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
    repair may move/drop only those points.
    """
    features: list[Feature] = []
    key = f"{tile['ix']}_{tile['iz']}"
    for i, row in enumerate(tile.get("b", ())):
        if len(row) < 10:
            raise ValueError("malformed building row")
        features.append(Feature(f"{key}:building:{i}", "building", _flat_ring(tile, row[4:]),
                                z_min=0.0, z_max=float(row[1])/10.0, clearance=0.05))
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
    waters = tile.get("w", ())
    water_records = list(waters)
    # Native area sidecars use type 1 for water polygons.  Keep the same
    # conservative interpretation as Genesis rules.py instead of dropping a
    # shoreline that is represented outside ``w``.
    for area in tile.get("a", ()):
        if isinstance(area, (list, tuple)) and len(area) > 2 and area[0] == 1:
            water_records.append(area[2])
    for i, water in enumerate(water_records):
        flat = water[0] if isinstance(water, (list, tuple)) and water and isinstance(water[0], (list, tuple)) else water
        try:
            features.append(Feature(f"{key}:water:{i}", "water", _flat_ring(tile, flat), clearance=0.0))
        except (TypeError, ValueError):
            # Water sidecars may contain metadata before the ring. Skip only
            # unrecognised records so a malformed explicit ring still fails.
            continue
    points = list(range(len(tile.get("t", ())) // 3)) if tree_indices is None else list(tree_indices)
    generated = set(generated_tree_indices or ())
    trees = tile.get("t", ())
    ox, oz = int(tile["ix"])*1000.0, int(tile["iz"])*1000.0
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
    representation, and dropped points are removed as complete triples.  The
    returned proof is suitable for the delivery report and regression tests.
    """
    trees = tile.get("t", ())
    if len(trees) % 3 or not 0 <= generated_start <= len(trees)//3:
        raise ValueError("invalid generated tree start")
    generated = set(range(generated_start, len(trees)//3))
    world = tile_world(tile, generated_tree_indices=generated)
    repaired, proof = repair(world, terrain=terrain, max_shift_m=max_shift_m)
    key = f"{tile['ix']}_{tile['iz']}"
    updates = {}
    dropped = set(proof["dropped"])
    for feature in repaired.features:
        index = feature.metadata.get("treeIndex") if feature.kind == "tree" else None
        if index in generated:
            ox, oz = int(tile["ix"])*1000.0, int(tile["iz"])*1000.0
            updates[int(index)] = (round((feature.center[0]-ox)*10),
                                   round((feature.center[1]-oz)*10))
    native = list(trees[:generated_start*3])
    appended = []
    for index in sorted(generated):
        feature_id = f"{key}:tree:{index}"
        if feature_id in dropped:
            continue
        if index not in updates:
            raise ValueError("repair lost generated tree")
        appended.extend((*updates[index], trees[index*3+2]))
    # Mapping is intentionally explicit, so a future tree record format cannot
    # silently produce malformed triples.
    tile["t"] = native + appended
    # Re-scan after decimetre quantisation.  A diagonal move can round by up to
    # five centimetres, so the proof must describe the bytes that will really
    # be delivered rather than the unquantised candidate.
    final_world = tile_world(tile, generated_tree_indices=range(generated_start,
                                                                  len(tile["t"]) // 3))
    proof["unresolved"] = [c.as_dict() for c in scan(final_world)]
    proof["updatedTrees"] = len(updates)
    proof["droppedTrees"] = len(dropped)
    return proof


def placement_conflicts(world: SpatialWorld, feature: Feature,
                        max_crown_penetration: float = 2.0) -> tuple[Conflict, ...]:
    """Check one candidate against an existing world without adding it."""
    return tuple(c for c in scan(world.with_features((*world.features, feature)),
                                 max_crown_penetration=max_crown_penetration)
                 if c.a == feature.id or c.b == feature.id)


def report(world: SpatialWorld, terrain: Optional[Terrain] = None) -> dict:
    conflicts = scan(world, terrain)
    return {"schema": SCHEMA, "featureCount": len(world.features),
            "counts": {"building": sum(f.kind == "building" for f in world.features),
                       "road": sum(f.kind == "road" for f in world.features),
                       "water": sum(f.kind == "water" for f in world.features),
                       "tree": sum(f.kind == "tree" for f in world.features)},
            "conflictCount": len(conflicts),
            "errors": sum(c.severity == "error" for c in conflicts),
            "warnings": sum(c.severity == "warning" for c in conflicts),
            "conflicts": [c.as_dict() for c in conflicts]}
