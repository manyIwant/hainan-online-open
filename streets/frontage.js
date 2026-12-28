// Procedural trim on eligible near walls only. Reuse the tile builder and its
// orientation. The native footprint, clearance, collision and portal stay intact.
function hnStreetDetail(box, batch, start, end, base, top, family, shop, seed, arcade=0) {
  const dx=end[0]-start[0], dz=end[1]-start[1], length=Math.hypot(dx,dz)
  if (!Number.isFinite(length+base+top+seed) || length<4.8 || length>52 || top-base<5.5) return
  const u=dx/length, v=dz/length
  const part=(along,out,y,width,depth,height,color)=>{
    box(batch,start[0]+along*u+out*v,start[1]+along*v-out*u,u,v,
        width/2,depth/2,base+y,base+y+height,13,color,true)
  }
  const dark=[.23,.30,.28], light=[1,.96,.83]
  const choice=Math.abs(Math.floor(seed*997))%3
  if (arcade) {
    // The legacy arcade builder locates the recess and piers. Run the cornice
    // across the existing lintel, not across the door behind the colonnade.
    const trim=[[1,.90,.68],[.75,.87,.81],[.96,.77,.60]][choice]
    part(length/2,.094,arcade-.56,length-.08,.21,.11,dark)
    part(length/2,.07,arcade-.45,length-.08,.16,.33,trim)
    part(length/2,.135,arcade-.12,length-.03,.29,.13,light)
    const n=Math.max(2,Math.round(length/3.8)+1)
    for (let i=0;i<n;i++) {
      const x=.35+i/(n-1)*(length-.7)
      part(x,-.3,arcade-.79,.68,.68,.17,trim)
      part(x,-.3,arcade-.64,.76,.76,.07,light)
    }
    return
  }
  const old = family<=2 || family===7 || family===29 || family===32
  if (shop) {
    // Keep sign faces legible and leave a gap between adjacent shades.
    const fabric=[[.18,.54,.45],[.91,.43,.25],[.25,.42,.65]][choice]
    const bays=Math.min(4,Math.max(1,Math.round(length/5.6)))
    const pitch=length/bays
    for(let i=0;i<bays;i++){
      const x=(i+.5)*pitch
      part(x,.35,2.87,pitch-.26,.74,.09,fabric)
      part(x,.67,2.68,pitch-.26,.085,.21,fabric)
      part(x,.68,2.71,pitch-.26,.09,.038,light)
    }
  }
  if (!old || length<6 || length>26) return
  const x=choice===2?length-.36:.36, h=Math.min(top-base-.20,17.8)
  const low=shop?3.1:.46
  part(x,.042,low,.097,.12,h-low,light)
  for(let y=low+.22;y<h-.1;y+=3) part(x,.058,y,.15,.142,.065,dark)
}
