"""8815 spatial diagnostics and safe pilot bounds, using only the standard library."""
from collections import Counter, defaultdict
from copy import deepcopy
import json
from math import hypot
import os
from pathlib import Path
import struct
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

if __package__:
    from . import void_diagnosis as void, region_profiles as regions
else:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from genesis import void_diagnosis as void, region_profiles as regions


def owner(buildings=1, issues=()):
    return dict(indexedBuildings=buildings, segments=1, issues=list(issues),
                clipPairs=0, centerlinePairs=0, hlod=0)


def unit_box(x, z, side):
    return [(x, z), (x+side,z), (x+side,z+side), (x,z+side)]


def source_row(x=5000, z=5000, gap_dm=27):
    # 6 m wide road centred at z, building immediately to its south.
    tile = dict(ix=-6, iz=-4,
                r=[[5,60,0,x,z,0,x+1300,z,0]],
                b=[[0,90,0,0] + [v for p in unit_box(x+10,z+30+gap_dm,60) for v in p]])
    return tile, dict(ri=['osm:test'], rp=[0,5,2,32,0,0,0,1,0])


class Projection(unittest.TestCase):
    def test_verified_frame(self):
        index = dict(origin=dict(zip(('lon','lat'), void.ingest.ORIGIN)),
                     revision=void.REV, tileSize=1000,
                     tiles=[list(map(int,k.split('_')))+[2,0] for k in void.PILOTS])
        self.assertEqual(set(void.validate(index)), set(void.PILOTS))
        for change in (dict(revision='legacy'),dict(tileSize=256),
                       dict(origin=dict(lon=108.385,lat=22.81135)),
                       dict(tiles=2*index['tiles']), dict(tiles=index['tiles'][1:])):
            with self.subTest(change=change), self.assertRaises(ValueError):
                void.validate(dict(index,**change))

    def test_negative_index_and_greatest_extent(self):
        self.assertEqual(void.cell_key(-1,-10), '-1_-1')
        self.assertEqual(void.cell_key(-11,0), '-2_0')
        self.assertEqual(void.ingest.tile(-.1,999.99), '-1_0')
        self.assertEqual(void.ingest.tile(-1000,1000), '-1_1')
        self.assertEqual(void.cell_center(-81,-45), (-8050,-4450))
        for row in [(-8050,-4450),(-11650,-950),(-4250,-2850)]:
            world = void.ingest.wgs(*void.ingest.lonlat(*row))
            self.assertLess(hypot(row[0]-world[0],row[1]-world[1]), .00001)

    def test_mollweide_controls(self):
        # Independent pyproj 3.7.2, EPSG:4326 to ESRI:54009 (always_xy).
        for ll, expected in ((void.ingest.ORIGIN,160553), ((110.3150298,20.0693685),117262),
                             ((110.2806085,20.0379275),151442), ((110.3513633,20.0549955),132603)):
            self.assertEqual(void.ghs_cell(*ll), expected)
        with self.assertRaises(ValueError):
            void.ghs_cell(110,21.5)


