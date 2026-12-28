// Offline, 1K Poly Haven inputs. No network requests or changes to the game.
import assert from 'node:assert/strict'
import {createHash} from 'node:crypto'
import {readFileSync, writeFileSync, mkdirSync, existsSync} from 'node:fs'
import {join, resolve} from 'node:path'
import {fileURLToPath} from 'node:url'
import {zstdCompressSync,zstdDecompressSync,constants} from 'node:zlib'
import * as ktx from 'ktx-parse'
import sharp from 'sharp'

const source = fileURLToPath(new URL('../../assets/polyhaven-icons/',import.meta.url))
const credits = JSON.parse(readFileSync(new URL('sources.json',import.meta.url)))
const sha = b => createHash('sha256').update(b).digest('hex')
const roles = {
  Diffuse: 'RGB base color, sRGB',
  nor_gl: 'XYZ tangent normal, OpenGL +Y',
  AO: 'R ambient occlusion',
  Rough: 'R roughness',
  arm: 'R ambient occlusion, G roughness, B metallic'
}
const stride = channel => ['AO','Rough'].includes(channel) ? 1 : 4
const format = ch => ch === 'Diffuse' ? 43 : stride(ch) === 1 ? 9 : 37
const linear = Float64Array.from({length:256},(_,i) => {
  const a=i/255
  return a<=.04045 ? a/12.92 : ((a+.055)/1.055)**2.4
})
const encode = v=>Math.round(255*(v<=.0031308 ? 12.92*v : 1.055*v**(1/2.4)-.055))

export function half(src,size,ch) {
  const n=stride(ch), pitch=size*n, out=Buffer.alloc(src.length/4)
  let j=0
  for(let y=0;y<size;y+=2) for(let x=0;x<size;x+=2) {
    const a=y*pitch+x*n,b=a+n,c=a+pitch,d=c+n
    for(let k=0;k<Math.min(n,3);k++) {
      const i=src[a+k], ii=src[b+k], iii=src[c+k], iv=src[d+k]
      out[j+k]=ch==='Diffuse' ? encode((linear[i]+linear[ii]+linear[iii]+linear[iv])/4)
        : Math.round((i+ii+iii+iv)/4)
    }
    if(ch==='nor_gl') {
      const x=out[j]-127.5,y=out[j+1]-127.5,z=out[j+2]-127.5
      const scale=127.5/Math.sqrt(x*x+y*y+z*z)
      out[j]=Math.round(x*scale+127.5)
      out[j+1]=Math.round(y*scale+127.5)
      out[j+2]=Math.round(z*scale+127.5)
    }
    if(n===4) out[j+3]=255
    j+=n
  }
  return out
}

export function pack(raw,size,ch) {
  assert.ok(Object.hasOwn(roles,ch) && Number.isInteger(Math.log2(size)))
  assert.equal(raw.length,size*size*stride(ch))
  const t=ktx.createDefaultContainer(), d=t.dataFormatDescriptor[0], n=stride(ch)
  t.vkFormat=format(ch)
  t.pixelWidth=t.pixelHeight=size
  t.supercompressionScheme=ktx.KHR_SUPERCOMPRESSION_ZSTD
  t.keyValue.KTXorientation='rd'
  d.colorModel=ktx.KHR_DF_MODEL_RGBSDA
  d.transferFunction=ch==='Diffuse' ? ktx.KHR_DF_TRANSFER_SRGB : ktx.KHR_DF_TRANSFER_LINEAR
  d.colorPrimaries=ch==='Diffuse' ? ktx.KHR_DF_PRIMARIES_BT709 : ktx.KHR_DF_PRIMARIES_UNSPECIFIED
  d.bytesPlane[0]=n
  for(let i=0;i<n;i++) d.samples.push({
    bitOffset:8*i, bitLength:7, channelType:i===3 ? 15|(ch==='Diffuse'?16:0) : i,
    samplePosition:[0,0,0,0], sampleLower:0, sampleUpper:255
  })
  for(;;) {
    const levelData=zstdCompressSync(raw,{params:{[constants.ZSTD_c_checksumFlag]:1}})
    t.levels.push({levelData,uncompressedByteLength:raw.length})
    if(size===1) break
    raw=half(raw,size,ch)
    size/=2
  }
  t.levelCount=t.levels.length
  return Buffer.from(ktx.write(t))
}

