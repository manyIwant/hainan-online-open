"""Experimental road geometry validation and profile fitting.

The native 8815 worker owns rendering and collision delivery.  This module is
an offline, dependency-free geometry layer for the three reviewed Haikou pilot
owners.  It makes two properties explicit before a worker integration is
attempted:

* road rows are converted to world metres with one stable owner frame
* a longitudinal profile is shared by all rows of a way, including rows that
  cross a 1 km tile boundary

The profile fitter is intentionally conservative.  It reports terrain cut/fill
and grade violations instead of silently changing a published tile.  A future
worker adapter may consume a reviewed profile sidecar after player acceptance.
"""
from __future__ import annotations

from dataclasses import dataclass
from math import floor, hypot, isfinite
from typing import Callable, Iterable, Mapping, Sequence

Point3 = tuple[float, float, float]
Terrain = Callable[[float, float], float]

SCHEMA = "hainan.road-geometry.v1"
TILE_SIZE_M = 1000.0
_ENDPOINT_EPS_M = 0.25


@dataclass(frozen=True)
class RoadSegment:
    owner: str
    row: int
    way: str
    template: int
    width_m: float
    flags: int
    start: Point3
    end: Point3

    @property
    def length_m(self) -> float:
        return hypot(self.end[0] - self.start[0], self.end[1] - self.start[1])

    @property
    def tile(self) -> tuple[int, int]:
        i, j = (int(v) for v in self.owner.split("_"))
        return i, j

    @property
    def crosses_owner_edge(self) -> bool:
        i, j = self.tile
        x0, z0 = i * TILE_SIZE_M, j * TILE_SIZE_M
        return any(abs(v - q) <= _ENDPOINT_EPS_M for v, q in (
            (self.start[0], x0), (self.start[0], x0 + TILE_SIZE_M),
            (self.start[1], z0), (self.start[1], z0 + TILE_SIZE_M),
            (self.end[0], x0), (self.end[0], x0 + TILE_SIZE_M),
            (self.end[1], z0), (self.end[1], z0 + TILE_SIZE_M),
        ))


@dataclass(frozen=True)
class Endpoint:
    segment: RoadSegment
    at_start: bool

    @property
    def point(self) -> Point3:
        return self.segment.start if self.at_start else self.segment.end


@dataclass(frozen=True)
class ProfileSample:
    distance_m: float
    x: float
    z: float
    terrain_m: float
    design_m: float
    cut_fill_m: float

    @property
    def grade(self) -> float | None:
        return None


@dataclass(frozen=True)
class RoadProfile:
    way: str
    samples: tuple[ProfileSample, ...]
    max_grade: float
    source_owners: tuple[str, ...]

    @property
    def max_abs_grade(self) -> float:
        if len(self.samples) < 2:
            return 0.0
        return max(abs((b.design_m - a.design_m) / (b.distance_m - a.distance_m))
                   for a, b in zip(self.samples, self.samples[1:])
                   if b.distance_m > a.distance_m)

    @property
    def max_cut_m(self) -> float:
        return max((max(0.0, -s.cut_fill_m) for s in self.samples), default=0.0)

    @property
    def max_fill_m(self) -> float:
        return max((max(0.0, s.cut_fill_m) for s in self.samples), default=0.0)


def _owner(tile: Mapping[str, object]) -> str:
    try:
        return f"{int(tile['ix'])}_{int(tile['iz'])}"
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError("tile requires integer ix and iz") from exc


