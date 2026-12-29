"""Offline native A/B test. No image, source script or city data is exported."""
import argparse
import base64
import gzip
import hashlib
import json
from pathlib import Path
import os
import subprocess
import sys
import types
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT/'8815'), str(ROOT)]

import mount_material
import mount_water
from launch_icons import reviewed_bundle
from genesis import topology
from genesis.mount import build

DEV_DELTA = '1a940dc51faf0bebc4bf2d23d5b1e11ff211bba14b59ebc693250fcb7e03799a'


def native_inputs(preview):
    # Same trusted loader and archive as bootstrap. Only read the files needed.
    path = preview/'tools-v2/Mac-8815-Preview/dev_delta.py'
    source = path.read_bytes()
    if hashlib.sha256(source).hexdigest() != DEV_DELTA:
        raise ValueError('unrecognised preview loader')
    d = sys.modules['dev_delta'] = types.ModuleType('dev_delta')
    d.__file__ = str(path)
    exec(compile(source, str(path), 'exec'), d.__dict__)
    profile = d.target_from_signed(preview/'signed-8814')
    package = preview/'CONVERGENCE-III-8815-dev-router.private.zip'
    with d.checked_overlay(package, mount_water.PARENT, profile, d.TRUST) as overlay:
        view = d.View(preview/'8814-verified-for-preview', profile, overlay)
        bundle, _, _ = reviewed_bundle(ROOT/'8815/bundle')
        water = bundle['runtime/water-sidecar.json']
        native, _ = mount_water.build_mount(view, mount_water.PARENT, water.file.read_bytes(),
                                            water.sha256)
        asphalt = bundle['runtime/material-binding.json']
        native, _ = mount_material.build_material_routes(
            view, mount_water.PARENT, native, asphalt.file.read_bytes(), asphalt.sha256,
            lambda name: bundle['runtime/'+name].file.read_bytes())
        with patch.dict(os.environ, GENESIS_TOPOLOGY='0'):
            off, _ = build(view, native)
        with patch.dict(os.environ, GENESIS_TOPOLOGY='1'):
            on, _ = build(view, native)
            for invalid, keys in [({topology.WORKER: (b'changed', '')}, topology.PILOTS),
                                  (off, ('-4_0',)), (off, ()), (off, ('-4_3', '-4_3'))]:
                try:
                    topology.mount(view, invalid, keys)
                except ValueError:
                    continue
                raise AssertionError('invalid native scope was accepted')
        with patch.dict(os.environ, GENESIS_TOPOLOGY='2'):
            joined, _ = build(view, native)
        with patch.dict(os.environ, GENESIS_TOPOLOGY='invalid'):
            try:
                topology.mount(view, native, topology.PILOTS)
            except ValueError:
                pass
            else:
                raise AssertionError('accepted an unknown mode')
        proof = json.loads(on[topology.REPORT][0])
        join_proof = json.loads(joined[topology.REPORT][0])
        if (native[topology.WORKER] != off[topology.WORKER] or
                {k for k in set(on) | set(off) if on.get(k) != off.get(k)}
                != {topology.WORKER, topology.REPORT} or
                {k for k in set(joined) | set(on) if joined.get(k) != on.get(k)}
                != {topology.WORKER, topology.REPORT} or
                proof['owners'] != sorted(topology.PILOTS) or join_proof['mode']!=2):
            raise AssertionError('topology changed non-worker routes or rollback failed')
        delivery = on['/'+mount_water.ASSET_SCRIPT][0]
        assets = json.loads(mount_water.split_script(delivery)[0])

        def get(rel):
            h, size = assets[rel]
            url = f'/assets/public/{h}/{rel}'
            data = (on[url][0] if url in on else
                    mount_water.read_identity(view, 'game'+url, size, h))
            if mount_water.sha(data) != h or len(data) != size:
                raise ValueError('asset mismatch '+rel)
            raw = gzip.decompress(data) if data.startswith(b'\x1f\x8b') else data
            if rel == 'city/terrain.bin.gz':
                return base64.b64encode(raw).decode()
            return json.loads(raw)

        tiles = []
        for k in sorted(topology.PILOTS) + ['-4_0']:
            tile, street, style = (get(f'city/tiles/{k}.bin.gz'), get(f'city/streets/{k}.json'),
                                   get(f'city/styles/{k}.bin.gz'))
            life = (get(f'city/life/{k}.bin.gz')['plans'] if k in topology.PILOTS else [])
            tiles.append([tile, street, style, life])
        return dict(baseline=off[topology.WORKER][0].decode(),
                    candidate=on[topology.WORKER][0].decode(), delivery=delivery.decode(),
                    joined=joined[topology.WORKER][0].decode(), join_proof=join_proof,
                    owners=proof['owners'], meta=get('city/terrain-meta.bin.gz'),
                    terrain=get('city/terrain.bin.gz'), tiles=tiles, proof=proof)


