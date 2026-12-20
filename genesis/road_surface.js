// The coordinate domain is bounded by three 1 km owners. No global Y bias.
const hoRoad=(()=>{
 const data=/*PILOT_ROWS*/null, bins=new Map(), owners=new Set(), stats={contacts:0,queries:0,changed:0,edge:0,masked:0,excluded:0,refined:0,maxCorrection:0}
 const clamp=x=>Math.max(0,Math.min(1,x)),smooth=x=>(x=clamp(x),x*x*(3-2*x))
 const id=(x,z)=>Math.floor(x/32)*65536+Math.floor(z/32)
 for(const row of [...data.roads,...data.masks]){
  const [owner,index,x,z,X,Z,half,extra,curve]=row
  owners.add(owner)
  const u=X-x,v=Z-z,L=Math.hypot(u,v),pad=half+extra+12
  const r={owner,index,x,z,u,v,L,half,extra,curve}
  for(let a=Math.floor((Math.min(x,X)-pad)/32);a<=Math.floor((Math.max(x,X)+pad)/32);a++)
   for(let b=Math.floor((Math.min(z,Z)-pad)/32);b<=Math.floor((Math.max(z,Z)+pad)/32);b++){
    let k=a*65536+b;if(!bins.has(k))bins.set(k,[]);bins.get(k).push(r)
   }
 }
 function at(r,t){
  const q=r.curve,i=Math.min(q.length-2,Math.floor(t*(q.length-1)))
  const [a,y,g]=q[i],[b,Y,G]=q[i+1],d=b-a,f=clamp((t*r.L-a)/d)
  return y+(Y-y)*smooth(f)+d*f*(1-f)*((1-f)*g-f*G)
 }
 function test(x,z,raw,buffer,weight=false){
  const rows=bins.get(id(x,z));if(!rows)return raw
  const ix=Math.floor(x/1000),iz=Math.floor(z/1000)
  if(!owners.has(ix+'_'+iz))return raw
  const edge=Math.min(x-ix*1000,z-iz*1000,1000-x+ix*1000,1000-z+iz*1000)
  let sum=0,total=0,cover=0,avoid=1
  for(const r of rows){
   const X=x-r.x,Z=z-r.z,t=clamp((X*r.u+Z*r.v)/(r.L*r.L))
   const d=Math.hypot(X-r.u*t,Z-r.v*t)-r.half
   if(!r.curve){avoid=Math.min(avoid,smooth((d-r.extra)/6));continue}
   if(weight){cover=Math.max(cover,1-smooth((d-r.extra)/5));continue}
   if(buffer!==undefined){if(d<=r.extra+buffer)cover=1;continue}
   if(d>=r.extra+5)continue
   const strength=1-smooth((d-r.extra)/5)
   const w=strength/(6+Math.max(0,d)**2)
   sum+=w*at(r,t);total+=w;cover=Math.max(cover,strength)
  }
  if(weight)return avoid*smooth(cover)
  if(buffer!==undefined)return cover>0&&avoid>.99
  if(!total||!avoid){if(!avoid)stats.masked++;return raw}
  // Blend towards unmodified neighbouring tiles at the cut boundary.
  // Bound cuts at unreliable elevations, never invent a bridge deck.
  const delta=(sum/total-raw),change=avoid*cover*smooth(edge/16)*delta/Math.sqrt(1+(delta/.55)**2)
  if(edge<16)stats.edge++
  stats.changed++;stats.maxCorrection=Math.max(stats.maxCorrection,Math.abs(change))
  return raw+change
 }
 function excludes(x,z,r=0){const yes=test(x,z,false,r);if(yes)stats.excluded++;return yes}
 function bind(cls){
  const old=cls.prototype.heightAt
  // Only choose the native road layer when a competing ground contact
  // (e.g. a crossing sidewalk) falls inside the actual carriageway.
  cls.prototype.hoCarriageway=function(x,z,top,offset,deck,prior){
   if(!Number.isFinite(top)||!test(x,z,false,-.08))return null
   const lift=offset(x,z)
   if(Math.abs(lift-.22*1.5)>1e-5)return null
   const road=this.heightAt(x,z)+lift
   if(Math.abs(road-top)>.32)return null
   // Keep the native branch for a distinct deck, an ambiguous previous
   // elevation or a height outside the narrow curb neighbourhood.
   if(deck!==null&&(Math.abs(deck-road)>.23||!Number.isFinite(prior)||Math.abs(prior-road)>.32))return null
   if(Math.abs(road-top)<.035&&deck===null)return top
   stats.contacts++
   return road
  }
  cls.prototype.heightAt=function(x,z){
   const h=old.call(this,x,z)
   if(!this.isFullElevation||x< -8000||x>=-3000||z< -4000||z>=4000)return h
   stats.queries++
   if(!bins.has(id(x,z)))return h
   const ix=Math.floor(x/1000),iz=Math.floor(z/1000)
   if(!owners.has(ix+'_'+iz))return h
   // Filter lateral changes on a 3 m lattice. Quadratic B-spline basis
   // preserves C1 gradients between cells, with raw DEM outside the corridor.
   const u=Math.round(x/3),v=Math.round(z/3),a=x/3-u,b=z/3-v
   let offset=0
   const cache=this.hoCache??=new Map()
   for(let i=-1;i<=1;i++){
    const wx=i===0?.75-a*a:.5*(.5+i*a)**2
    for(let j=-1;j<=1;j++){
     const k=(u+i)*65536+v+j
     let value=cache.get(k)
     if(value===undefined){
      const X=(u+i)*3,Z=(v+j)*3,raw=old.call(this,X,Z)
      value=test(X,Z,raw)-raw;cache.set(k,value)
     }
     offset+=value*wx*(j===0?.75-b*b:.5*(.5+j*b)**2)
    }
   }
   const edge=Math.min(x-ix*1000,z-iz*1000,1000-x+ix*1000,1000-z+iz*1000)
   return h+offset*smooth(edge/6)*test(x,z,0,0,true)
  }
 }
 function refine(m,h,layers){
  const paved=new Map()
  const old=m.idx.splice(0),pos=m.pos,mid=new Map()
  function midpoint(a,b){
   const k=Math.min(a,b)*16777216+Math.max(a,b)
   if(mid.has(k))return mid.get(k)
   const x=(pos[a*3]+pos[b*3])/2,z=(pos[a*3+2]+pos[b*3+2])/2
   const y=h(x,z),dx=h(x-.5,z)-h(x+.5,z),dz=h(x,z-.5)-h(x,z+.5),s=Math.hypot(dx,1,dz)
   const i=m.v(x,y,z,dx/s,1/s,dz/s,0,0,m.lay[a]);mid.set(k,i);return i
  }
  function length(a,b){return Math.hypot(pos[a*3]-pos[b*3],pos[a*3+2]-pos[b*3+2])}
  function split(a,b,c,n){
   const x=(pos[a*3]+pos[b*3]+pos[c*3])/3,z=(pos[a*3+2]+pos[b*3+2]+pos[c*3+2])/3
   const ab=length(a,b),bc=length(b,c),ca=length(c,a),l=Math.max(ab,bc,ca)
   if(n<10&&l>3.6&&test(x,z,false,Math.min(11,l+2))){
    if(l===bc)[a,b,c]=[b,c,a];else if(l===ca)[a,b,c]=[c,a,b]
    const d=midpoint(a,b);split(a,d,c,n+1);split(d,b,c,n+1);return
   }
   if((m.lay[a]===layers.grass||m.lay[a]===layers.forest)&&test(x,z,false,0)){
    const rebind=v=>{
     if(!paved.has(v))paved.set(v,m.v(pos[3*v],pos[3*v+1],pos[3*v+2],m.nor[3*v],m.nor[3*v+1],m.nor[3*v+2],0,0,layers.paving))
     return paved.get(v)
    }
    a=rebind(a);b=rebind(b);c=rebind(c)
   }
   m.idx.push(a,b,c)
  }
  for(let i=0;i<old.length;i+=3)split(old[i],old[i+1],old[i+2],0)
  stats.refined+=(m.idx.length-old.length)/3
 }
 globalThis.hoRoadStats=()=>({...stats})
 return {bind,owner:k=>owners.has(k),excludes,refine}
})()