export function verify(buf,raw,size,ch) {
  const t=ktx.read(buf), d=t.dataFormatDescriptor[0], n=stride(ch)
  assert.deepEqual([t.vkFormat,t.pixelWidth,t.pixelHeight,t.typeSize,t.faceCount,t.layerCount,t.pixelDepth,
    t.levelCount,t.supercompressionScheme,t.keyValue.KTXorientation],[format(ch),size,size,1,1,0,0,Math.log2(size)+1,2,'rd'])
  assert.deepEqual([d.colorModel,d.transferFunction,d.colorPrimaries,d.bytesPlane[0],d.samples.length],
    [1,ch==='Diffuse'?2:1,ch==='Diffuse'?1:0,n,n])
  assert.deepEqual(d.samples.map(s=>s.channelType),n===1?[0]:[0,1,2,ch==='Diffuse'?31:15])
  let end=buf.length
  for(const [i,l] of t.levels.entries()) {
    // Check the raw index independently of the container reader.
    const offset=Number(buf.readBigUInt64LE(80+i*24))
    assert.equal(offset+l.levelData.length,end)
    assert.equal(l.uncompressedByteLength,size*size*n)
    const actual=zstdDecompressSync(l.levelData,{maxOutputLength:raw.length})
    assert.ok(actual.equals(raw),'mipmap mismatch at '+i)
    end=offset
    if(size>1) raw=half(raw,size,ch)
    size/=2
  }
  assert.equal(end,buf.readUInt32LE(56)+buf.readUInt32LE(60))
}

async function decode(row) {
  const input=readFileSync(join(source,row.path))
  assert.equal(row.license,'CC0-1.0')
  assert.equal(input.length,row.bytes)
  assert.equal(sha(input),row.sha256)
  // Interpret data channels as raw samples, including normals tagged with ICC.
  const {data,info}=await sharp(input,{ignoreIcc:true}).ensureAlpha().raw().toBuffer({resolveWithObject:true})
  assert.deepEqual([info.width,info.height,info.channels],[1024,1024,4])
  if(stride(row.channel)===4) return data
  const r=Buffer.alloc(1024*1024)
  for(let i=0;i<data.length;i+=4) {
    if(data[i]!==data[i+1] || data[i]!==data[i+2]) throw Error('Non-grey scalar input '+row.path)
    r[i/4]=data[i]
  }
  return r
}

export async function build(out,check=false) {
  const manifest=readFileSync(join(source,'manifest.json'))
  assert.equal(sha(manifest),credits.manifestSHA256)
  const rows=JSON.parse(manifest), files=[]
  const expected=new Set(Object.keys(credits.materials).flatMap(k=>Object.keys(roles).map(ch=>k+'/'+ch)))
  if(!check) {
    assert.ok(!existsSync(out),'Choose a new output directory')
    mkdirSync(out,{recursive:true})
  }
  for(const row of rows) {
    const {asset,channel}=row
    assert.ok(expected.delete(asset+'/'+channel),'missing or duplicate material')
    const raw=await decode(row)
    const name=asset+'-'+channel+'.ktx2', path=join(out,name)
    if(!check) writeFileSync(path,pack(raw,1024,channel),{flag:'wx'})
    const b=readFileSync(path)
    verify(b,raw,1024,channel)
    files.push({source:row,name,channel:roles[channel],bytes:b.length,sha256:sha(b),vkFormat:format(channel),
      transfer:channel==='Diffuse'?'sRGB':'linear',decodedBaseSHA256:sha(raw)})
  }
  assert.equal(expected.size,0)
  const registry={...credits,size:1024,levels:11,codec:'KTX2 Zstandard',files}
  const listing=join(out,'registry.json')
  if(check) assert.deepEqual(JSON.parse(readFileSync(listing)),registry)
  else writeFileSync(listing,JSON.stringify(registry,null,2)+'\n',{flag:'wx'})
  console.log(JSON.stringify({textures:files.length,mips:files.length*11,sourceBytes:rows.reduce((s,e)=>s+e.bytes,0),
    exportBytes:files.reduce((s,e)=>s+e.bytes,0)}))
}

if(process.argv[1] && resolve(process.argv[1])===fileURLToPath(import.meta.url)) {
  const [, ,mode,out]=process.argv
  assert.ok(['build','check'].includes(mode) && out,'node export.mjs build|check OUTPUT')
  await build(resolve(out),mode==='check')
}