# A read-only observation is inserted around the two box writer call sites.
# Unlike the rendered geometry, streetRails is collision metadata. Include both
# the original wire values and all ground/mark plan coordinates in the digest.
RUN = r"""
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import assert from 'node:assert/strict';
const input=JSON.parse(readFileSync(0,'utf8'));
const asUrl=text=>'data:text/javascript;base64,'+Buffer.from(text).toString('base64');
globalThis.hoDelivery=await import(asUrl(input.delivery));
const hash=value=>createHash('sha256').update(value).digest('hex');
const objHash=value=>hash(JSON.stringify(value,(_,v)=>ArrayBuffer.isView(v)?hash(v):v));
globalThis.self={postMessage(){}};
const observers=[];
function observe(mesh,first,a,b,base,id){
  const p=mesh.pos;
  assert.ok([240,300].includes(p.length-first),'native rail box layout changed');
  // First box is the top beam. Average both sides at each end on its top edge.

  const topA=(p[first+10]+p[first+31])/2;
  const topB=(p[first+7]+p[first+19])/2;
  observers.push({a,b,base,topA,topB,id});
}
globalThis.hoObserve=observe;
async function load(text,join=false) {
  text=text.replace('import{collisionDelivery as jc,publicAssets as Ir}from"./delivery-index-a4d5994c55cc8c8a117e94e3.js";',
                    'const {collisionDelivery:jc,publicAssets:Ir}=globalThis.hoDelivery;')
     .replaceAll('g.push([_e[0],_e[2],Qe[0],Qe[2],Ne])','hoObserve(l,hoBegin,_e,Qe,Ne,o),$&')
     .replaceAll('g.push([_e[0],_e[2],Qe[0],Qe[2],De])','hoObserve(l,hoBegin,_e,Qe,De,o),$&')
     .replace(/const (Ne|De)=\(_e\[1\]\+Qe\[1\]\)\/2-ac\*c,/g,'const hoBegin=l.pos.length;$&');
  const extra=join?',hoRailJoins,hoSameLane':'';
  return import(asUrl(text+'\nexport {D4,aAe,sv,Xle'+extra+'};'));
}
const baseline=await load(input.baseline), candidate=await load(input.candidate);
const joined=await load(input.joined,true);

// Reject a branch, profile change, elevated link, closed gate or bus stop.
// The isolated rule test supplements actual worker outputs below.
function checkExclusions(){
 const row=(id,ax,az,bx,bz)=>({id,row:id,pts:[[ax,az,0],[bx,bz,0]],width:6.8,flags:2,
   code:3,prof:{rail:true,bike:2.5,walk:4.6,lanes:2,median:3,template:3,medianSide:-1}});
 const fixture=[row(0,-5500,-3700,-5500,-3600),row(1,-5500,-3600,-5500,-3500)];
 const make=(roads,ri=['osm:w1','osm:w1'],gates=[],stops=[],ix=-6)=>
   joined.hoRailJoins(roads,{ix,iz:-4,r:roads},{ri},gates,stops);
 const matched=make(fixture);
 assert.equal(matched.size,2); assert.deepEqual(matched.get(0).end,{px:-5503.65,pz:-3600,reach:3.65,id:1});
 assert.ok(joined.hoSameLane(matched.get(0),1,-5503.65,-3600));
 assert.ok(!joined.hoSameLane(matched.get(0),2,-5503.65,-3600));
 assert.ok(!joined.hoSameLane(matched.get(0),1,-5503.65,-3596));
 const none=v=>assert.ok(!v?.size);
 none(make(fixture,['osm:w1','osm:w2']));
 none(make(fixture,['unnamed','unnamed']));
 none(make(fixture,undefined,[{x:-5504,z:-3603,w:5}]));
 none(make(fixture,undefined,[],[{x:-5497,z:-3593}]));
 none(make(fixture,undefined,[],[],-7));
 for(const branch of [row(2,-5500,-3600,-5520,-3600),row(2,-5510,-3603,-5480,-3603)])
   none(make([...fixture,branch],['osm:w1','osm:w1','osm:w2']));
 for(const mutate of [
   r=>r.pts.reverse(),r=>r.pts[0][2]=1,r=>r.pts[1][2]=.1,r=>r.pts[1][1]=-2980,
   r=>r.pts[1][0]=-5430,r=>r.width=7,r=>r.flags=3,r=>r.flags=0,r=>r.prof.bike=2,
   r=>r.prof.medianSide=1,r=>r.prof.lanes=3,r=>r.prof.rail=false,r=>r.prof.walk=2,
   r=>r.travel={},r=>r.pts[1][1]=-3592]){
   const pair=structuredClone(fixture);mutate(pair[1]);none(make(pair));
 }
}
checkExclusions();

function additional(previous,current){
 const counts=new Map();
 for(const k of previous)counts.set(k,1+(counts.get(k)||0));
 const added=[];
 for(const k of current){
   if(counts.has(k)){
     if(counts.get(k)===1)counts.delete(k);else counts.set(k,counts.get(k)-1);
   }else added.push(k);
 }
 assert.equal(counts.size,0,'existing native record missing');
 return added;
}
function checkJoins(previous,current,f){
  const [tile,street]=f;
  const expect={'-4_3':4,'-6_-4':9,'-8_-3':1}[current.owner];
  const {spans,markers}=current;
  const added=additional(previous.spans,spans);
  assert.equal(added.length,expect*2,'unexpected number of additions');
  assert.equal(previous.context,current.context,'changed non-rail features');
  const newBoxes=additional(previous.boxes,current.boxes);
  assert.equal(newBoxes.length,added.length);
  const cap=new Map();
  for(const wire of added){
    const [x,z,bx,bz,y]=JSON.parse(wire);
    const {id,which}=markers.get(wire);
    assert.ok(which==='a'||which==='b');
    const row=tile.r[id], [code,width,flags,ax,az,h,ex,ez,h2]=row;
    assert.equal(code,3);assert.equal(flags & 3,2);assert.equal(h,0);assert.equal(h2,0);
    const len=Math.hypot(bx-x,bz-z);
    assert.ok(len>.3 && len<2.75);
    const rx=-(bz-z)/len*.06,rz=(bx-x)/len*.06;
    const ring=[[x-rx,z-rz],[bx-rx,bz-rz],[bx+rx,bz+rz],[x+rx,z+rz]];
    // Every added collision must have the original native footprint and
    // remain entirely outside the motor lane, even at mitered endpoints.
    for(const [xx,zz] of ring){
      const side=((zz-tile.iz*1000-az/10)*(ex-ax)-(xx-tile.ix*1000-ax/10)*(ez-az))/Math.hypot(ex-ax,ez-az);
      assert.ok(side>=width/20+.18 && side<width/20+.32,'rail intrudes on road');
    }
    const match=newBoxes.findIndex(k=>{
      const b=JSON.parse(k);
      return Math.abs(b.height-y)<1e-8 && Math.abs(b.base-y+1.25)<1e-8 && JSON.stringify(b.ring)===JSON.stringify(ring);
    });
    assert.notEqual(match,-1);newBoxes.splice(match,1);
    const seam=which==='a'?[x,z]:[bx,bz],adjacent=which==='a'?[bx,bz]:[x,z];
    const key=JSON.stringify(seam);
    if(!cap.has(key))cap.set(key,[]);
    cap.get(key).push({way:street.ri[id],id,which,adjacent});
  }
  assert.equal(cap.size,expect);
  const pairs=[];
  for(const ends of cap.values()){
    assert.equal(ends.length,2,'one-sided repair');
    assert.equal(ends[0].way,ends[1].way);
    assert.notEqual(ends[0].which,ends[1].which);
    for(const {adjacent:[x,z]} of ends){
       // Original double-precision subdivisions may differ by one ulp (1e-12 m).
       assert.ok(previous.nodes.some(([a,b])=>Math.hypot(a-x,b-z)<1e-8),
                 'new span disconnected from existing rail');
    }
    const [a,b]=ends.map(v=>v.adjacent);
    const gap=Math.hypot(b[0]-a[0],b[1]-a[1]);
    pairs.push({rows:ends.map(v=>v.id),way:ends[0].way,priorGapM:+gap.toFixed(4)});
  }
  if(current.owner==='-6_-4')assert.ok(pairs.some(e=>e.rows.join() === '31,32'&&e.way==='osm:w392164758'));
  assert.ok(current.gaps[1]<1e-5);
  return pairs;
}

const ground=new baseline.D4(input.meta,baseline.aAe(Buffer.from(input.terrain,'base64')).data);
function run(api,f,lod,gates=[]){
 const [tile,street,style,life]=structuredClone(f),rails=[];
 observers.length=0;
 const start=performance.now();
 const out=api.sv(tile,lod,ground,true,1000,undefined,[],false,style,[],undefined,null,street,
                  false,[],[],gates,[],[],[],[],life,[],[],[],rails);
 const ms=performance.now()-start;
 assert.equal(observers.length,rails.length);
 const joints=new Map(), deltas=[];
 for(const {a,b,base,topA,topB} of observers){
   for(const [point,top] of [[a,topA],[b,topB]]){
      const key=point[0].toFixed(5)+','+point[2].toFixed(5);
      if(!joints.has(key))joints.set(key,[]);
      joints.get(key).push(top);deltas.push(top-base-1.02);
   }
 }
 const gaps=Array.from(joints.values()).filter(v=>v.length===2).map(([a,b])=>Math.abs(a-b)).sort((a,b)=>a-b);
 const {marks,colliders,ground:roadMesh}=out;
 const meshY=marks?.position.filter((_,j)=>j%3===1);
 assert.ok(!meshY||meshY.every(Number.isFinite));
 assert.ok(!marks||marks.normal.every(Number.isFinite));
 const indexed=(v)=>JSON.stringify(v);
 const spans=rails.map(indexed), nodes=[], markers=new Map();
 for(const [i,{a,b,id}] of observers.entries()){
   nodes.push([a[0],a[2]],[b[0],b[2]]);
   if(a.hoJoint||b.hoJoint)markers.set(spans[i],{id,which:a.hoJoint?'a':'b'});
 }
 if(lod==='near')assert.ok(Array.isArray(colliders?.buildings));
 const {buildings=[],...otherColliders}=colliders??{};
 const {stats,marks:ignored,colliders:ignored2,...otherOutputs}=out;
 const context=objHash([otherColliders,otherOutputs]);
 return {context,spans,nodes,markers,boxes:buildings.map(indexed),owner:out.key,lod,ms:Math.round(ms),signature:api.Xle(tile),rails:rails.length,joints:gaps.length,
  gaps:[gaps[Math.floor(.95*gaps.length)]||0,gaps.at(-1)||0].map(x=>+x.toFixed(6)),
  rise:!deltas.length ? null : [Math.min(...deltas),Math.max(...deltas)].map(x=>+x.toFixed(6)),
  invariant:objHash([rails,colliders,roadMesh,marks?.position.filter((_,j)=>j%3!==1),marks?.index,marks?.color]),
  hash:objHash(marks??null)};
}
const table=[],haidianEdges=[];
for(const f of input.tiles){
 for(const lod of ['near','mid','far']){
   const base=run(baseline,f,lod), after=run(candidate,f,lod), full=run(joined,f,lod);
   let restored=[];
   assert.equal(after.invariant,base.invariant,'native colliders, ground or plan changed');
   assert.deepEqual([after.rails,after.joints],[base.rails,base.joints]);
   const active=lod==='near'&&input.owners.includes(base.owner);
   if(active){
     assert.ok(base.joints>100 && base.gaps[1]>.05);
     assert.ok(base.rise[0]===0 && base.rise[1]===0 && after.rise[0]>0);
     assert.ok(after.gaps[1]<1e-5,'common rail cap discontinuity');
     assert.notEqual(base.hash,after.hash);
     restored=checkJoins(after,full,f);
     if(base.owner==='-6_-4'){
        for(const [wire,{id,which}] of full.markers){
           const [x,z,bx,bz]=JSON.parse(wire);
           haidianEdges.push({id,point:which==='a'?[x,z]:[bx,bz]});
        }
     }
   } else {
     assert.equal(base.hash,after.hash,'non-pilot geometry changed');
     assert.equal(base.hash,full.hash,'joint mode changed non-pilot marks');
     assert.equal(base.invariant,full.invariant,'joint mode changed non-pilot collisions');
     assert.equal(base.context,full.context,'joint mode changed non-pilot surfaces');
   }
   table.push({tile:base.owner,compoundGeometryId:base.signature,lod,rails:base.rails,joints:base.joints,before:base.gaps,after:after.gaps,
               yDelta:after.rise,geometryAndCollision:base.invariant,ms:[base.ms,after.ms,full.ms],
               joined:{rails:full.rails,joints:full.joints,gaps:full.gaps,restored,
                       otherGeometryAndColliders:full.context}});
 }
}
// Deliberate test fixture only. Place a six-metre gate at the studied
// seam, aimed at the road. The native exclusion must win in both modes.
const h=input.tiles.find(([t])=>t.ix===-6&&t.iz===-4);
const gate=[{x:-5938.865,z:-3378.564,nx:.968,nz:-.252,w:6}];
const oldGate=run(candidate,h,'near',gate);
const newGate=run(joined,h,'near',gate);
const atSeam=([x,z])=>Math.hypot(x+5935.333,z+3379.482)<2.95;
assert.ok(!oldGate.nodes.some(atSeam) && !newGate.nodes.some(atSeam),
          'native compound access was blocked');
// Also veto the opposite carriageway's nearby joint inside the conservative gate margin.
const away=haidianEdges.filter(({point:[x,z]})=>Math.hypot(x-gate[0].x,z-gate[0].z)>=18+gate[0].w);
assert.ok(away.length<haidianEdges.length && away.length>0);
const actual=additional(oldGate.spans,newGate.spans).map(w=>newGate.markers.get(w).id);
assert.deepEqual(actual.sort(),away.map(r=>r.id).sort(),'unexpected repairs near gate');
assert.equal(additional(oldGate.boxes,newGate.boxes).length,away.length,'unexpected colliders near gate');
console.log(JSON.stringify(table));
"""


def run(preview):
    data = native_inputs(preview.resolve(strict=True))
    result = subprocess.run(
        ['node', '--max-old-space-size=768', '--input-type=module', '-e', RUN],
        input=json.dumps(data, ensure_ascii=False).encode(), capture_output=True, timeout=180)
    if result.returncode:
        # Prevent a data-URL stack trace from printing private worker source.
        lines = [x for x in result.stderr.decode(errors='replace').splitlines()
                 if len(x)<500 and 'data:text/javascript' not in x]
        raise RuntimeError('worker test exited %d\n%s' % (result.returncode, '\n'.join(lines[-18:])))
    return dict(schema='hainan.reality.rail-test.v2', proof=data['proof'], joinProof=data['join_proof'],
                measures='near cap join P95/max in metres; offline worker calls, not GPU frame timing',
                samples=json.loads(result.stdout))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--preview', required=True, type=Path)
    print(json.dumps(run(p.parse_args().preview), ensure_ascii=False, indent=2))