class SpatialEvidence(unittest.TestCase):
    def test_clip_polygon_holes_and_seams(self):
        p = [unit_box(-150,-150,300), unit_box(-30,-30,60)]
        cells = dict(void.portions(p))
        self.assertAlmostEqual(sum(cells.values()), 300**2-60**2)
        self.assertAlmostEqual(cells[-1,-1], 10000-900)
        self.assertAlmostEqual(cells[0,0], 10000-900)
        self.assertEqual(dict(void.portions([unit_box(-100,0,100)])),{(-1,0):10000})
        self.assertAlmostEqual(sum(v for _,v in void.portions(
            [[(-100,50),(0,-50),(100,50),(0,150)]])), 20000)

    def test_cross_tile_road(self):
        s = regions.Road('-1_0', 3, 'way', (-100.,-100.), (100.,100.), 5, 6, 2, 0, 0, False)
        grid = defaultdict(Counter)
        void.road_coverage(grid, s)
        self.assertEqual(set(grid), {(-1,-1),(0,0)})
        self.assertAlmostEqual(sum(c['roadM'] for c in grid.values()), hypot(200,200))
        roads = regions.RoadGrid()
        roads.extend([s, s._replace(elevated=True), s._replace(template=7)])
        values = list(roads.distances(unit_box(2,2,10)))
        self.assertEqual(values,[(s,0.)])

    def test_road_residuals_require_matched_way(self):
        line = regions.Road('-1_0', 0, 'osm:w42', (-100.,10.), (0.,10.), 5, 6, 2, 0, 0, False)
        controls = {'osm:w42':[(-100,10),(-40,10),(10,10)],
                    'osm:w43':[(-100,12),(0,12)]}
        values,missed = void.alignment([line,line._replace(way='osm:w11'),
                                      line._replace(way='osm:w43')], controls)
        self.assertEqual(values, [0,0,2,2])
        self.assertEqual(void.residuals(values, missed),
                         dict(unmatchedSegments=1,endpoints=4,over1m=2,p50M=0,p95M=2,p100M=2))

    def test_distance(self):
        box = unit_box(-100,0,100)
        for a,b,d in [((-200,50),(50,50),0),((-90,50),(-50,50),0),
                      ((-90,105),(-50,105),5),((0,0),(0,0),0),((3,-4),(3,-4),5)]:
            self.assertAlmostEqual(regions.ring_distance(box,a,b), d)

    def test_primary_labels(self):
        for key, kind, grade in [
                ('native','footprint','C'), ('osmBuilding','osm_conflict','B'),
                ('model','model_conflict','C'), ('parkSport','open_space','B'),
                ('aviation','transport','B'), ('roadAreaProxy','transport','D'),
                ('wetland','wetland','B'), ('tidal','wetland','B'), ('osmWater','water','B'),
                ('works','works','B'), ('cultivation','cultivation','B'),
                ('nativeGreen','vegetation','C'), ('treePx','vegetation','C'),
                ('barePx','bare','C'), ('builtPx','built_signal','C')]:
            self.assertEqual(void.classify(Counter({key:100 if key.endswith('Px') else 5000}),100),
                             (kind,grade))
        self.assertEqual(void.classify(Counter(builtPx=70, waterPx=80),150), ('water','C'))
        self.assertEqual(void.classify(Counter(builtPx=50),50), ('edge','unknown'))
        self.assertEqual(void.classify(Counter(native=100),100,True), ('source_error','unknown'))
        self.assertEqual(void.classify(Counter(),None), ('uncertain','unknown'))
        self.assertEqual(void.land_class({'place':'square'}), 'parkSport')
        self.assertEqual(void.land_class({'wetland':'tidalflat'}), 'tidal')

    def test_priority_and_cross_border_cluster(self):
        rows = {'-1_0':owner(), '0_0':owner(), '1_0':owner(0), '1_1':owner(0,['bad bytes'])}
        grid = defaultdict(Counter)
        for x,z in [(-2,0),(-1,0),(0,0),(1,0),(10,0),(10,10),(22,15)]:
            grid[x,z].update({'美兰':100,'builtPx':41})
        grid[-2,0]['ghs2020']=1300
        grid[10,0]['native']=20
        screen,statuses,clusters = void.aggregate(grid,rows,True)
        self.assertEqual([g['cells'] for g in clusters], [4,1])
        self.assertEqual(rows['-1_0']['priority'], 'P1')
        self.assertEqual(rows['0_0']['priority'], 'P1')
        self.assertEqual(rows['1_1']['priority'], 'P0')
        self.assertEqual(rows['1_0']['priority'], 'P3')
        self.assertEqual(screen['flags']['spilloverFootprintInEmptyOwner'],1)
        self.assertEqual(screen['flags']['outsideOwnerIndexReview'],1)
        self.assertEqual(screen['flags']['reviewGhsMissing'],4)
        self.assertEqual(screen['flags']['reviewWithGhsZero'],0)
        self.assertEqual(statuses[10,10], ('source_error','unknown'))
        self.assertEqual(list(void.groups({(-1,-1),(0,0)})), [[(-1,-1)],[(0,0)]])

    def test_empty_osm_shard_is_not_a_missing_file(self):
        rel = 'building-parts/osm/xiuying.geojson.gz'
        release = {rel:dict(sha256='sha',features=252)}
        intake = dict(shards={rel:252})
        self.assertEqual(list(void.manifest_shards('building-parts', release, intake)),
                         [(rel,'sha',252)])
        for rows,counts in (({},intake),(release,dict(shards={})),(release,dict(shards={rel:250}))):
            with self.assertRaises(ValueError):
                list(void.manifest_shards('building-parts', rows, counts))

    def test_hlod_corruption_and_style_binding(self):
        meta = dict(revision=void.REV,tileSize=1000,totalBoxes=1,
                    tiles=[dict(key='-6_-4',ix=-6,iz=-4,count=1,kind=0,faces=30)])
        def raw(m):
            payload=json.dumps(m).encode()
            return b'HLD2'+struct.pack('<I',len(payload))+payload+b'\0'*(-len(payload)%4+20)
        owners = {'-6_-4':5}
        self.assertEqual(void.far_counts(raw(meta),owners), {'-6_-4':1})
        for bad in [b'bad!',raw(meta)[:-1],raw(dict(meta, totalBoxes=2)),raw(dict(meta,revision='wrong'))]:
            with self.assertRaises(ValueError):
                void.far_counts(bad,owners)
        blank = dict(v=2,tile='811c9dc5',b=[])
        void.validate_styles([],blank)
        with self.assertRaises(ValueError):
            void.validate_styles([[0,10]],blank)

    def test_output_isolation(self):
        with self.assertRaises(ValueError):
            void.external(void.HERE/'invalid-export.svg')


