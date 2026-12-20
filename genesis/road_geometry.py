"""Pilot-only graph fitting in native world metres, without third-party packages.

Station is horizontal arclength. A sample stores signed dy/ds. The authoritative
between-sample curve is cubic Hermite, not a linear road-fix offset. This module
does not mount patches. Structural spans require separate height verification.
"""

from __future__ import annotations

from bisect import bisect_right
from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from heapq import heappop, heappush
from math import ceil, floor, hypot, isfinite
from typing import Callable

Point3 = tuple[float, float, float]
Terrain = Callable[[float, float], float]

SCHEMA = "hainan.road-geometry.v2"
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
    structure: str = "ground"
    layer: int = 0

    @property
    def key(self):
        return self.owner, self.row

    @property
    def level(self):
        return self.structure, self.layer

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
        return any(
            abs(v - q) <= _ENDPOINT_EPS_M
            for v, q in (
                (self.start[0], x0),
                (self.start[0], x0 + TILE_SIZE_M),
                (self.start[1], z0),
                (self.start[1], z0 + TILE_SIZE_M),
                (self.end[0], x0),
                (self.end[0], x0 + TILE_SIZE_M),
                (self.end[1], z0),
                (self.end[1], z0 + TILE_SIZE_M),
            )
        )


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

    grade: float = 0.0


@dataclass(frozen=True)
class RoadProfile:
    way: str
    samples: tuple[ProfileSample, ...]
    max_grade: float
    source_owners: tuple[str, ...]
    spans: tuple[tuple[str, int, bool, int, int], ...] = ()

    @property
    def max_abs_curvature(self):
        return max(
            (abs(k) for a, b in zip(self.samples, self.samples[1:]) for k in _bezier(a, b)[1]),
            default=0.0,
        )

    @property
    def max_abs_grade(self) -> float:
        peak = 0.0
        for a, b in zip(self.samples, self.samples[1:]):
            (left, mid, right), _ = _bezier(a, b)
            peak = max(peak, abs(left), abs(right))
            den = left - 2 * mid + right
            t = (left - mid) / den if den else -1
            if 0 < t < 1:
                peak = max(peak, abs((1 - t) ** 2 * left + 2 * t * (1 - t) * mid + t * t * right))
        return peak

    def height_at(self, station_m):
        """Interpolate the signed tangent and elevation data at a station."""
        if (
            not self.samples
            or not self.samples[0].distance_m <= station_m <= self.samples[-1].distance_m
        ):
            raise ValueError("station out of range")
        k = bisect_right([s.distance_m for s in self.samples], station_m)
        if k == len(self.samples):
            return self.samples[-1].design_m
        a, b = self.samples[k - 1 : k + 1]
        d = b.distance_m - a.distance_m
        t = (station_m - a.distance_m) / d
        return (
            a.design_m
            + (b.design_m - a.design_m) * t * t * (3 - 2 * t)
            + d * t * (1 - t) * ((1 - t) * a.grade - t * b.grade)
        )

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


def load_segments(
    tile: Mapping[str, object], streets: Mapping[str, object], tags_by_way=None
) -> tuple[RoadSegment, ...]:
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
        tags = tags_by_way or {}
        t = tags.get(way, tags.get(way.removeprefix("osm:"), {}))
        kinds = [
            k
            for k in ("bridge", "tunnel")
            if str(t.get(k, "no")).lower() not in ("no", "false", "0", "")
        ]
        if len(kinds) > 1:
            raise ValueError(f"ambiguous structure {way}")
        kind = kinds[0] if kinds else "ground"
        layer = int(t.get("layer", {"ground": 0, "bridge": 1, "tunnel": -1}[kind]))
        out.append(
            RoadSegment(
                owner,
                row,
                way,
                int(template),
                width_m,
                int(flags),
                (ox + float(ax) / 10.0, oz + float(az) / 10.0, float(ay) / 10.0),
                (ox + float(bx) / 10.0, oz + float(bz) / 10.0, float(by) / 10.0),
                kind,
                layer,
            )
        )
    return tuple(out)


