"""Exchange regression checks. Supply HAIKOU_BUILD and GENESIS_OUTPUT for real data."""
import gzip
import json
import math
import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    import cognition as c
except ModuleNotFoundError as exc:
    if exc.name not in {'pyproj','shapely'}:
        raise
    c = None

BUILD = os.getenv('HAIKOU_BUILD')
COMPILED = os.getenv('GENESIS_OUTPUT')
SCHEMA = os.getenv('COGNITION_SCHEMA')


@unittest.skipUnless(c, 'Install pyproj and shapely for the optional exchange')
class Unit(unittest.TestCase):
    def test_crs_and_owner(self):
        for x,z in ((-500.5,-4.1),(-5999.8,-3121.1),(-1000.03,18.1)):
            e,n = c.utm(x,z)
            self.assertGreater(e,400000)
            self.assertLess(n,2300000)
            self.assertLess(math.dist(c.native(e,n),(x,z)),1e-6)
            self.assertEqual(c.tile(*c.native(e,n)), c.tile(x,z))
        self.assertRaises(ValueError,c.native,110.33,20.05)
        bounds=c.pilot_boxes(['-4_3'])
        # A fence whose endpoints are both outside the tile can cross it.
        self.assertEqual(c.access_owners(dict(type='LineString',coordinates=[
            c.utm(-4020,3500),c.utm(-2980,3500)]),bounds),['-4_3'])

    def test_provenance_and_node_conflict(self):
        self.assertEqual(c.evidence('source','E3')['status'],'estimate')
        self.assertEqual(c.evidence('source','E4')['grade'],'B')
        self.assertEqual(c.evidence('source','E0')['status'],'design')
        self.assertRaises(ValueError,c.project,Path(),Path(),['-1_7'])
        e=dict(id='test',properties={})
        a,b=c.utm(-3650,3200),c.utm(-3652,3201)
        row=dict(id='test',source=c.OSM,geom=dict(type='LineString',coordinates=[a,b]),
                 raw=dict(nodes=[1,2]))
        nodes={}
        list(c.topology(e,row,nodes,[]))
        row['geom']['coordinates']=[b,a]
        self.assertRaises(ValueError,list,c.topology(e,row,nodes,[]))

    def test_corrupt_chunk(self):
        with tempfile.TemporaryDirectory() as tmp:
            region=Path(tmp)
            p=region/'objects/ff'/('f'*32+'.json.gz')
            p.parent.mkdir(parents=True)
            p.write_bytes(gzip.compress(b'{}'))
            self.assertRaises(ValueError,c.obj,region,'f'*32)


@unittest.skipUnless(BUILD and COMPILED and c,'Supply build, compiled and optional GIS tools')
class Pilots(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base,cls.data=Path(BUILD),Path(COMPILED)
        cls.world,cls.totals=c.project(cls.base,cls.data,c.OWNERS.values())

    def test_full_inputs_and_local_subset(self):
        self.assertEqual(self.totals['entities'],dict(road=190,road_node=4114,building=865,barrier=4))
        self.assertEqual(self.totals['wayAdjacencies'],4217)
        self.assertEqual(self.totals['rows']['b'],865)
        self.assertEqual(self.totals['rows']['r'],649)
        self.assertEqual(self.totals['entrancesInPilots'],0)
        self.assertEqual(self.totals['gatesInPilots'],0)
        self.assertEqual(self.totals['roadNodesInPilots'],1541)
        again,_=c.project(self.base,self.data,reversed(tuple(c.OWNERS.values())))
        self.assertEqual(c.digest(again),c.digest(self.world))
        subset,totals=c.project(self.base,self.data,['-4_3'])
        self.assertEqual(totals['rows']['b'],535)
        self.assertEqual(totals['rows']['r'],59)
        self.assertNotEqual(subset['bindingId'],self.world['bindingId'])
        full_ids={e['id'] for e in self.world['entities']}
        self.assertTrue(all(e['id'] in full_ids for e in subset['entities']))

    def test_entrance_not_promoted_to_public_route(self):
        sources,heads=c.sources_and_index(self.base/'packs')
        example=next(row for row in c.rows(self.base/'packs',heads,set())
                     if c.access_kind(row)=='entrance')
        self.assertIn(example['source'],sources)
        entity=c.base_entity(example,'entrance',{})
        self.assertIn('passability',entity['properties']['unknown'])
        self.assertIn('rainShelter',entity['properties']['unknown'])
        self.assertNotIn(entity['id'],{e['id'] for e in self.world['entities']})

    def test_corrupt_compiled_sidecar(self):
        with tempfile.TemporaryDirectory() as tmp:
            target=Path(tmp)/'copy'
            shutil.copytree(self.data,target)
            p=target/'city/streets/-4_3.json'
            p.write_bytes(p.read_bytes()+b' ')
            with self.assertRaisesRegex(ValueError,'compiled asset changed'):
                c.bindings(self.base,target,['-4_3'])

    @unittest.skipUnless(SCHEMA,'Supply external Cognition JSON Schema to validate')
    def test_external_schema(self):
        from jsonschema import Draft202012Validator
        schema=json.loads(Path(SCHEMA).read_bytes())
        Draft202012Validator.check_schema(schema)
        Draft202012Validator(schema).validate(self.world)


if __name__=='__main__':
    unittest.main()