class DesignBounds(unittest.TestCase):
    def test_segment_local_and_nonmutating(self):
        tile,streets = source_row()
        before = deepcopy((tile,streets))
        result = regions.suggestions(tile,streets,dict(max_walk_m=2.8))
        self.assertEqual(result['row_caps_dm'], {'0':24})
        self.assertEqual(result['max_walk_m'],2.8)
        self.assertEqual(before,(tile,streets))
        self.assertEqual(result['evidence'],'D')

    def test_no_adjustment_when_unsupported(self):
        def unchanged(tile,streets):
            self.assertEqual(regions.suggestions(tile,streets,dict(max_walk_m=3.0))['row_caps_dm'],{})
        for case in [dict(x=140),dict(gap_dm=16),dict(gap_dm=34)]:
            unchanged(*source_row(**case))
        for idx,value in [(2,2),(5,4),(8,3)]:
            tile,streets=source_row()
            tile['r'][0][idx]=value
            unchanged(tile,streets)
        for index,value in [(3,22),(4,18)]:
            tile,streets=source_row()
            streets['rp'][index]=value
            unchanged(tile,streets)

    def test_native_row_alignment(self):
        tile,streets=source_row()
        streets['rp'][0]=1
        with self.assertRaises(ValueError):
            list(regions.roads(tile, streets))
        with self.assertRaises(ValueError):
            list(regions.roads(tile, {'ri':[],'rp':[]}))


class Production(unittest.TestCase):
    def test_published_aggregate(self):
        report=json.loads((void.HERE/'void-diagnosis.json').read_bytes())
        self.assertEqual(report['schema'],'hainan.reality.void.v2')
        self.assertEqual(report['revision'],void.REV)
        self.assertEqual(report['native']['issueOwners'],{})
        self.assertEqual(report['native']['tileCount'],2394)
        self.assertEqual(report['native']['totals']['indexedBuildings'],222583)
        self.assertEqual(report['native']['totals']['hlod'],48070)
        self.assertEqual(report['native']['roadAlignment'],
                         dict(endpoints=184388,unmatchedSegments=0,over1m=0,
                              p50M=.0499,p95M=.1121,p100M=.6596))
        self.assertNotIn('tiles',report)
        screen=report['screen']
        self.assertEqual(sum(screen['counts'].values()),screen['cellCount'])
        self.assertEqual(sum(screen['sourceGrades'].values()),screen['cellCount'])
        self.assertEqual(sum(sum(d.values()) for d in screen['districtCellCounts'].values()),screen['cellCount'])
        self.assertEqual(sum(screen['priorityByIndexedOwner'].values()),2394)
        self.assertEqual(sum(screen['counts'][k] for k in void.REVIEW),3032)
        self.assertEqual(len(screen['partChecks']),2)
        self.assertEqual(sum(len(q['candidateParts']) for q in screen['partChecks']),14)
        self.assertEqual(len(set(tuple(p) for q in screen['modelChecks'] for p in q['cells'])),10)
        self.assertEqual(report['pilots']['haidian']['advisory']['row_caps_dm'],{'111':24,'230':23})

    @unittest.skipUnless(os.environ.get('VOID_VERIFY')=='1','provide pinned 8815 and Atlas for replay')
    def test_full_replay(self):
        preview = Path(os.environ['HAIKOU_8815_HOME']).expanduser()
        atlas = Path(os.environ['GENESIS_ATLAS']).expanduser()
        result,rows,statuses,clusters,_,_=void.audit(preview, atlas)
        with tempfile.TemporaryDirectory() as folder:
            actual=Path(folder)/'audit.json'
            void.ingest.dump(actual,result)
            self.assertEqual(actual.read_bytes(),(void.HERE/'void-diagnosis.json').read_bytes())
        self.assertEqual(len(clusters),result['screen']['reviewClusters'])
        self.assertEqual(sum(r['cells'] for r in clusters),3032)
        svg=void.map_svg(result,rows,statuses)
        root=ET.fromstring(svg)
        self.assertTrue(root.tag.endswith('svg'))
        self.assertNotIn('<image',svg)
        self.assertNotIn('<script',svg)
        self.assertNotIn('/Users/',svg)


if __name__=='__main__':
    unittest.main()
