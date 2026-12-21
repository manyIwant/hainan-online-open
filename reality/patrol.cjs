// Keyboard-only walking and native MOTOR motion after the explicitly marked staging point.
'use strict';
const {open}=require('./native.cjs');
const assert=require('node:assert/strict');
const path=require('node:path'),fs=require('node:fs');
async function state(page){
  return page.evaluate(()=>{
    const b=__hoBridge.state,e=b.explorer,c=e.miniEV,t=e.player.position,env=hainan.environment;
    const s=e.streetBikeFeed(), k=Math.floor(b.pose.x/1000)+'_'+Math.floor(b.pose.z/1000);
    const tile=s.tiles.get(k);
    return {mode:b.mode,speed:b.speed,pose:b.pose,first:e.firstPersonView,
      near:e.nearestMountable(),visible:c.group.visible,dx:c.position.x-t.x,dz:c.position.z-t.z,
      actor:hainan.actors.pose,hero:hainan.actors.hero,vehicle:hainan.actors.motor,frames:b.frames,hidden:document.hidden,
      playing:e.playing,paused:e.simulationPaused,transit:e.transit.active,overlay:!!e.overlay,
      key:k,lod:tile?.lod,collision:s.collision.hasTile(k),shows:s.shows(k),ground:s.drawsGround(k),
      errorCount:s.stats.errors,resident:s.stats.residentBytes,source:s.motion.source,
      rain:env.rainIntensity(),hour:env.displayHours(),weather:env.weatherChoice(),
      horizon:window.hainanHorizon?.snapshot()?.info,time:performance.now()};
  });
}
async function stage(client,row) {
  const {page,report}=client;
  const begin=Date.now();
  await page.evaluate(async({x,z})=>{
    const b=__hoBridge.state,e=b.explorer;
    if(b.mode!=='pedestrian'||e.overlay||e.simulationPaused)throw Error('Cannot move an active vehicle');
    const spot=e.collision.safeSpawn([x,z]);
    if(!spot || Math.hypot(spot[0]-x,spot[1]-z)>70)throw Error('Invalid safe landing');
    await e.travel(spot,'portal');e.skipArrival?.();
    document.querySelector('#hainan-icons-control details')?.removeAttribute('open');
  },row);
  await page.waitForFunction(()=>{const b=__hoBridge.state,e=b.explorer,s=e.streetBikeFeed();
    const k=Math.floor(b.pose.x/1000)+'_'+Math.floor(b.pose.z/1000);
    return !document.hidden&&!e.simulationPaused&&!e.overlay&&!e.inVehicleTransition&&s.shows(k)&&s.collision.hasTile(k)});
  await client.wait(3800);
  await page.bringToFront();
  if (!await page.evaluate(()=>document.hasFocus())) await page.mouse.click(500,320);
  report.staging={request:row,observation:await state(page),latency:Date.now()-begin,creditedM:0};
}
async function writeRecord(client,name){
  const observed=await state(client.page);
  client.report.records.push({name,...observed});console.log(name,JSON.stringify(observed));
  await client.shot(name);return observed;
}
async function hold(page,key,ms){
  await page.keyboard.down(key);
  try{await page.waitForTimeout(ms)}finally{await page.keyboard.up(key)}
}
async function board(client, initialHeading) {
  const {page,wait}=client;
  await page.keyboard.press('u');
  await page.waitForFunction(()=>__hoBridge.state.explorer.miniEV.group.visible,null,{timeout:7000});
  await wait(900);
  if(Number.isFinite(initialHeading)){
    // Configure the initial stationary orientation BEFORE the player boards. No road motion yet.
    client.report.initialHeading=await page.evaluate(yaw=>{
      const b=__hoBridge.state,c=b.explorer.miniEV;
      if(b.mode!=='pedestrian'||c.occupied||Math.abs(c.u)>.05)throw Error('Vehicle in motion');
      const before=[c.position.x,c.position.z];
      c.reset(before,yaw,c.position.y);
      return {before,after:[c.position.x,c.position.z],yaw:c.yaw,creditedM:0};
    },initialHeading);await wait(400);
  }
  let v=await writeRecord(client,'summon');
  for(let i=0;i<16 && v.near!=='car';i++){
    const y=v.pose.viewYaw,f=-Math.sin(y)*v.dx-Math.cos(y)*v.dz,r=Math.cos(y)*v.dx-Math.sin(y)*v.dz;
    await hold(page,Math.abs(f)>Math.abs(r)?(f>0?'w':'s'):(r>0?'d':'a'),290);
    await wait(250);v=await state(page);
  }
  assert.equal(v.near,'car','M05 is not within boarding distance');
  await page.keyboard.press('f');await wait(1500);console.log('transition',JSON.stringify(await state(page)));
  await page.waitForFunction(()=>__hoBridge.state.mode==='motor'&&__hoBridge.state.explorer.driving&&!__hoBridge.state.explorer.transit.active,null,{timeout:16000});
  await wait(1100);v=await writeRecord(client,'board');
  assert.equal(v.actor,'micro');assert.equal(v.vehicle,'m05');
  return v;
}
async function exit(client){
  const {page,wait}=client;
  await page.keyboard.down('Space');
  try{await page.waitForFunction(()=>Math.abs(__hoBridge.state.speed)<.5,null,{timeout:10000});await wait(700)}
  finally{await page.keyboard.up('Space')}
  await page.keyboard.press('f');await wait(1500);console.log('transition',JSON.stringify(await state(page)));
  await page.waitForFunction(()=>__hoBridge.state.mode==='pedestrian'&&!__hoBridge.state.explorer.transit.active,null,{timeout:17000});
  await wait(1300);return writeRecord(client,'exit');
}
async function run(port,out,site,video){
  const client=await open(port,out,{video,horizon:true});
  const {page:p,wait,report}=client;
  try{
    await stage(client,site);
    const a=await writeRecord(client,'foot-start');
    for(let attempt=0;attempt<3;attempt++){
      await hold(p,'w',1700);await wait(410);
      const m=await state(p);
      if(Math.hypot(m.pose.x-a.pose.x,m.pose.z-a.pose.z)>2)break;
    }
    for(let attempt=0;attempt<3 && (await state(p)).first===a.first;attempt++){
      await p.keyboard.press('c',{delay:95});await wait(800);
    }
    const b=await writeRecord(client,'foot-switch');
    assert.notEqual(a.first,b.first);
    report.walkM=Math.hypot(a.pose.x-b.pose.x,a.pose.z-b.pose.z);
    assert.ok(report.walkM>1);
    if(b.first){await p.keyboard.press('c',{delay:95});await wait(720)}
    const start=await board(client);
    await p.keyboard.down('w');
    try{
      await wait(3800);const motion=await writeRecord(client,'driving');
      assert.ok(motion.speed>1);
      await hold(p,'d',140);await wait(1600);
      const end=await writeRecord(client,'steering');
      report.driveDisplacementM=Math.hypot(start.pose.x-end.pose.x,start.pose.z-end.pose.z);
      assert.ok(report.driveDisplacementM>3);
      report.probe=await p.evaluate(()=>{
        const b=__hoBridge.state,s=b.explorer.streetBikeFeed();
        const c=b.explorer.miniEV;
        return {motion:s.motion.source,heading:c.yaw,details:Object.keys(c).filter(k=>/steer|yaw|speed|whee|velocity|hit|crash/i.test(k)),
          horizon:window.hainanHorizon?.snapshot(),candidates:s.demandCache?.slice?.(0,10)?.map(x=>[x.key,x.distance,x.cls,x.lod])};
      });
    }finally{await p.keyboard.up('w')}
    await exit(client);
    await p.evaluate(()=>{hainan.environment.setDisplayHourOverride(22);hainan.environment.setWeather('rain',true)});
    await wait(3900);
    report.firstRain=await state(p);
    await p.waitForFunction(()=>{const b=__hoBridge.state,s=b.explorer.streetBikeFeed(),
      k=Math.floor(b.pose.x/1000)+'_'+Math.floor(b.pose.z/1000);
      return s.shows(k)&&s.drawsGround(k)&&hainan.environment.rainIntensity()>.4});
    await wait(1100);const rain=await writeRecord(client,'rain-night');
    assert.ok(rain.rain>0 && rain.hour===22);
    await p.evaluate(()=>{hainan.environment.setDisplayHourOverride(15);hainan.environment.setWeather('clear',true)});
    await wait(2800);const day=await writeRecord(client,'clear-day');assert.ok(day.rain===0&&day.hour===15);
    console.log('run',report.walkM,report.driveDisplacementM,report.errors,report.http.slice(0,3));
    assert.equal(report.errors.length+report.http.length,0);
    if(report.entry){
      assert.deepEqual(report.outside,[],'off-origin network request');
      assert.ok(report.tiles.length>0 && report.ready.hero==='ready' && report.ready.car==='m05');
      assert.ok(report.records.every(r=>r.errorCount===0 && r.shows && r.collision && r.ground));
    }
  }catch(e){report.error=e.message;report.last=await state(p).catch(()=>null);console.log('last',report.last);await client.shot('patrol-failure');throw e}
  finally{await client.close()}
}
module.exports={board,state,exit,stage,hold,writeRecord};
if(require.main===module)run(Number(process.argv[2])||process.argv[2],process.argv[3],require('./pilot.json')[+(process.argv[4]||0)],process.env.CAPTURE!=='0')
  .catch(e=>{console.error(e);process.exitCode=1});
