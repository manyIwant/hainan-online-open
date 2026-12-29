// Native 8815 near-page finalization. World coordinates are X east, Y up and Z south.
// This module executes before Float32 packing and before the native Ka trunk writer.
export const pilots = Object.freeze(['-4_3', '-6_-4', '-8_-3'])
export const crowns = Object.freeze({broad:2.8,banyan:3.9,bauhinia:2.6,flame:3.2,palm:3.55,fanpalm:1.4})

// ASCENSION palm LOD2, verified by the build against the original geometry digest.
// Local +Y, metres. The native upright prism and the curved art envelope both count.
const palmSpine=[[0,0,0,.25],[.07,.6,.0337,.25],[.4715,2.3,.0897,.2],
  [.5225,4.9,-.0596,.182],[.837,7,-.3717,.18]]
function palmEnvelope(t) {
  const {a,i,scale}=t
  const project=([x,y,z,r])=>[a[i]*x+a[i+4]*y+a[i+8]*z,y*scale,
    a[i+2]*x+a[i+6]*y+a[i+10]*z,r*scale]
  return {spine:palmSpine.map(project),apex:project([.8545,7.05,-.38,0])}
}

function segmentSq(x,z,a,b) {
  const u=b[0]-a[0],v=b[1]-a[1]
  const f=Math.max(0,Math.min(1,((x-a[0])*u+(z-a[1])*v)/(u*u+v*v||1)))
  return (x-a[0]-f*u)**2 + (z-a[1]-f*v)**2
}
export function clearance(x,z,ring) {
  let inside=false,d=Infinity
  for(let j=0;j<ring.length;j++){
    const a=ring[j],b=ring[(j+1)%ring.length]
    d=Math.min(d,segmentSq(x,z,a,b))
    if ((a[1]>z)!==(b[1]>z) && x<a[0]+(z-a[1])*(b[0]-a[0])/(b[1]-a[1])) inside=!inside
  }
  return (inside?-1:1)*Math.sqrt(d)
}
export function dry(x,z,water,radius) {
  return !water.some(([outer,...holes])=>clearance(x,z,outer)<=radius &&
    !holes.some(h=>clearance(x,z,h)<-radius))
}

class Grid {
  constructor(cell){this.cell=cell;this.cells=new Map()}
  add(x0,z0,x1,z1,obj) {
    const s=this.cell
    for(let i=Math.floor(x0/s);i<=Math.floor(x1/s);i++)
      for(let j=Math.floor(z0/s);j<=Math.floor(z1/s);j++){
        const key=i*65536+j
        if(!this.cells.has(key))this.cells.set(key,[])
        this.cells.get(key).push(obj)
      }
  }
  near(x,z){return this.cells.get(Math.floor(x/this.cell)*65536+Math.floor(z/this.cell))||[]}
  ring(r,pad,obj) {
    let x0=Infinity,z0=Infinity,x1=-Infinity,z1=-Infinity
    for(const [x,z] of r){
      x0=Math.min(x0,x);z0=Math.min(z0,z);x1=Math.max(x1,x);z1=Math.max(z1,z)
    }
    this.add(x0-pad,z0-pad,x1+pad,z1+pad,obj)
  }
}

export function instances(arrays, trunkSpec, heights) {
  const trees=[]
  for(const kind of Object.keys(crowns)){
    const a=arrays[kind]||[]
    if(a.length%16)throw Error('Partial tree matrix')
    for(let i=0;i<a.length;i+=16) {
      const x=Math.fround(a[i+12]), y=Math.fround(a[i+13]), z=Math.fround(a[i+14])
      const scale=Math.hypot(a[i],a[i+2])
      if(!(Number.isFinite(x+y+z+scale)&&scale>0&&scale<=2))throw Error('Tree transform out of contract')
      trees.push({kind,a,i,x,y,z,scale,
        radius:trunkSpec[kind].radius*scale/Math.cos(Math.PI/7),
        trunk:trunkSpec[kind].height*scale, top:heights[kind]*scale,
        crown:crowns[kind]*scale,leanX:a[i+4],leanZ:a[i+6]})
    }
  }
  for(const t of trees)if(t.kind==='palm')t.art=palmEnvelope(t)
  return trees
}

