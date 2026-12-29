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
        profile = fit_profile(rows, "osm:w2", terrain, max_grade=.08, spacing_m=10)
        self.assertLessEqual(profile.max_abs_grade, .0800001)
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
        profile = fit_profile(rows, "osm:w3", lambda x, z: 0.0, max_grade=.08, spacing_m=100)
        sidecars = build_profile_sidecars(rows, {"osm:w3": profile}, {("0_0", 0): tile["r"][0]})
        self.assertEqual(sidecars["0_0"]["n"][:3], [0, 0x9c63be5f, 2])
        self.assertEqual(sidecars, build_profile_sidecars(rows, {"osm:w3": profile}, {("0_0", 0): tile["r"][0]}))
        self.assertTrue(sidecars["0_0"]["proposal"])


if __name__ == "__main__":
    unittest.main()