def _near(a: Point3, b: Point3, eps: float) -> bool:
    return hypot(a[0] - b[0], a[1] - b[1]) <= eps


def endpoint_pairs(
    segments: Iterable[RoadSegment], tolerance_m: float = _ENDPOINT_EPS_M, same_way_only: bool = False
) -> tuple[tuple[Endpoint, Endpoint, float, float], ...]:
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
                    if left.segment.level != right.segment.level:
                        continue
                    if same_way_only and left.segment.way != right.segment.way:
                        continue
                    key = (
                        left.segment.owner,
                        left.segment.row,
                        left.at_start,
                        right.segment.owner,
                        right.segment.row,
                        right.at_start,
                    )
                    reverse = (key[3], key[4], key[5], key[0], key[1], key[2])
                    if key in seen or reverse in seen:
                        continue
                    horizontal = hypot(p[0] - right.point[0], p[1] - right.point[1])
                    if horizontal > tolerance_m:
                        continue
                    seen.add(key)
                    found.append((left, right, horizontal, p[2] - right.point[2]))
    return tuple(
        sorted(
            found,
            key=lambda r: (
                r[0].segment.way,
                r[0].segment.owner,
                r[0].segment.row,
                r[1].segment.owner,
                r[1].segment.row,
            ),
        )
    )


def _paths(segments, tolerance=_ENDPOINT_EPS_M):
    """Return maximal nonbranching paths in a level-aware undirected multigraph."""
    rows = sorted(segments, key=lambda s: s.key)
    if len({s.key for s in rows}) != len(rows):
        raise ValueError("duplicate road row")
    for row in rows:
        if not all(map(isfinite, row.start + row.end)) or row.length_m < 1e-7:
            raise ValueError(f"invalid or zero length {row.key}")
        if row.structure not in ("ground", "bridge", "tunnel"):
            raise ValueError("unknown road structure")
    # Use complete-link cliques so a chain of near-misses cannot bridge a gap.
    adj, node, cells = defaultdict(list), {}, defaultdict(list)
    ends = [Endpoint(s, at) for s in rows for at in (True, False)]
    for e in sorted(ends, key=lambda e: (e.segment.level, e.point[:2], e.segment.key)):
        x, z, _ = e.point
        i, j = floor(x / tolerance), floor(z / tolerance)
        choices = []
        for a in range(i - 1, i + 2):
            for b in range(j - 1, j + 2):
                for k in cells[e.segment.level, a, b]:
                    if all(
                        q.segment != e.segment and _near(q.point, e.point, tolerance) for q in adj[k]
                    ):
                        choices.append((hypot(k[1] - x, k[2] - z), k))
        if choices:
            k = min(choices)[1]
        else:
            k = (e.segment.level, x, z, len(adj))
            cells[e.segment.level, i, j].append(k)
        node[e] = k
        adj[k].append(e)
    paths, seen = [], set()
    # Consume branches from their true boundaries first. Leftovers are cycles.
    for start in sorted(adj, key=lambda k: (len(adj[k]) == 2, k)):
        for e in adj[start]:
            if e.segment.key in seen:
                continue
            path = []
            while True:
                row = e.segment
                seen.add(row.key)
                path.append((row, e.at_start))
                end = node[Endpoint(row, not e.at_start)]
                if len(adj[end]) != 2:
                    break
                e = next(q for q in adj[end] if q.segment != row)
                if e.segment.key in seen:
                    break
            paths.append((start, end, path))
    return adj, paths


def way_chains(segments, way):
    _, paths = _paths(s for s in segments if s.way == way)
    return tuple(
        tuple(s if forward else replace(s, start=s.end, end=s.start) for s, forward in path)
        for _, _, path in paths
    )


