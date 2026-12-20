import json
from pathlib import Path
import os
import subprocess
import unittest
from unittest.mock import patch
from .road_surface import mount,once


class RoadSurfaceTests(unittest.TestCase):
    def test_unmodified_default(self):
        with patch.dict(os.environ,GENESIS_ROAD_SURFACE='0'):
            r={'worker':b'original'}
            self.assertIs(mount(None,r),r)

    def test_reject_other_mode_and_abi(self):
        with patch.dict(os.environ,GENESIS_ROAD_SURFACE='all'):
            with self.assertRaises(ValueError):
                mount(None,{})
        for raw in (b'zero',b'XX'):
            with self.assertRaises(ValueError):
                once(raw,b'X',b'changed')

    def test_shared_field_and_separation(self):
        rows=dict(roads=[['0_0',0,0,100,200,100,3,2,[[0,12,0],[200,12,0]]]],
                  masks=[['0_0',1,60,40,60,160,4,1]])
        src=Path(__file__).with_name('road_surface.js').read_text()
        # The runtime bounding rectangle uses negative X owners.
        src=src.replace('/*PILOT_ROWS*/null',json.dumps(rows)).replace('x< -8000||x>=-3000','x< -1||x>=1000')
        subprocess.run(['node','-'],input=src+"""
const assert=require('node:assert/strict')
class Terrain {isFullElevation=true; heightAt(){return 10}}
hoRoad.bind(Terrain)
const t=new Terrain, h=t.heightAt(100,100)
assert(h>10 && h<=10.55)
assert.equal(t.heightAt(100,80),10)
assert.equal(t.heightAt(0,100),10)
assert.equal(t.heightAt(60,100),10)
assert(!hoRoad.excludes(60,100))
assert(hoRoad.excludes(100,104))
assert.equal(t.hoCarriageway(100,100,h+.45,()=>.33,20,20),null)
assert.equal(t.hoCarriageway(100,100,h+.45,()=>.33,null,h),h+.33)
assert.equal(t.hoCarriageway(100,120,h,()=>.33,null,h),null)
""",text=True,check=True)
