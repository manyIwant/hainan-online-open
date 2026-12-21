// Project native road rows directly. One compact index for every zoom and heading.
const STEP=250
const FORMAT='HNR1'
const widths=[.8,1.1,1.6,2.1,2.7,3.2]
const ink=['#656b6d','#878b8a','#a5a29c','#c0bbb0','#e1dacc','#f4eddf']
const cell=(i,j)=>i*65536+j

export function indexRoads(bytes) {
  const data=new DataView(bytes)
  const count=data.getUint32(4,true)
  if(String.fromCharCode(...new Uint8Array(bytes,0,4))!==FORMAT ||
     bytes.byteLength!==8+count*16||count===0)throw Error('道路数据版本错误')
  const grid=new Map()
  for(let r=0;r<count;r++){
    const k=8+16*r,x=data.getInt32(k,true),z=data.getInt32(k+4,true)
    const b=x+data.getInt16(k+8,true),c=z+data.getInt16(k+10,true)
    const w=data.getUint8(k+12),level=data.getUint8(k+13)
    if(!w||level>5||Math.max(Math.abs(x),Math.abs(z),Math.abs(b),Math.abs(c))>1500000)
      throw Error('无效的道路分段')
    for(let i=Math.floor(Math.min(x,b)/(STEP*10));i<=Math.floor(Math.max(x,b)/(STEP*10));i++)
      for(let j=Math.floor(Math.min(z,c)/(STEP*10));j<=Math.floor(Math.max(z,c)/(STEP*10));j++){
        const a=cell(i,j)
        if(!grid.has(a))grid.set(a,[])
        grid.get(a).push(k)
      }
  }
  return {count,data,grid}
}

export function nearby(index,view) {
  const {data,grid}=index,r=view.metres+20,seen=new Set(),out=[]
  for(let i=Math.floor((view.cx-r)/STEP);i<=Math.floor((view.cx+r)/STEP);i++)
    for(let j=Math.floor((view.cz-r)/STEP);j<=Math.floor((view.cz+r)/STEP);j++)
      for(const k of grid.get(cell(i,j))||[]){
        if(seen.has(k))continue
        seen.add(k)
        const x=data.getInt32(k,true),z=data.getInt32(k+4,true)
        const b=x+data.getInt16(k+8,true),c=z+data.getInt16(k+10,true)
        out.push({a:[x/10,z/10],b:[b/10,c/10],w:data.getUint8(k+12)/10,
          level:data.getUint8(k+13),id:data.getUint16(k+14,true)})
      }
  return out
}

export function drawRoads(ctx,view,index,project) {
  const paths=new Map()
  for(const r of nearby(index,view)){
    const width=Math.max(widths[r.level],Math.round(r.w/view.mpp*4)/4)
    const group=r.level+':'+width
    if(!paths.has(group))paths.set(group,{level:r.level,width,path:new Path2D()})
    const {path}=paths.get(group)
    path.moveTo(...project(view,...r.a))
    path.lineTo(...project(view,...r.b))
  }
  ctx.setLineDash([])
  ctx.lineCap='round'
  ctx.lineJoin='round'
  for(const {path,level,width} of [...paths.values()].sort((a,b)=>a.level-b.level)){
    ctx.strokeStyle=ink[level]
    ctx.lineWidth=width
    ctx.stroke(path)
  }
}

export async function loadRoads(name,expected) {
  const r=await fetch(new URL(name,import.meta.url),{mode:'same-origin',redirect:'error'})
  if(!r.ok)throw Error('道路索引 HTTP '+r.status)
  const raw=await r.arrayBuffer()
  const digest=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',raw)),
    v=>v.toString(16).padStart(2,'0')).join('')
  if(digest!==expected)throw Error('道路索引校验失败')
  const stream=new Blob([raw]).stream().pipeThrough(new DecompressionStream('gzip'))
  return indexRoads(await new Response(stream).arrayBuffer())
}