def _ordered_way_segments(segments, way):
    chains = way_chains(segments, way)
    if len(chains) > 1:
        raise ValueError("branched or disconnected way, use way_chains or fit_network")
    return chains[0] if chains else ()


def _bezier(a, b):
    """Quadratic grade control polygon and exact endpoint second derivatives."""
    d = b.distance_m - a.distance_m
    m = 3 * (b.design_m - a.design_m) / d - a.grade - b.grade
    return (a.grade, m, b.grade), (2 * (m - a.grade) / d, 2 * (b.grade - m) / d)


def _envelope(graph, targets):
    # Multi-source shortest paths compute min_j(target[j] + distance[j,i]).
    out = dict(targets)
    queue = []
    for k, v in targets.items():
        heappush(queue, (v, k))
    while queue:
        v, k = heappop(queue)
        if v != out[k]:
            continue
        for j, cost in graph[k]:
            if v + cost < out.get(j, float("inf")):
                out[j] = v + cost
                heappush(queue, (v + cost, j))
    return out


def _junctions(adj, paths, grade, curvature, anchor, terrain):
    graph = defaultdict(list)
    for a, b, path in paths:
        d = sum(s.length_m for s, _ in path)
        # At a junction the baseline cubic starts/ends flat. A free isolated
        # chain can use a straight grade, retaining its full allowable slope.
        cap = (
            grade * d
            if len(adj[a]) == len(adj[b]) == 1
            else min(grade * d / 1.5, curvature * d * d / 6)
        )
        graph[a].append((b, cap))
        graph[b].append((a, cap))
    targets = {}
    for k in graph:
        values = [float(terrain(*e.point[:2])) + e.point[2] for e in adj[k]]
        if not all(map(isfinite, values)):
            raise ValueError("non-finite junction height")
        targets[k] = sum(values) / len(values)

    def bounds(values):
        return _envelope(graph, values), _envelope(graph, {k: -v for k, v in values.items()})

    ceiling, floor_neg = bounds(targets)
    fixed = {k: v for k, v in targets.items() if anchor and len(adj[k]) == 1}
    hi, lo = bounds(fixed)
    for k in hi:
        if hi[k] + lo[k] < -1e-8:
            raise ValueError("infeasible endpoint anchors for junction envelope")
    return {
        k: fixed.get(
            k, max(-lo.get(k, float("inf")), min(hi.get(k, float("inf")), (v - floor_neg[k]) / 2))
        )
        for k, v in ceiling.items()
    }


def _curve(stations, raw, start, end, straight, grade, curvature):
    """Diffuse DEM noise then blend with a feasible cubic using analytic bounds."""
    length = stations[-1]
    heights = list(raw)
    heights[0], heights[-1] = start, end
    # Distance-weighted Laplacian preserves an affine profile even on short rows.
    for _ in range(6):
        old = heights[:]
        for i in range(1, len(old) - 1):
            l, r = stations[i] - stations[i - 1], stations[i + 1] - stations[i]
            heights[i] = (old[i] + (r * old[i - 1] + l * old[i + 1]) / (l + r)) * 0.5
    proposed, base = [], []
    slope = (end - start) / length
    for i, x in enumerate(stations):
        t = x / length
        if straight:
            h, g = start + t * (end - start), slope
        else:
            h, g = start + t * t * (3 - 2 * t) * (end - start), 6 * t * (1 - t) * slope
        if i == 0 or i == len(stations) - 1:
            h = heights[i]
        base.append(ProfileSample(x, 0, 0, 0, h, 0, g))
        if 0 < i < len(heights) - 1:
            g = (heights[i + 1] - heights[i - 1]) / (stations[i + 1] - stations[i - 1])
        proposed.append(ProfileSample(x, 0, 0, 0, heights[i], 0, g))
    # A cubic Hermite's derivative lies in the convex hull of three controls.
    # Its vertical curvature in station coordinates is linear per interval.
    base = _blend(base, proposed, grade, curvature)
    # One sharp transition must not flatten the rest of a long alignment.
    # Local cubic bumps have zero height and tangent at both support ends.
    # A least-squares step reduces squared error to the diffused DEM. Project
    # each update into the same exact derivative/curvature envelope.
    radius = (len(base) - 1) // 2
    while radius >= 2:
        for mid in range(radius, len(base) - 1, radius):
            lo, hi = mid - radius, min(mid + radius, len(base) - 1)
            delta = []
            for i in range(lo, hi + 1):
                sign = 1 if i <= mid else -1
                edge = lo if i <= mid else hi
                scale = abs(stations[mid] - stations[edge])
                u = abs(stations[i] - stations[edge]) / scale
                delta.append((u * u * (3 - 2 * u), sign * 6 * u * (1 - u) / scale))
            old = base[lo : hi + 1]
            step = sum(
                (heights[i + lo] - a.design_m) * w for i, (a, (w, _)) in enumerate(zip(old, delta))
            ) / sum(w * w for w, _ in delta)
            target = [
                replace(a, design_m=a.design_m + step * w, grade=a.grade + step * dw)
                for a, (w, dw) in zip(old, delta)
            ]
            base[lo : hi + 1] = _blend(old, target, grade, curvature)
        radius //= 2
    return [(s.design_m, s.grade) for s in base]


