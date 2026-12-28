import {test} from 'node:test'
import assert from 'node:assert/strict'
import {half,pack,verify} from './export.mjs'

test('diffuse filtered in linear light, packed data channels kept separate',()=>{
  const pixels=Buffer.from([255,64,12,255,0,64,12,255,255,64,12,255,0,64,12,255])
  assert.deepEqual([...half(pixels,2,'Diffuse')],[188,64,12,255])
  assert.deepEqual([...half(pixels,2,'arm')],[128,64,12,255])
  assert.deepEqual([...half(Buffer.from([0,255,0,255]),2,'AO')],[128])
})
test('OpenGL +Y retained and normal mip vectors normalized',()=>{
  const v=half(Buffer.from([128,255,128,255,128,128,255,255,128,255,128,255,128,128,255,255]),2,'nor_gl')
  assert.ok(v[1]>210 && v[2]>210 && Math.abs(Math.hypot(...[0,1,2].map(i=>v[i]/127.5-1))-1)<.01)
})
test('all formats round-trip and reject damaged frames or a bad descriptor',()=>{
  for(const ch of ['Diffuse','arm','AO','Rough','nor_gl']){
    const raw=Buffer.alloc(['Rough','AO'].includes(ch)?16:64,128)
    const buf=pack(raw,4,ch)
    verify(buf,raw,4,ch)
    const corrupt=Buffer.from(buf)
    corrupt[corrupt.length-1]^=1
    assert.throws(()=>verify(corrupt,raw,4,ch))
    buf[buf.readUInt32LE(48)+14]=0
    assert.throws(()=>verify(buf,raw,4,ch))
  }
})
