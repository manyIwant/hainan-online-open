"""Regression tests for the Genesis spatial constraint engine."""
import unittest

try:
    from .spatial import (Feature, SpatialWorld, placement_conflicts, repair, repair_tile_trees,
                          scan, tile_world)
except ImportError:
    from spatial import (Feature, SpatialWorld, placement_conflicts, repair, repair_tile_trees,
                         scan, tile_world)


class SpatialConstraints(unittest.TestCase):
    def test_tree_trunk_and_crown_are_distinct(self):
        building = Feature("b", "building", ((0, 0), (10, 0), (10, 10), (0, 10)))
        shallow = Feature("t1", "tree", ((12, 5),), trunk_radius=.25, crown_radius=2.5,
                          generated=True)
        deep = Feature("t2", "tree", ((10.2, 5),), trunk_radius=.25, crown_radius=2.5,
                       generated=True)
        first = scan(SpatialWorld((building, shallow)))
        self.assertEqual(first[0].reason, "tree_crown_overlap")
        self.assertEqual(first[0].severity, "warning")
        second = scan(SpatialWorld((building, deep)))
        self.assertEqual(second[0].reason, "tree_trunk_occupancy")
        self.assertEqual(second[0].severity, "error")

    def test_road_and_water_reject_objects(self):
        road = Feature("r", "road", ((-10, 0), (10, 0)), width=6)
        tree = Feature("t", "tree", ((0, 2),), trunk_radius=.3, generated=True)
        water = Feature("w", "water", ((20, -5), (30, -5), (30, 5), (20, 5)))
        house = Feature("h", "building", ((19, -1), (21, -1), (21, 1), (19, 1)))
        reasons = {c.reason for c in scan(SpatialWorld((road, tree, water, house)))}
        self.assertIn("tree_trunk_occupancy", reasons)
        self.assertIn("water_occupancy", reasons)

    def test_wide_road_corridor_reaches_adjacent_building(self):
        road = Feature("r", "road", ((-10, -2.5), (10, -2.5)), width=6)
        building = Feature("b", "building", ((-4, 0), (4, 0), (4, 8), (-4, 8)))
        conflicts = scan(SpatialWorld((road, building)))
        self.assertEqual(len(conflicts), 1)
        self.assertEqual(conflicts[0].reason, "corridor_overlap")

    def test_disjoint_vertical_envelopes_do_not_conflict(self):
        building = Feature("b", "building", ((0, 0), (10, 0), (10, 10), (0, 10)),
                           z_min=0, z_max=3)
        elevated = Feature("f", "facility", ((-5, 5), (15, 5)), width=2,
                           z_min=5, z_max=6)
        self.assertFalse(scan(SpatialWorld((building, elevated))))

    def test_elevated_bridge_may_cross_water(self):
        water = Feature("w", "water", ((0, 0), (10, 0), (10, 10), (0, 10)))
        bridge = Feature("bridge", "bridge", ((-5, 5), (15, 5)), width=5, z_min=4, z_max=4,
                         allow_water=True)
        self.assertFalse(scan(SpatialWorld((water, bridge))))

    def test_repair_moves_generated_tree_and_preserves_native(self):
        building = Feature("b", "building", ((0, 0), (10, 0), (10, 10), (0, 10)))
        tree = Feature("t", "tree", ((5, 5),), trunk_radius=.25, crown_radius=2.5,
                       generated=True)
        repaired, proof = repair(SpatialWorld((building, tree)), max_shift_m=8)
        self.assertEqual({f.id for f in repaired.features}, {"b", "t"})
        self.assertEqual(repaired.features[0].id, "b")
        self.assertFalse([c for c in scan(repaired) if c.severity == "error"])
        self.assertEqual(proof["actions"][0]["action"], "shift")

    def test_repair_keeps_allowed_crown_edge_overlap(self):
        building = Feature("b", "building", ((0, 0), (10, 0), (10, 10), (0, 10)))
        tree = Feature("t", "tree", ((12, 5),), trunk_radius=.25, crown_radius=2.5,
                       generated=True)
        repaired, proof = repair(SpatialWorld((building, tree)), max_shift_m=8)
        self.assertFalse(proof["actions"])
        self.assertEqual(repaired.features[-1].center, (12.0, 5.0))
        self.assertEqual(proof["unresolved"][0]["severity"], "warning")

    def test_repair_reports_impossible_generated_tree_without_thinning(self):
        building = Feature("b", "building", ((0, 0), (10, 0), (10, 10), (0, 10)))
        water = Feature("w", "water", ((-20, -20), (30, -20), (30, 30), (-20, 30)))
        tree = Feature("t", "tree", ((5, 5),), generated=True)
        repaired, proof = repair(SpatialWorld((building, water, tree)), max_shift_m=0)
        self.assertEqual({f.id for f in repaired.features}, {"b", "w", "t"})
        self.assertEqual(proof["dropped"], [])
        self.assertEqual(proof["actions"], [dict(id='t',action='retain',reason='no_safe_position')])
        self.assertTrue(proof["unresolved"])

    def test_native_native_conflict_does_not_block_generated_repair(self):
        # Two source buildings overlap and remain in the report.  A generated
        # tree beside them still gets a deterministic safe placement.
        first = Feature("a", "building", ((0, 0), (10, 0), (10, 10), (0, 10)))
        second = Feature("b", "building", ((8, 0), (18, 0), (18, 10), (8, 10)))
        tree = Feature("t", "tree", ((5, 5),), generated=True)
        repaired, proof = repair(SpatialWorld((first, second, tree)), max_shift_m=8)
        self.assertEqual({f.id for f in repaired.features}, {"a", "b", "t"})
        self.assertEqual(proof["actions"][0]["action"], "shift")
        self.assertTrue(any(c["a"] == "a" and c["b"] == "b" for c in proof["unresolved"]))

    def test_terrain_raise_is_deterministic(self):
        tree = Feature("t", "tree", ((0, 0),), generated=True, ground_z=-2)
        repaired, proof = repair(SpatialWorld((tree,)), terrain=lambda x, z: 1.5)
        self.assertEqual(repaired.features[0].ground_z, 1.5)
        self.assertEqual(proof["actions"][0]["action"], "raise_to_terrain")

    def test_tile_adapter_uses_world_coordinates(self):
        tile = {"ix": -1, "iz": 2,
                "b": [[0, 40, 0, 0, 0, 0, 100, 0, 100, 100, 0, 100]],
                "r": [[5, 60, 0, 0, 400, 0, 1000, 400, 0]],
                "w": [], "t": [50, 50, 30]}
        world = tile_world(tile, generated_tree_indices=[0])
        tree = next(f for f in world.features if f.kind == "tree")
        self.assertEqual(tree.center, (-995.0, 2005.0))
        self.assertTrue(tree.generated)
        self.assertIn("tree_trunk_occupancy", {c.reason for c in placement_conflicts(
            world.with_features(tuple(f for f in world.features if f.id != tree.id)), tree)})

    def test_tile_repair_keeps_native_triples(self):
        tile = {"ix": -1, "iz": 2,
                "b": [[0, 40, 0, 0, 0, 0, 100, 0, 100, 100, 0, 100]],
                "r": [], "w": [], "t": [900, 900, 30, 50, 50, 30]}
        before = tile["t"][:3]
        proof = repair_tile_trees(tile, 1, max_shift_m=0)
        self.assertEqual(tile["t"][:3], before)
        self.assertEqual(tile["t"],before+[50,50,30])
        self.assertEqual(proof["droppedTrees"],0)
        self.assertEqual(proof["updatedTrees"],0)
        self.assertEqual(proof["unresolved"][0]["reason"],"tree_trunk_occupancy")

    def test_preserve_green_and_yard_planting(self):
        shape=((0,0),(10,0),(10,10),(0,10))
        world=SpatialWorld([Feature("t","tree",((1,1),),trunk_radius=.3),
                            Feature("garden","green",shape),Feature("yard","yard",shape)])
        self.assertFalse(scan(world))

    def test_dry_island_and_strict_water_inputs(self):
        tile=dict(ix=-1,iz=2,t=[50,50,80,21,50,80,10,50,80],w=[[
            [0,0,100,0,100,100,0,100],[20,20,20,80,80,80,80,20]]])
        conflicts=scan(tile_world(tile))
        self.assertEqual([c.a for c in conflicts],["-1_2:tree:1","-1_2:tree:2"])
        self.assertTrue(all(c.reason=="water_occupancy" for c in conflicts))
        for invalid in (dict(tile,w=[[]]),dict(tile,w=[[[0,0,1,1]]]),dict(tile,t=[1])):
            with self.assertRaises(ValueError):
                tile_world(invalid)

    def test_road_width_on_water_and_combined_clearance_at_grid_edge(self):
        road=Feature('road','road',((47,-2),(47,2)),width=4,clearance=1.1)
        water=Feature('water','water',((50,0),(53,0),(53,5),(50,5)))
        self.assertEqual(scan(SpatialWorld([road,water]))[0].reason,'water_occupancy')
        tree=Feature('tree','tree',((50.25,0),),trunk_radius=.2,generated=True)
        self.assertEqual(scan(SpatialWorld([road,tree]))[0].reason,'tree_trunk_occupancy')

    def test_canopy_does_not_hit_a_lower_roof_beneath_it(self):
        tree=Feature('tree','tree',((1,5),),trunk_radius=.3,root_radius=.6,
                     crown_radius=4,z_min=0,z_max=10,crown_base=6)
        low=Feature('low','building',((2,0),(20,0),(20,10),(2,10)),z_max=3)
        self.assertFalse(scan(SpatialWorld([tree,low])))
        root=Feature('shrub','tree',((1.8,5),),trunk_radius=.1,root_radius=.4)
        self.assertEqual(scan(SpatialWorld([tree,root]))[0].reason,'tree_root_spacing')

    def test_quantised_clearance_and_no_transfer_across_negative_seam(self):
        tile=dict(ix=-1,iz=0,b=[[0,120,0,0,9980,0,10020,0,10020,100,9980,100]],t=[9999,50,75])
        proof=repair_tile_trees(tile,0,max_shift_m=4)
        self.assertEqual(proof['updatedTrees'],1)
        self.assertLess(tile['t'][0],10000)
        self.assertTrue(all(type(v)==int for v in tile['t']))
        self.assertFalse([c for c in scan(tile_world(tile)) if c.severity=='error'])

    def test_zero_radius_and_malformed_geometry(self):
        f=Feature('lamp','lamp',((1,0),),width=.3,generated=True)
        edge=Feature('edge','building',((0,0),(1,0),(1,1),(0,1)))
        after,proof=repair(SpatialWorld([edge,f]),max_shift_m=0)
        self.assertIn(f,after.features)
        self.assertEqual(proof['actions'][0]['action'],'retain')
        with self.assertRaises(ValueError):
            Feature('x','tree',((float('nan'),0),))
        with self.assertRaises(ValueError):
            Feature('x','building',((0,0),(1,1),(0,0)))

    def test_rail_support_includes_endpoints(self):
        rail=Feature('rail','rail',((0,0),(10,0)),ground_z=0,z_max=1.2,generated=True)
        world=SpatialWorld([rail])
        after,proof=repair(world,terrain=lambda x,z:x*.1)
        self.assertEqual(after.features[0].ground_z,1)
        self.assertEqual(proof['actions'][0]['action'],'raise_to_terrain')
        self.assertFalse(scan(after,lambda x,z:x*.1))



if __name__ == "__main__":
    unittest.main()
