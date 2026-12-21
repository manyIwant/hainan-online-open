"""Three-owner, in-memory rail mesh correction for the pinned native tile worker.

Run after the R6 water mount. Mode 1 corrects the mesh without changing
collision. Mode 2 also lets the native builder restore both the short spans
and their matching collision on a strictly continuous bike separator.
"""
import hashlib
import json
import os

WORKER = '/assets/tile.worker-CLVxuCzz.js'
STOCK = '218ccc17be49c2a13ad12d19f10eb1ce99b0fed0418d223a90fc6ba305b17b5c'
R6 = 'aba41b747b878fb3bac44975dc9d7029dd2f47de8d3c05f284a312b2519dd49b'
PILOTS = frozenset(('-4_3', '-6_-4', '-8_-3'))
REPORT = '/__genesis/topology.json'

# XYZ in metres. Retain the native clipping of crosswalks, gates, bus stops,
# roads, tunnels and ramps. The selected span owns only the geometry between
# the road ribbon start and median end. Neither an adjacent bridge nor a
# crossing street can win the height query merely by having a higher deck.
_HELPERS = r"""
function hoRailDeck(mesh, begin, end, tile, lift, paint, road) {
  if (!hoRailOwners.has(tile.ix+'_'+tile.iz) || end <= begin) return null;
  const p = mesh.pos, index = mesh.idx;
  let lastX, lastZ, lastSupport;
  return function support(point) {
    const [x,y,z] = point;
    if (x === lastX && z === lastZ) return lastSupport;
    let top = -Infinity;
    for (let i=begin; i<end; i+=3) {
      const a=index[i]*3, b=index[i+1]*3, c=index[i+2]*3;
      const ax=p[a], az=p[a+2];
      if (x+1e-6<Math.min(ax,p[b],p[c]) || x-1e-6>Math.max(ax,p[b],p[c]) ||
          z+1e-6<Math.min(az,p[b+2],p[c+2]) || z-1e-6>Math.max(az,p[b+2],p[c+2])) continue;
      const bx=p[b]-ax, bz=p[b+2]-az, cx=p[c]-ax, cz=p[c+2]-az;
      const det=bx*cz-bz*cx;
      if (Math.abs(det)<1e-10) continue;
      const u=((x-ax)*cz-(z-az)*cx)/det, v=((z-az)*bx-(x-ax)*bz)/det;
      if (u>=-1e-7 && v>=-1e-7 && u+v<=1.0000001) {
        top=Math.max(top,p[a+1]+u*(p[b+1]-p[a+1])+v*(p[c+1]-p[a+1]));
      }
    }
    // Median cutouts sometimes have no triangle at the 20 cm overhang.
    // Keep the native road datum for the rail and extend the post to terrain.
    const ground = y-paint*lift;
    lastX=x; lastZ=z;
    lastSupport=Number.isFinite(top) ? [top,top] : [ground+road*lift,ground];
    return lastSupport;
  };
}
function hoRailSlope(sample, mesh, start, a, b, base) {
  if (!sample) return;
  const dx=b[0]-a[0], dz=b[2]-a[2], length2=dx*dx+dz*dz;
  if (length2<1e-8) return;
  const [lo,footA]=sample(a), [hi,footB]=sample(b);
  const rise=hi-lo, gx=dx*rise/length2, gz=dz*rise/length2;
  const scale=1/Math.hypot(1,gx,gz), p=mesh.pos, n=mesh.nor;
  // The pinned box writer emits four side quads and one top quad.
  // Keep posts vertical. Beam end heights follow the common support point.
  for (let i=start; i<p.length; i+=60) {
    const post=Math.hypot(p[i+3]-p[i],p[i+5]-p[i+2])<0.10;
    const fraction=post ? (((p[i]+p[i+6])*0.5-a[0])*dx+
                           ((p[i+2]+p[i+8])*0.5-a[2])*dz)/length2 : 0;
    for (let j=i; j<i+60; j+=3) {
      const foot=post && p[j+1]===base;
      const height=foot ? footA+(footB-footA)*fraction :
                  post ? lo+rise*fraction : lo+(p[j]-a[0])*gx+(p[j+2]-a[2])*gz;
      p[j+1]+=height-base;
      if (!post && n[j+1]>0.9) {
        n[j]=-gx*scale; n[j+1]=scale; n[j+2]=-gz*scale;
      }
    }
  }
}
"""