export function wallsFor(solids) {
  const grid=new Grid(18)
  for(const solid of solids){
    if(!solid.ring?.length||!Number.isFinite(solid.base+solid.height))throw Error('Invalid solid')
    grid.ring(solid.ring,10,solid)
  }
  return (t,x=t.x,y=t.y,z=t.z)=>{
    let crown=false
    for(const b of grid.near(x,z)){
      if(y-.3>b.height || y+t.top<b.base)continue
      const d=clearance(x,z,b.ring)
      if(y+t.trunk>=b.base && d<=t.radius+.001)return 'trunk'
      // Crown radii are design envelopes. Only the inner 55% is a hard constraint.
      if(t.art && d<2.5){
        // Distance to a closed polygon is 1-Lipschitz. Inflate each midpoint by
        // half its horizontal span to bound the full tilted capsule conservatively.
        const spine=t.art.spine
        for(let j=1;j<spine.length;j++){
          const [ax,ay,az]=spine[j-1], [bx,by,bz,r]=spine[j]
          if(y+by+r<b.base || y+ay-r>b.height)continue
          const bound=r+.5*Math.hypot(ax-bx,az-bz)
          if(clearance(x+(ax+bx)/2,z+(az+bz)/2,b.ring)<=bound)return 'trunk'
        }
      }
      const crownBase=t.art?5.4*t.scale:t.trunk
      if(y+crownBase<=b.height && d<t.crown+2){
        const h=(t.trunk+t.top)*.5/t.scale
        const cx=t.art?t.art.apex[0]:t.leanX*h,cz=t.art?t.art.apex[2]:t.leanZ*h
        if(clearance(x+cx,z+cz,b.ring)<t.crown*.55)crown=true
      }
    }
    return crown?'crown':null
  }
}

const directions=Array.from({length:24},(_,i)=>[Math.cos(i*Math.PI/12),Math.sin(i*Math.PI/12)])
export function fitNear(ctx,arrays,trunkSpec,heights,halo,blocked) {
  if(!ctx.near||!pilots.includes(ctx.tileKey)||!halo)return null
  const trees=instances(arrays,trunkSpec,heights)
  const classify=wallsFor([...ctx.colliders.buildings,...halo.walls])
  const obstacles=new Grid(10), residents=new Grid(8)
  for(const [a,b,r] of halo.roads)obstacles.ring([a,b],r+1.5,{a,b,r})
  for(const item of ctx.lampSources||[])obstacles.add(item.x-2,item.z-2,item.x+2,item.z+2,item)
  for(const car of ctx.colliders.cars||[])obstacles.ring(car.ring,1.8,car)
  const put=t=>residents.add(t.x-3,t.z-3,t.x+3,t.z+3,t)
  for(const tree of trees)put(tree)
  const result={owner:ctx.tileKey,count:trees.length,trunk:0,crown:0,moved:0,unresolved:0,maxShift:0}
  const pending=[]
  for(const t of trees){
    const problem=classify(t)
    if(problem){result[problem]++;pending.push(t)}
  }
  for(const t of pending){
    const foot=ctx.H(t.x,t.z)
    let best
    search: for(let r=.5;r<=16;r+=.5){
      for(const [dx,dz] of directions){
        const x=Math.fround(t.x+dx*r), z=Math.fround(t.z+dz*r)
        // Never transfer an instance to another owner, even for a cross-edge road.
        if(Math.floor(x/1000)!==Math.floor(t.x/1000)||Math.floor(z/1000)!==Math.floor(t.z/1000))continue
        const y=Math.fround(t.y+ctx.H(x,z)-foot)
        if(!Number.isFinite(y)||Math.abs(y-t.y)>2.5||classify(t,x,y,z))continue
        if(residents.near(x,z).some(o=>o!==t&&(o.x-x)**2+(o.z-z)**2<Math.max(1.7,o.radius+t.radius+1)**2))continue
        if(obstacles.near(x,z).some(o=>o.ring?clearance(x,z,o.ring)<=t.radius+.5:
          o.a?segmentSq(x,z,o.a,o.b)<(o.r+t.radius+.45)**2:(x-o.x)**2+(z-o.z)**2<1.5**2))continue
        if(blocked(x,z,t.radius+.45,y+t.top,t.crown)||!dry(x,z,halo.water,t.radius+.6))continue
        if(ctx.terrain.slopeAt(x,z)>.28)continue
        best={x,y,z,r}
        break search
      }
    }
    // Keep the original, report unresolved. No density loss or order-dependent splicing.
    if(!best){result.unresolved++;continue}
    t.x=t.a[t.i+12]=best.x;t.y=t.a[t.i+13]=best.y;t.z=t.a[t.i+14]=best.z
    put(t)
    result.maxShift=Math.max(result.maxShift,best.r)
    result.moved++
  }
  return result
}