def _blend(base, proposed, grade, curvature):
    mix = 1.0
    for i in range(1, len(base)):
        old = _bezier(base[i - 1], base[i])
        new = _bezier(proposed[i - 1], proposed[i])
        for a, b, limit in zip(old, new, (grade, curvature)):
            for u, v in zip(a, b):
                if abs(v) > limit and v != u:
                    mix = max(0.0, min(mix, ((limit if v > 0 else -limit) - u) / (v - u)))
    candidate = [
        replace(
            a,
            design_m=a.design_m + mix * (b.design_m - a.design_m),
            grade=a.grade + mix * (b.grade - a.grade),
        )
        for a, b in zip(base, proposed)
    ]
    # A feasible cubic can have a middle Bernstein control outside the
    # admissible interval. In this case the convex-hull shortcut alone is
    # insufficient. Recheck the true extrema and retain the feasible iterate
    # if a local bump or cancellation at short station spacing overshoots.
    audit = RoadProfile("", tuple(candidate), grade, ())
    if audit.max_abs_grade > grade + 1e-10 or audit.max_abs_curvature > curvature + 1e-10:
        return base
    return candidate


def _fit(segments, terrain, max_grade, spacing_m, max_curvature, anchor_ends, tolerance_m):
    if (
        not all(isfinite(x) and x > 0 for x in (max_grade, spacing_m, max_curvature, tolerance_m))
        or max_grade > 0.5
    ):
        raise ValueError("invalid geometry limits")
    adj, paths = _paths(segments, tolerance_m)
    junctions = _junctions(adj, paths, max_grade, max_curvature, anchor_ends, terrain)
    results, profiles = {}, []
    for first, last, path in paths:
        samples, raw, spans, records = [], [], [], []
        offset = 0.0
        for row, forward in path:
            a, b = (row.start, row.end) if forward else (row.end, row.start)
            count = max(2, ceil(row.length_m / spacing_m))
            pts = []
            start = max(0, len(samples) - 1)
            for i in range(count + 1):
                t = i / count
                x, z, h = (a[k] * (1 - t) + b[k] * t for k in range(3))
                y = float(terrain(x, z))
                if not isfinite(y):
                    raise ValueError("non-finite terrain")
                d = row.length_m * t
                pts.append((d, x, z, y))
                if i or not samples:
                    samples.append(offset + d)
                    raw.append(y + h)
            spans.append((*row.key, forward, start, len(samples) - 1))
            records.append(pts)
            offset += row.length_m
        curve = _curve(
            samples,
            raw,
            junctions[first],
            junctions[last],
            len(adj[first]) == len(adj[last]) == 1,
            max_grade,
            max_curvature,
        )
        combined = []
        for (row, forward), span, pts in zip(path, spans, records):
            part = []
            for i, (d, x, z, y) in enumerate(pts):
                j = span[3] + i
                h, g = curve[j]
                if i or not combined:
                    combined.append(ProfileSample(samples[j], x, z, y, h, h - y, g))
                part.append(ProfileSample(d, x, z, y, h, h - y, g))
            if not forward:
                part = [
                    replace(p, distance_m=row.length_m - p.distance_m, grade=-p.grade)
                    for p in reversed(part)
                ]
            results[row.key] = RoadProfile(
                row.way, tuple(part), max_grade, (row.owner,), ((*row.key, True, 0, len(part) - 1),)
            )
        profiles.append(
            RoadProfile(
                path[0][0].way,
                tuple(combined),
                max_grade,
                tuple(dict.fromkeys(s.owner for s, _ in path)),
                tuple(spans),
            )
        )
    return results, profiles