_JOINS = r"""
function hoRailJoins(roadItems,tile,street,gates,stops) {
  // Skip incomplete owner sets, including alternate bridge ownership.
  if (!hoRailOwners.has(tile.ix+'_'+tile.iz) || !street?.ri ||
      roadItems.length!==tile.r.length || street.ri.length!==tile.r.length) return null;
  const interior=([x,z,h])=>h===0 && Math.min(x-tile.ix*1000,z-tile.iz*1000,
    (tile.ix+1)*1000-x,(tile.iz+1)*1000-z)>=12;
  const nodes=new Map(), joins=new Map();
  for(const item of roadItems) {
    for(const atStart of [true,false]) {
      const point=atStart?item.pts[0]:item.pts.at(-1);
      const key=point[0]+','+point[1];
      const ends=nodes.get(key)||[];
      ends.push({item,atStart,point});
      nodes.set(key,ends);
    }
  }
  const distance=(x,z,a,b)=>{
    const dx=b[0]-a[0],dz=b[1]-a[1];
    const t=Math.min(1,Math.max(0,((x-a[0])*dx+(z-a[1])*dz)/(dx*dx+dz*dz||1)));
    return Math.hypot(x-a[0]-dx*t,z-a[1]-dz*t);
  };
  for(const ends of nodes.values()) {
    if(ends.length!==2 || ends[0].atStart===ends[1].atStart)continue;
    const [a,b]=ends.map(e=>e.item), [x,z,h]=ends[0].point;
    const way=street.ri?.[a.row];
    if (a.id===b.id || !/^osm:w\d+$/.test(way) || way!==street.ri[b.row] ||
        a.width!==b.width || a.flags!==b.flags || a.code!==b.code || h!==ends[1].point[2] ||
        h!==0 || !(a.flags&2) || (a.flags&1))continue;
    if(ends.some(({item:r})=>r.travel || r.pts.length!==2 || !r.prof?.rail ||
       r.prof.bike<1.6 || r.prof.medianSide!==-1 || r.code!==3))continue;
    if(!a.pts.every(interior)||!b.pts.every(interior))continue;
    if(a.prof.walk!==b.prof.walk || a.prof.bike!==b.prof.bike || a.prof.lanes!==b.prof.lanes ||
       a.prof.template!==b.prof.template || a.prof.median!==b.prof.median)continue;
    const [[dx,dz,len],[ex,ez,len2]]=ends.map(({item:r})=>{
      const [s,f]=r.pts, l=Math.hypot(f[0]-s[0],f[1]-s[1]);
      return [(f[0]-s[0])/l,(f[1]-s[1])/l,l];
    });
    const dot=dx*ex+dz*ez;
    if(len<12 || len2<12 || dot<Math.cos(5*Math.PI/180))continue;
    // Native outer rail is 25 cm into the bike strip. The two offset
    // lines meet at the miter below, never on a carriageway centreline.
    const reach=a.width/2+.25, scale=reach/(1+dot);
    const px=x-(dz+ez)*scale, pz=z+(dx+ex)*scale;
    // Conservative local veto before the native gate, stop, crossing,
    // seam, keep-out, bridge and junction exclusions run for each span.
    if (gates?.some(g=>Math.hypot(g.x-px,g.z-pz)<18+(g.w||0)) ||
        stops?.some(s=>Math.hypot(s.x-px,s.z-pz)<30)) continue;
    if(roadItems.some(r=>r!==a && r!==b && r.pts.some((v,i)=>{
      if(!i)return false;
      const radius=r.width/2+(r.prof?.bike||0);
      return distance(px,pz,r.pts[i-1],v)<3.2+radius || distance(x,z,r.pts[i-1],v)<1.5+radius;
    })))continue;
    for(const {item,atStart} of ends) {
      const rec=joins.get(item.id)||{};
      rec[atStart?'start':'end']={px,pz,reach,id:item===a?b.id:a.id};
      joins.set(item.id,rec);
    }
  }
  return joins;
}
function hoSameLane(joins,id,x,z) {
  if(!joins || id<0)return false;
  const test=side=>side && id===side.id && (x-side.px)**2+(z-side.pz)**2<9;
  return test(joins.start)||test(joins.end);
}
function hoJointEnd(side,reach,at,length,p,surface,bias) {
  if(!side || Math.abs(side.reach-reach)>1e-7 || Math.abs(at-length)>1e-7) return;
  p[0]=side.px; p[1]=surface(side.px,side.pz,0)+bias; p[2]=side.pz;
  p.hoJoint=true;
}
"""

_CONNECT = b"""
if(e.hoJoin && U===d+.25) {
  hoJointEnd(e.hoJoin.start,U,we,0,_e,A,ac*c);
  hoJointEnd(e.hoJoin.end,U,xe,p,Qe,A,ac*c);
  if (_e.hoJoint||Qe.hoJoint) {
    Ee[0]=(_e[0]+Qe[0])*.5;
    Ee[2]=(_e[2]+Qe[2])*.5;
  }
}
"""


