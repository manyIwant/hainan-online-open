import unittest

from .road_geometry import continuity_report, fit_profile, load_segments


class RoadGeometry(unittest.TestCase):
    def tile(self, ix, iz, rows, ids):
        return {"ix": ix, "iz": iz, "r": rows}, {"ri": ids}

    def test_world_frame_and_cross_owner_join(self):
        a, sa = self.tile(-1, 0, [[3, 68, 2, 9900, 5000, 0, 10000, 5000, 0]], ["osm:w1"])
        b, sb = self.tile(0, 0, [[3, 68, 2, 0, 5000, 0, 1000, 5000, 0]], ["osm:w1"])
        rows = load_segments(a, sa) + load_segments(b, sb)
        report = continuity_report(rows)
        self.assertEqual(report["crossOwnerJoinCount"], 1)
        self.assertEqual(report["crossOwnerVerticalResidualM"], 0)
        self.assertEqual(report["edgeSegments"], 2)

    def test_profile_caps_dem_spike_and_reports_fill(self):
        tile, street = self.tile(0, 0, [[5, 60, 0, 0, 0, 0, 1000, 0, 0]], ["osm:w2"])
        rows = load_segments(tile, street)

        def terrain(x, z):
            return 20.0 if 49 <= x <= 51 else 0.0

        profile = fit_profile(rows, "osm:w2", terrain, max_grade=0.08, spacing_m=10)
        self.assertLessEqual(profile.max_abs_grade, 0.0800001)
        self.assertGreater(profile.max_cut_m, 0)
        self.assertEqual(profile.source_owners, ("0_0",))

    def test_row_mismatch_rejected(self):
        tile, street = self.tile(0, 0, [[5, 60, 0, 0, 0, 0, 1000, 0, 0]], [])
        with self.assertRaises(ValueError):
            load_segments(tile, street)

    def test_sidecar_is_offset_and_deterministic(self):
        from .road_geometry import build_profile_sidecars, fit_profile

        tile, street = self.tile(0, 0, [[5, 60, 0, 0, 0, 0, 10000, 0, 0]], ["osm:w3"])
        rows = load_segments(tile, street)
        profile = fit_profile(rows, "osm:w3", lambda x, z: 0.0, max_grade=0.08, spacing_m=100)
        sidecars = build_profile_sidecars(rows, {"osm:w3": profile}, {("0_0", 0): tile["r"][0]})
        self.assertEqual(sidecars["0_0"]["n"][:3], [0, 0x9C63BE5F, 2])
        self.assertEqual(
            sidecars, build_profile_sidecars(rows, {"osm:w3": profile}, {("0_0", 0): tile["r"][0]})
        )
        self.assertTrue(sidecars["0_0"]["proposal"])