def load_segments(tile: Mapping[str, object], streets: Mapping[str, object]) -> tuple[RoadSegment, ...]:
    """Decode one native tile and its row-aligned street sidecar."""
    owner = _owner(tile)
    rows = tile.get("r", ())
    ids = streets.get("ri", ())
    if not isinstance(rows, Sequence) or not isinstance(ids, Sequence) or len(rows) != len(ids):
        raise ValueError(f"road/street row mismatch for {owner}")
    out: list[RoadSegment] = []
    ox, oz = int(tile["ix"]) * TILE_SIZE_M, int(tile["iz"]) * TILE_SIZE_M
    for row, (raw, way) in enumerate(zip(rows, ids)):
        if not isinstance(raw, Sequence) or len(raw) != 9 or not isinstance(way, str) or not way:
            raise ValueError(f"malformed road row {owner}:{row}")
        template, width_dm, flags, ax, az, ay, bx, bz, by = raw
        values = (template, width_dm, flags, ax, az, ay, bx, bz, by)
        if not all(isinstance(v, (int, float)) and isfinite(float(v)) for v in values):
            raise ValueError(f"non-finite road row {owner}:{row}")
        width_m = float(width_dm) / 10.0
        if width_m <= 0:
            raise ValueError(f"non-positive road width {owner}:{row}")
        out.append(RoadSegment(owner, row, way, int(template), width_m, int(flags),
                               (ox + float(ax) / 10.0, oz + float(az) / 10.0, float(ay) / 10.0),
                               (ox + float(bx) / 10.0, oz + float(bz) / 10.0, float(by) / 10.0)))
    return tuple(out)


def _near(a: Point3, b: Point3, eps: float) -> bool:
    return hypot(a[0] - b[0], a[1] - b[1]) <= eps


def endpoint_pairs(segments: Iterable[RoadSegment], tolerance_m: float = _ENDPOINT_EPS_M,
                   same_way_only: bool = False) -> tuple[tuple[Endpoint, Endpoint, float, float], ...]:
    """Find endpoint joins with horizontal and vertical residuals.

    A pair is emitted once.  The vertical residual is useful even when native
    rows encode zero endpoint heights, because a later terrain/profile adapter
    can fill the missing datum without changing this topology result.
    """
    if not isfinite(tolerance_m) or tolerance_m <= 0:
        raise ValueError("tolerance_m must be positive")
    ends = [Endpoint(s, at) for s in segments for at in (True, False)]
    cells: dict[tuple[int, int], list[Endpoint]] = {}
    for e in ends:
        p = e.point
        cells.setdefault((floor(p[0] / tolerance_m), floor(p[1] / tolerance_m)), []).append(e)
    found: list[tuple[Endpoint, Endpoint, float, float]] = []
    seen: set[tuple[str, int, bool, str, int, bool]] = set()
    for left in ends:
        p = left.point
        ix, iz = floor(p[0] / tolerance_m), floor(p[1] / tolerance_m)
        for x in range(ix - 1, ix + 2):
            for z in range(iz - 1, iz + 2):
                for right in cells.get((x, z), ()):
                    if left is right or left.segment is right.segment:
                        continue
                    if same_way_only and left.segment.way != right.segment.way:
                        continue
                    key = (left.segment.owner, left.segment.row, left.at_start,
                           right.segment.owner, right.segment.row, right.at_start)
                    reverse = (key[3], key[4], key[5], key[0], key[1], key[2])
                    if key in seen or reverse in seen:
                        continue
                    horizontal = hypot(p[0] - right.point[0], p[1] - right.point[1])
                    if horizontal > tolerance_m:
                        continue
                    seen.add(key)
                    found.append((left, right, horizontal, p[2] - right.point[2]))
    return tuple(sorted(found, key=lambda r: (
        r[0].segment.way, r[0].segment.owner, r[0].segment.row,
        r[1].segment.owner, r[1].segment.row)))


def _ordered_way_segments(segments: Sequence[RoadSegment], way: str) -> tuple[RoadSegment, ...]:
    """Order rows by connected endpoints, retaining a deterministic fallback."""
    rows = [s for s in segments if s.way == way]
    if not rows:
        return ()
    remaining = set(rows)
    first = min(remaining, key=lambda s: (s.start[0], s.start[1], s.owner, s.row))
    ordered = [first]
    remaining.remove(first)
    while remaining:
        tail = ordered[-1].end
        candidates: list[tuple[float, RoadSegment, bool]] = []
        for row in remaining:
            candidates.append((hypot(tail[0] - row.start[0], tail[1] - row.start[1]), row, False))
            candidates.append((hypot(tail[0] - row.end[0], tail[1] - row.end[1]), row, True))
        distance, row, reverse = min(candidates, key=lambda r: (r[0], r[1].owner, r[1].row, r[2]))
        if distance > _ENDPOINT_EPS_M:
            # Disconnected pieces of one OSM way are kept in a stable order. A
            # caller can report this as a topology break instead of inventing a
            # join.
            row = min(remaining, key=lambda s: (s.owner, s.row))
            reverse = False
        if reverse:
            row = RoadSegment(row.owner, row.row, row.way, row.template, row.width_m,
                              row.flags, row.end, row.start)
        ordered.append(row)
        remaining.remove(next(s for s in remaining if s.owner == row.owner and s.row == row.row))
    return tuple(ordered)