def fit_network(
    segments,
    terrain,
    max_grade=0.08,
    spacing_m=10.0,
    max_curvature=0.004,
    anchor_ends=False,
    tolerance_m=_ENDPOINT_EPS_M,
):
    """Fit all ways together. Results keyed by (owner,row) in original direction."""
    return _fit(segments, terrain, max_grade, spacing_m, max_curvature, anchor_ends, tolerance_m)[0]


def fit_profile(
    segments,
    way,
    terrain,
    max_grade=0.08,
    spacing_m=10.0,
    max_curvature=0.004,
    anchor_ends=True,
    tolerance_m=_ENDPOINT_EPS_M,
):
    """One simple way. Hard-anchor its open ends by default, fail on conflicts."""
    _, profiles = _fit(
        [s for s in segments if s.way == way],
        terrain,
        max_grade,
        spacing_m,
        max_curvature,
        anchor_ends,
        tolerance_m,
    )
    if not profiles:
        raise ValueError(f"unknown way {way}")
    if len(profiles) != 1:
        raise ValueError("branched or disconnected way, use fit_network")
    return profiles[0]


def continuity_report(segments: Iterable[RoadSegment], tolerance_m: float = _ENDPOINT_EPS_M) -> dict:
    """Summarise topology and vertical seam evidence without mutating inputs."""
    rows = tuple(segments)
    pairs = endpoint_pairs(rows, tolerance_m)
    same_way = endpoint_pairs(rows, tolerance_m, same_way_only=True)
    cross_owner = [p for p in pairs if p[0].segment.owner != p[1].segment.owner]
    broken = [p for p in same_way if abs(p[3]) > 0.05]
    return {
        "schema": SCHEMA,
        "segmentCount": len(rows),
        "wayCount": len({s.way for s in rows}),
        "endpointJoinCount": len(pairs),
        "sameWayJoinCount": len(same_way),
        "crossOwnerJoinCount": len(cross_owner),
        "crossOwnerVerticalResidualM": round(max((abs(p[3]) for p in cross_owner), default=0.0), 4),
        "sameWayVerticalBreaks": [
            {
                "way": p[0].segment.way,
                "a": [p[0].segment.owner, p[0].segment.row, "start" if p[0].at_start else "end"],
                "b": [p[1].segment.owner, p[1].segment.row, "start" if p[1].at_start else "end"],
                "horizontalM": round(p[2], 4),
                "verticalM": round(p[3], 4),
            }
            for p in broken
        ],
        "edgeSegments": sum(s.crosses_owner_edge for s in rows),
        "mutated": False,
    }


def _fnv1a(values: Sequence[int]) -> int:
    """Match the native worker's 32-bit row identity hash."""
    value = 2166136261
    value = ((value ^ len(values)) * 16777619) & 0xFFFFFFFF
    for number in values:
        value = ((value ^ int(number)) * 16777619) & 0xFFFFFFFF
    return value