class NetworkGeometry(unittest.TestCase):
    @staticmethod
    def make(index, a, b, way="osm:w1", owner="0_0", level="ground", layer=0):
        from .road_geometry import RoadSegment

        return RoadSegment(owner, index, way, 4, 6.0, 0, (*a, 0.0), (*b, 0.0), level, layer)

    def test_reversed_and_permuted(self):
        from .road_geometry import fit_network, way_chains

        rows = [
            self.make(0, (20, 0), (10, 0)),
            self.make(1, (30, 0), (20, 0)),
            self.make(2, (0, 0), (10, 0)),
        ]
        chains = way_chains(rows, "osm:w1")
        self.assertEqual([[s.row for s in p] for p in chains], [[2, 0, 1]])
        self.assertEqual([s.start[0] for s in chains[0]], [0, 10, 20])
        terrain = lambda x, z: 0.015 * x
        result = fit_network(rows, terrain)
        self.assertEqual(result, fit_network(rows[::-1], terrain))
        self.assertAlmostEqual(result["0_0", 0].samples[0].grade, -0.015)
        self.assertAlmostEqual(result["0_0", 0].height_at(5), 0.225)

    def test_no_disconnected_or_branch_jump(self):
        from .road_geometry import fit_network, way_chains

        rows = [self.make(i, (0, 0), end) for i, end in enumerate(((20, 0), (0, 20), (0, -20)))]
        rows.append(self.make(3, (200, 0), (210, 0)))
        self.assertEqual(len(way_chains(rows, "osm:w1")), 4)
        terrain = lambda x, z: float(x > 100) * 90
        with self.assertRaisesRegex(ValueError, "disconnected"):
            fit_profile(rows, "osm:w1", terrain)
        result = fit_network(rows, terrain)
        self.assertEqual(len(result), 4)
        self.assertEqual(result["0_0", 3].height_at(0), 90)
        self.assertEqual(result["0_0", 0].height_at(0), 0)

    def test_cycle_is_closed_and_deterministic(self):
        from .road_geometry import way_chains

        path = [(0, 0), (0, 60), (60, 60), (60, 0), (0, 0)]
        rows = [self.make(i, a, b) for i, (a, b) in enumerate(zip(path, path[1:]))]
        self.assertEqual(len(way_chains(rows, "osm:w1")), 1)
        fit = lambda r: fit_profile(r, "osm:w1", lambda x, z: 0.1 * x + 0.23 * z)
        p = fit(rows)
        self.assertEqual(p, fit(rows[2:] + rows[:2]))
        self.assertEqual(p.samples[0].design_m, p.samples[-1].design_m)
        self.assertEqual(p.samples[0].grade, p.samples[-1].grade)
        self.assertEqual(p.samples[-1].distance_m, 240)
        self.assertEqual(len(p.spans), 4)

    def test_cross_owner_cross_way_and_vertical_separation(self):
        from .road_geometry import endpoint_pairs, fit_network

        rows = [
            self.make(0, (980, 0), (1000, 0)),
            self.make(0, (1000.1, 0), (1020, 0), "osm:w2", "1_0"),
            self.make(1, (1000, 20), (1000, 0), "osm:w3"),
            self.make(2, (1000, 0), (1000, 15), "osm:w4", level="bridge", layer=1),
            self.make(3, (1000, 0), (990, 15), "osm:w5", level="tunnel", layer=-1),
            self.make(4, (1000, 0), (1010, 0), "osm:w6", layer=1),
        ]
        pairs = endpoint_pairs(rows)
        self.assertEqual(len(pairs), 3)
        profiles = fit_network(rows, lambda x, z: (x - 1000) * 0.1 + z * 0.05)
        for l, r, _, _ in pairs:
            x = profiles[l.segment.key].samples[0 if l.at_start else -1]
            y = profiles[r.segment.key].samples[0 if r.at_start else -1]
            self.assertEqual(x.design_m, y.design_m)
            self.assertEqual(x.grade, y.grade)
        self.assertNotEqual(
            profiles["0_0", 0].samples[-1].design_m, profiles["0_0", 2].samples[0].design_m
        )

    def test_bounds_apply_between_knots(self):
        from math import sin

        rows = [self.make(0, (0, 0), (500, 0))]
        p = fit_profile(
            rows,
            "osm:w1",
            lambda x, z: 3 * sin(x * 0.05),
            max_grade=0.06,
            spacing_m=7,
            max_curvature=0.002,
        )
        self.assertLessEqual(p.max_abs_grade, 0.06000001)
        self.assertLessEqual(p.max_abs_curvature, 0.00200001)
        self.assertGreater(p.max_abs_curvature, 0.00001)
        # Independent central second differences include non-knot stations.
        y = [p.height_at(i * 0.25) for i in range(2001)]
        self.assertLessEqual(
            max(abs(a - 2 * b + c) / (0.25**2) for a, b, c in zip(y, y[1:], y[2:])), 0.002001
        )

    def test_nonuniform_stations_and_overshoot(self):
        from .road_geometry import fit_network

        pairs = [(5, 4), (2, 1), (2, 6), (2, 0), (1, 6), (1, 4), (4, 1), (6, 3), (0, 7)]
        points = [(i % 3 * 31.0, i // 3 * 45.0) for i in range(9)]
        roads = [self.make(i, points[a], points[b], str(i)) for i, (a, b) in enumerate(pairs)]
        result = fit_network(roads, lambda x, z: 100 * ((x + z) % 9 - 4), spacing_m=41.83236744004938)
        self.assertLessEqual(max(p.max_abs_grade for p in result.values()), 0.080000001)

    def test_anchors_are_exact_or_rejected(self):
        rows = [self.make(0, (0, 0), (100, 0))]
        p = fit_profile(rows, "osm:w1", lambda x, z: 2 + x * 0.04 + 100 * (x == 50))
        self.assertEqual((p.samples[0].design_m, p.samples[-1].design_m), (2, 6))
        with self.assertRaisesRegex(ValueError, "infeasible"):
            fit_profile(rows, "osm:w1", lambda x, z: x)
        with self.assertRaisesRegex(ValueError, "zero length"):
            fit_profile([self.make(0, (1, 1), (1, 1))], "osm:w1", lambda x, z: 0.0)

    def test_tag_keys_and_level_overrides(self):
        tags = {"w1": {"bridge": "yes", "layer": "2"}, "osm:w2": {"tunnel": "building_passage"}}
        rows = load_segments(
            {"ix": 0, "iz": 0, "r": [[3, 70, 2, 0, 0, 0, 100, 10, 0]] * 3},
            {"ri": ["osm:w1", "osm:w2", "osm:w3"]},
            tags,
        )
        self.assertEqual([r.level for r in rows], [("bridge", 2), ("tunnel", -1), ("ground", 0)])

    def test_wire_field_and_interior_loss(self):
        from .road_geometry import build_profile_sidecars, fit_network

        raw = [3, 70, 0, 0, 0, 0, 1000, 0, 0]
        segments = load_segments({"ix": 0, "iz": 0, "r": [raw]}, {"ri": ["osm:w1"]})
        profiles = fit_network(segments, lambda x, z: 20 * (x == 50))

        def encode(row):
            return build_profile_sidecars(segments, profiles, {("0_0", 0): row})["0_0"]

        proposal = encode(raw)
        self.assertEqual(proposal["y"][2:], [2, 0, 0])
        self.assertGreater(proposal["loss"]["maxOffsetErrorM"], 10)
        self.assertEqual(proposal["loss"]["interiorSamples"], 9)
        with self.assertRaisesRegex(ValueError, "source row changed"):
            encode(raw[:-1] + [1])
        with self.assertRaisesRegex(ValueError, "two native vertices"):
            encode(raw + [10, 20, 0])


if __name__ == "__main__":
    unittest.main()