def _sample_segment(segment: RoadSegment, terrain: Terrain, spacing_m: float) -> list[tuple[float, float, float, float]]:
    length = segment.length_m
    if length <= 1e-9:
        return [(0.0, segment.start[0], segment.start[1], float(terrain(segment.start[0], segment.start[1])))]
    count = max(1, int((length + spacing_m - 1e-9) // spacing_m))
    samples = []
    for i in range(count + 1):
        t = i / count
        x = segment.start[0] + (segment.end[0] - segment.start[0]) * t
        z = segment.start[1] + (segment.end[1] - segment.start[1]) * t
        y = float(terrain(x, z))
        if not isfinite(y):
            raise ValueError(f"non-finite terrain at {x},{z}")
        samples.append((length * t, x, z, y))
    return samples


def _constrain_grade(raw: Sequence[float], distances: Sequence[float], max_grade: float) -> list[float]:
    """Project heights onto a symmetric max-grade envelope.

    The two passes keep the profile close to sampled terrain while preventing a
    single DEM spike from becoming an impossible road slope. Endpoints remain
    terrain anchored. This is a proposal for review, not a published edit.
    """
    if len(raw) != len(distances):
        raise ValueError("profile arrays differ")
    if not raw:
        return []
    out = list(raw)
    for i in range(1, len(out)):
        limit = max_grade * max(0.0, distances[i] - distances[i - 1])
        out[i] = max(out[i - 1] - limit, min(out[i], out[i - 1] + limit))
    for i in range(len(out) - 2, -1, -1):
        limit = max_grade * max(0.0, distances[i + 1] - distances[i])
        out[i] = max(out[i + 1] - limit, min(out[i], out[i + 1] + limit))
    return out


def fit_profile(segments: Sequence[RoadSegment], way: str, terrain: Terrain,
                max_grade: float = 0.08, spacing_m: float = 10.0) -> RoadProfile:
    """Build a terrain-backed longitudinal profile for one OSM way."""
    if not isfinite(max_grade) or not 0 < max_grade <= .5:
        raise ValueError("max_grade must be in (0,.5]")
    if not isfinite(spacing_m) or spacing_m <= 0:
        raise ValueError("spacing_m must be positive")
    ordered = _ordered_way_segments(tuple(segments), way)
    if not ordered:
        raise ValueError(f"unknown way {way}")
    raw: list[tuple[float, float, float, float]] = []
    distance_offset = 0.0
    for index, segment in enumerate(ordered):
        points = _sample_segment(segment, terrain, spacing_m)
        if index:
            points = points[1:]
        raw.extend((distance_offset + d, x, z, y) for d, x, z, y in points)
        distance_offset += segment.length_m
    design = _constrain_grade([r[3] for r in raw], [r[0] for r in raw], max_grade)
    samples = tuple(ProfileSample(d, x, z, terrain_y, design_y, design_y - terrain_y)
                    for (d, x, z, terrain_y), design_y in zip(raw, design))
    owners = tuple(dict.fromkeys(s.owner for s in ordered))
    return RoadProfile(way, samples, max_grade, owners)


def continuity_report(segments: Iterable[RoadSegment], tolerance_m: float = _ENDPOINT_EPS_M) -> dict:
    """Summarise topology and vertical seam evidence without mutating inputs."""
    rows = tuple(segments)
    pairs = endpoint_pairs(rows, tolerance_m)
    same_way = endpoint_pairs(rows, tolerance_m, same_way_only=True)
    cross_owner = [p for p in pairs if p[0].segment.owner != p[1].segment.owner]
    broken = [p for p in same_way if abs(p[3]) > .05]
    return {
        "schema": SCHEMA,
        "segmentCount": len(rows),
        "wayCount": len({s.way for s in rows}),
        "endpointJoinCount": len(pairs),
        "sameWayJoinCount": len(same_way),
        "crossOwnerJoinCount": len(cross_owner),
        "crossOwnerVerticalResidualM": round(max((abs(p[3]) for p in cross_owner), default=0.0), 4),
        "sameWayVerticalBreaks": [
            {"way": p[0].segment.way,
             "a": [p[0].segment.owner, p[0].segment.row, "start" if p[0].at_start else "end"],
             "b": [p[1].segment.owner, p[1].segment.row, "start" if p[1].at_start else "end"],
             "horizontalM": round(p[2], 4), "verticalM": round(p[3], 4)}
            for p in broken
        ],
        "edgeSegments": sum(s.crosses_owner_edge for s in rows),
        "mutated": False,
    }


def _fnv1a(values: Sequence[int]) -> int:
    """Match the native worker's 32-bit row identity hash."""
    value = 2166136261
    value = ((value ^ len(values)) * 16777619) & 0xffffffff
    for number in values:
        value = ((value ^ int(number)) * 16777619) & 0xffffffff
    return value


def _nearest_sample(profile: RoadProfile, point: Point3) -> ProfileSample:
    if not profile.samples:
        raise ValueError(f"profile has no samples for {profile.way}")
    return min(profile.samples, key=lambda sample: hypot(sample.x - point[0], sample.z - point[1]))


def build_profile_sidecars(segments: Sequence[RoadSegment], profiles: Mapping[str, RoadProfile],
                           raw_rows: Mapping[tuple[str, int], Sequence[int]],
                           max_snap_m: float = 2.0) -> dict[str, dict]:
    """Encode a reviewed profile proposal using the native road-fix height field.

    ``n`` is the existing native sidecar operation that writes per-vertex road
    height offsets into ``tile.r``. Values are decimetres relative to the DEM,
    because the worker's ``terrainRoadSurface(x,z,offset)`` adds the value to
    ``terrain.heightAt``. The output is deliberately marked ``proposal`` and is
    not mounted by Genesis automatically.
    """
    if not isfinite(max_snap_m) or max_snap_m <= 0:
        raise ValueError("max_snap_m must be positive")
    by_owner: dict[str, list[int]] = {}
    rows_by_owner = {s.owner: s for s in segments}
    for segment in segments:
        profile = profiles.get(segment.way)
        if profile is None:
            raise ValueError(f"missing profile for {segment.way}")
        raw = raw_rows.get((segment.owner, segment.row))
        if raw is None or len(raw) < 9 or (len(raw) - 3) % 3:
            raise ValueError(f"missing raw row for {segment.owner}:{segment.row}")
        offsets: list[int] = []
        for index in range(3, len(raw), 3):
            point = (segment.start[0] if index == 3 else segment.end[0],
                     segment.start[1] if index == 3 else segment.end[1], 0.0)
            sample = _nearest_sample(profile, point)
            distance = hypot(sample.x - point[0], sample.z - point[1])
            if distance > max_snap_m:
                raise ValueError(f"profile snap {distance:.3f}m exceeds limit for {segment.owner}:{segment.row}")
            # Store the offset from DEM, not an absolute world height.
            offsets.append(int(round((sample.design_m - sample.terrain_m) * 10.0)))
        by_owner.setdefault(segment.owner, []).extend(
            [segment.row, _fnv1a(list(raw)), len(offsets), *offsets])
    result = {}
    for owner, n in sorted(by_owner.items()):
        result[owner] = {
            "v": 1,
            "tile": owner,
            "proposal": True,
            "schema": SCHEMA,
            "n": n,
        }
    return result


def profile_report(segments: Sequence[RoadSegment], profiles: Mapping[str, RoadProfile]) -> dict:
    """Return deterministic evidence for a profile proposal without mutating tiles."""
    rows = []
    for way in sorted(profiles):
        profile = profiles[way]
        rows.append({
            "way": way,
            "owners": list(profile.source_owners),
            "samples": len(profile.samples),
            "maxAbsGrade": round(profile.max_abs_grade, 6),
            "maxCutM": round(profile.max_cut_m, 3),
            "maxFillM": round(profile.max_fill_m, 3),
        })
    return {
        "schema": SCHEMA,
        "wayCount": len(rows),
        "segmentCount": len(segments),
        "profiles": rows,
        "mutated": False,
        "runtimeMounted": False,
    }