def _sha(blob):
    return hashlib.sha256(blob).hexdigest()


def _inject(worker, owners, join=False):
    """Insert bounded calls only, leaving native material and mesh code intact."""
    if _sha(worker) != R6:
        raise ValueError('expected exact R6 water worker before rail adaptation')

    def replace(anchor, replacement):
        nonlocal worker
        if worker.count(anchor) != 1:
            raise ValueError('rail generation anchor missing or ambiguous')
        worker = worker.replace(anchor, replacement, 1)

    def before(anchor, addition):
        replace(anchor, addition + anchor)

    # Vae: select only this road row's carriageway, cycle lane and median.
    before(b'de=y.count;Bt(y,-', b'hoRailFirst=y.idx.length,')
    before(b'const Ue=c&&!ge&&Y===0?',
           b'const hoDeck=c&&!ge&&!nt&&we?hoRailDeck(y,hoRailFirst,y.idx.length,s,d,ac,St):null;')
    # Vae -> Jae -> mb. Do not touch the separate bridge parapet path.
    before(b'urbanRow:Ne,medianSide:at,boulevard:nt', b'hoDeck,')
    before(b'gates:x,busStops:o.busStops,zebras:te,railingBlocked:', b'hoDeck:t.hoDeck,')
    for var in (b'Ne', b'De'):  # Ae for ramp edges, oe for regular railings.
        before(b'const '+var+b'=(_e[1]+Qe[1])/2-ac*c,', b'const hoCursor=l.pos.length;')
        before(b'g.push([_e[0],_e[2],Qe[0],Qe[2],'+var+b'])',
               b'hoRailSlope(e.hoDeck,l,hoCursor,_e,Qe,'+var+b'),')
    helpers = _HELPERS
    if join:
        # Only the terminal separator span can ignore the continuing
        # same-way bicycle corridor (native code id + 2**18). Do not
        # change M for other users such as road markings or signal lines.
        before(b'Ae=rae(B);for(const U of B)', b'hoJoin=c?hoRailJoins(B,s,i,l,e.busStops):null,')
        before(b'hoDeck,urbanRow:Ne', b'hoJoin:hoJoin?.get(U.id),')
        before(b'hoDeck:t.hoDeck,gates:x,', b'hoJoin:t.hoJoin,')
        replace(b'M=(U,Y,$=.05)=>{', b'M=(U,Y,$=.05,hoSide=false)=>{')
        condition = b'B(he)||h.info(he).code>7'
        replace(condition, condition+b'||hoSide&&hoSameLane(e.hoJoin,he-I,U,Y)')
        for point in (b'Ee', b'_e', b'Qe'):
            call = b'M('+point+b'[0],'+point+b'[2],.06)'
            replace(call, call[:-1]+b',!!(_e.hoJoint||Qe.hoJoint))')
        before(b'if(e.railingBlocked?.(_e[0],_e[2])', _CONNECT)
        # At the shared seam either adjacent triangle may own the sample.
        # Use one native ground ordinate and the same deck lift on both.
        helpers = helpers.replace('lastSupport=Number.isFinite(top)',
                                  'lastSupport=!point.hoJoint&&Number.isFinite(top)') + _JOINS
    config = json.dumps(owners, separators=(',', ':'))
    return (f'const hoRailOwners=new Set({config});\n'+helpers).encode() + worker


def mount(view, routes, owners):
    """Attach after R6. Set GENESIS_TOPOLOGY=0 to restore original rail meshes."""
    mode = os.environ.get('GENESIS_TOPOLOGY', '2')
    keys = sorted(owners)
    if mode not in ('0', '1', '2') or not keys or len(set(keys))!=len(keys) or not set(keys)<=PILOTS:
        raise ValueError('invalid topology mode or owner set')
    raw, mime = routes[WORKER]
    if mode != '0':
        with view.resource('game'+WORKER) as (_, identity):
            if identity[0] != STOCK:
                raise ValueError('unexpected 8815 native worker identity')
        result = _inject(raw, keys, join=mode=='2')
    else:
        result = raw
    changes = ['rail_y','rail_top_normals'] if mode!='0' else []
    if mode=='2':
        changes.extend(('continuing_bike_rail','new_span_colliders'))
    proof = {'schema':'hainan.reality.rail-mesh.v1', 'owners':keys if mode!='0' else [],
             'mode':int(mode), 'enabled':mode!='0', 'sourceSHA256':_sha(raw),
             'servedSHA256':_sha(result), 'changes':changes}
    mounted = dict(routes)
    mounted[WORKER] = result, mime
    mounted[REPORT] = json.dumps(proof, separators=(',', ':')).encode(), 'application/json'
    return mounted, proof