def build_profile_sidecars(
    segments: Sequence[RoadSegment],
    profiles: Mapping,
    raw_rows: Mapping[tuple[str, int], Sequence[int]],
    max_snap_m: float = 2.0,
) -> dict[str, dict]:
    """Preview two-vertex offsets for the full-elevation 8815 branch.

    Worker function Z2 reads wire field y into local variable n. A legacy
    research alias n is retained for old callers only. The intermediate
    design heights and tangents are not representable in this wire format.
    """
    if not isfinite(max_snap_m) or max_snap_m <= 0:
        raise ValueError("max_snap_m must be positive")
    result = {}
    seen = set()
    for s in sorted(segments, key=lambda r: r.key):
        if s.key in seen:
            raise ValueError(f"duplicate road row {s.key}")
        seen.add(s.key)
        p = profiles.get(s.key, profiles.get(s.way))
        if p is None or p.way != s.way:
            raise ValueError(f"missing profile for {s.key}")
        spans = [(at, begin, end) for owner, row, at, begin, end in p.spans if (owner, row) == s.key]
        if len(spans) != 1:
            raise ValueError(f"missing or ambiguous profile span {s.key}")
        forward, begin, end = spans[0]
        samples = p.samples[begin : end + 1]
        if not forward:
            samples = samples[::-1]
        raw = raw_rows.get(s.key)
        # Never reuse the endpoint for an interior vertex of a polyline.
        if raw is None or len(raw) != 9:
            raise ValueError(f"expected two native vertices for {s.key}")
        check = load_segments({"ix": s.tile[0], "iz": s.tile[1], "r": [raw]}, {"ri": [s.way]})[0]
        if replace(check, row=s.row, structure=s.structure, layer=s.layer) != s:
            raise ValueError(f"source row changed {s.key}")
        for q, pt in zip((samples[0], samples[-1]), (s.start, s.end)):
            if hypot(q.x - pt[0], q.z - pt[1]) > max_snap_m:
                raise ValueError(f"profile endpoint mismatch {s.key}")
        offsets = [round(q.cut_fill_m * 10) for q in (samples[0], samples[-1])]
        wire = result.setdefault(
            s.owner,
            {
                "v": 1,
                "tile": s.owner,
                "proposal": True,
                "schema": SCHEMA,
                "y": [],
                "loss": {
                    "interiorSamples": 0,
                    "maxOffsetErrorM": 0.0,
                    "unresolvedStructures": 0,
                    "containsTangents": False,
                },
            },
        )
        wire["y"].extend([s.row, _fnv1a(raw), 2, *offsets])
        wire["n"] = wire["y"]  # legacy research reports only, ignored by Worker
        loss = wire["loss"]
        loss["interiorSamples"] += len(samples) - 2
        loss["unresolvedStructures"] += int(s.structure != "ground")
        for q in samples:
            t = abs(q.distance_m - samples[0].distance_m) / s.length_m
            error = abs(q.cut_fill_m - (offsets[0] * (1 - t) + offsets[1] * t) / 10)
            loss["maxOffsetErrorM"] = max(loss["maxOffsetErrorM"], error)
    return result


def profile_report(segments: Sequence[RoadSegment], profiles: Mapping[str, RoadProfile]) -> dict:
    """Return deterministic evidence for a profile proposal without mutating tiles."""
    rows = []
    for way in sorted(profiles):
        profile = profiles[way]
        rows.append(
            {
                "way": profile.way,
                "owners": list(profile.source_owners),
                "samples": len(profile.samples),
                "maxAbsGrade": round(profile.max_abs_grade, 6),
                "maxAbsCurvaturePerM": round(profile.max_abs_curvature, 8),
                "maxCutM": round(profile.max_cut_m, 3),
                "maxFillM": round(profile.max_fill_m, 3),
            }
        )
    return {
        "schema": SCHEMA,
        "wayCount": len({p.way for p in profiles.values()}),
        "segmentCount": len(segments),
        "profiles": rows,
        "mutated": False,
        "runtimeMounted": False,
    }
