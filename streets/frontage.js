// Near batch only. bayWidth, storey and origin come from the native wall UVs,
// after its pitch has been fitted to the lot and its podium has been reserved.
function hnStreetDetail(box, batch, start, end, base, top, family, shop, seed,
                        arcade=0, bayWidth, storey, origin, cageBands=false) {
  const dx=end[0]-start[0], dz=end[1]-start[1], length=Math.hypot(dx,dz)
  if (!Number.isFinite(length+base+top+seed) || length<4.8 || length>52 || top-base<5.5) return
  const u=dx/length, v=dz/length
  const dark=[.12,.16,.17], light=[.94,.89,.76]
  const choice=Math.abs(Math.floor(seed*997))%3
  if (arcade) {
    if (arcade<3.5 || arcade>top-base-.2) return
    // Match the native recessed frontage, pier count and lintel height.
    const part=(along,out,y,width,depth,height,color)=>{
      box(batch,start[0]+along*u+out*v,start[1]+along*v-out*u,u,v,
          width/2,depth/2,base+y,base+y+height,13,color,true)
    }
    const trim=[[1,.90,.68],[.75,.87,.81],[.96,.77,.60]][choice]
    part(length/2,.094,arcade-.56,length-.08,.21,.11,dark)
    part(length/2,.07,arcade-.45,length-.08,.16,.33,trim)
    part(length/2,.135,arcade-.12,length-.03,.29,.13,light)
    const n=Math.max(2,Math.round(length/3.8)+1)
    for (let i=0;i<n;i++) {
      const x=.35+i/(n-1)*(length-.7)
      part(x,-.3,arcade-.81,.66,.66,.17,trim)
      part(x,-.3,arcade-.64,.70,.70,.08,light)
    }
    return
  }
  const village=family===7
  const old=family<=2 || village || family===29 || family===32
  const home=old || (family>=3 && family<=6) || (family>=20 && family<=31)
  if (!shop && !home) return
  const paint=batch.paint
  batch.paint=[0,0,0]
  // The native box omits the underside and puts roof tiles on every cap.
  // Use the plain layer (64 + 18) and emit just the faces visible from outside.
  const vert=(x,y,d,nx,ny,nz,c)=>batch.v(start[0]+x*u+d*v,base+y,start[1]+x*v-d*u,
    nx,ny,nz,0,0,82,c[0],c[1],c[2])
  function quad(a,b,c,d) {
    batch.tri(a,b,c)
    batch.tri(a,c,d)
  }
  function front(l,r,lo,hi,z,c) {
    quad(vert(l,lo,z,v,0,-u,c),vert(l,hi,z,v,0,-u,c),
         vert(r,hi,z,v,0,-u,c),vert(r,lo,z,v,0,-u,c))
  }
  function ends(l,r,lo,hi,z,c,fall=0) {
    quad(vert(l,lo,0,-u,0,-v,c),vert(l,hi,0,-u,0,-v,c),
         vert(l,hi-fall,z,-u,0,-v,c),vert(l,lo-fall,z,-u,0,-v,c))
    quad(vert(r,lo,0,u,0,v,c),vert(r,lo-fall,z,u,0,v,c),
         vert(r,hi-fall,z,u,0,v,c),vert(r,hi,0,u,0,v,c))
  }
  function slab(l,r,lo,hi,z,c,fall=0) {
    const h=Math.hypot(z,fall), nx=v*fall/h, ny=z/h, nz=-u*fall/h
    quad(vert(l,hi,0,nx,ny,nz,c),vert(r,hi,0,nx,ny,nz,c),
         vert(r,hi-fall,z,nx,ny,nz,c),vert(l,hi-fall,z,nx,ny,nz,c))
    quad(vert(l,lo,0,-nx,-ny,-nz,dark),vert(l,lo-fall,z,-nx,-ny,-nz,dark),
         vert(r,lo-fall,z,-nx,-ny,-nz,dark),vert(r,lo,0,-nx,-ny,-nz,dark))
    ends(l,r,lo,hi,z,c,fall)
    front(l,r,lo-fall,hi-fall,z,c)
  }
  function jamb(x,lo,hi,z,c,width=.09) {
    const l=x-width/2,r=x+width/2
    ends(l,r,lo,hi,z,dark)
    front(l,r,lo,hi,z,c)
  }

  if (shop) {
    // The shop atlas is separate, at 4.2 m per bay. Group whole adjacent
    // modules on long runs. No false lettering, thresholds or new doorways.
    const bays=Math.max(1,Math.round(length/4.2)), pitch=length/bays
    const count=Math.min(bays,4)
    const canvas=[[.055,.36,.31],[.63,.16,.065],[.09,.24,.51],[.72,.45,.14]]
    const steel=[.36,.46,.48]
    for (let i=0;i<count;i++) {
      const x=Math.round(i*bays/count)*pitch, next=Math.round((i+1)*bays/count)*pitch
      const l=x+.14,r=next-.14
      const style=(choice+i*3)%4
      if ((old && style!==3) || village) {
        const fall=.20+.038*style, depth=.72-.05*style
        slab(l,r,3.04,3.10,depth,canvas[style],fall)
        front(l,r,2.63,3.04-fall,depth,canvas[style])
        front(l,r,2.585,2.63,depth,light)
      } else {
        slab(l,r,2.94,3.08,.56,steel)
        front(l,r,2.88,2.94,.56,dark)
      }
      if (i) jamb(x,.44,3.05,.092,old?light:steel,.13)
    }
  }
  if (old && length>=6 && length<=26) {
    const x=choice===2?length-.31:.31, h=Math.min(top-base-.20,17.8)
    const low=shop?4.76:.46
    if (h>low+.32) {
      jamb(x,low,h,.13,light,.106)
      for(let y=low+.22;y<h-.1;y+=3) front(x-.066,x+.066,y,y+.06,.134,dark)
    }
  }
  if (home && !cageBands && bayWidth>=2 && storey>=2.3 && storey<=4.3 && origin>=0) {
    const bays=Math.max(1,Math.round(length/bayWidth)), pitch=length/bays
    // Keep the entrance, existing projecting lobby roofs and podium clear.
    // At most two fitted window guards per front, even on a 50-storey tower.
    const first=origin>=3.4 ? origin : origin+storey*(top-base>=18?2:1)
    const rows=shop?1:2
    for(let i=0;i<rows;i++) {
      const floor=first+i*storey, lo=floor+storey*(old ? .19 : .06)
      const hi=lo+(village ? 1.48 : old ? .91 : .99)
      if(lo<3.27 || hi+.18>top-base-.36) continue
      const index=choice===2?bays-1:choice===1?Math.floor(bays/2):0
      const x=(index+.5)*pitch, half=Math.min(pitch*(old ? .32 : .40),1.64)
      const l=x-half,r=x+half,z=village ? .37 : old ? .44 : .59
      const metal=old?[.31,.40,.42]:[.58,.62,.61]
      slab(l-.04,r+.04,lo-.13,lo,z,light)
      for(const side of [l+.04,r-.04]) jamb(side,lo,hi,z-.016,metal,.075)
      if(old) {
        const bars=village?6:4
        for(let j=1;j<bars;j++) {
          const a=l+(r-l)*j/bars
          front(a-.021,a+.021,lo,hi,z-.025,metal)
        }
        front(l,r,lo+.4,lo+.46,z-.012,dark)
      } else {
        front(l+.077,r-.077,lo,lo+.52,z-.042,[.105,.23,.25])
        front(x-.027,x+.027,lo,hi,z-.032,metal)
      }
      slab(l,r,hi,hi+(village ? .11 : .072),z,metal)
    }
  }
  batch.paint=paint
}
