// Motor endurance. Only the staging function can relocate a pedestrian.
// After boarding, all commands to the vehicle are native keyboard inputs.
'use strict';
const {open}=require('./native.cjs');
const {startInput,stopInput}=require('./drive-input.cjs');
const {stage,board,exit}=require('./patrol.cjs');
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const round=n=>Math.round(n*1000)/1000;
const wrap=x=>Math.atan2(Math.sin(x),Math.cos(x));
function point(route,at) {
  let row=route.segments[0];for(const r of route.segments){if(r.station<=at)row=r;else break}
  const [x,z]=row.a,dx=row.b[0]-x,dz=row.b[1]-z;
  const f=(at-row.station)/Math.hypot(dx,dz);
  return {x:x+dx*f,z:z+dz*f,heading:Math.atan2(-dx,-dz),row:row.row};
}
function closest(route,p){
  let best={distance:Infinity};
  for(const r of route.segments){
    const [x,z]=r.a,dx=r.b[0]-x,dz=r.b[1]-z,span=Math.hypot(dx,dz);
    const f=Math.min(1,Math.max(0,((p.x-x)*dx+(p.z-z)*dz)/(span*span)));
    const distance=Math.hypot(x+dx*f-p.x,z+dz*f-p.z);
    if(distance<best.distance)best={station:r.station+f*span,distance,row:r.row,way:r.way};
  }
  return best;
}

async function startMetrics(page){
  await page.evaluate(()=>{
    const b=__hoBridge.state,e=b.explorer,c=e.miniEV;
    if(b.mode!=='motor'||c!==e.car||!e.driving||!c.occupied)throw Error('MOTOR is not occupied');
    const values=window.__realRun={t0:performance.now(),frames:0,metres:0,missingGround:0,missingBuildingSignal:0,
      missingCollision:0,notNear:0,discontinuities:0,background:0,peakResident:0,peakInflight:0,heap:0,top:0,
      startedWith:c.odometer,tripStart:c.trip,collisionsAtStart:c.collisions,tiles:[],abnormal:[],dt:[],running:true};
    let x=c.position.x,z=c.position.z,prev=values.t0,last=null;
    values.off=__hoBridge.on('frame',()=>{
      if(!values.running)return;
      const now=performance.now(),dt=now-prev;prev=now;
      const current=__hoBridge.state,s=e.streetBikeFeed();
      const dx=c.position.x-x,dz=c.position.z-z,step=Math.hypot(dx,dz);
      x=c.position.x;z=c.position.z;
      if(current.mode!=='motor'||e.transit.active||!e.driving||!c.occupied||s.destination||e.simulationPaused||e.overlay||
          step>Math.max(3,Math.min(15,dt*.055+.5))){
        values.discontinuities++;
        if(values.abnormal.length<12)values.abnormal.push([Math.round(now-values.t0),current.mode,step,!!s.destination,e.simulationPaused]);
        return;
      }
      values.metres+=step;values.frames++;values.dt.push(Math.round(dt*10));
      const key=Math.floor(x/1000)+'_'+Math.floor(z/1000);
      if(key!==last){
        last=key;values.tiles.push({key,t:Math.round(now-values.t0),m:values.metres,ready:s.shows(key),
          lod:s.tiles.get(key)?.lod,collider:s.collision.hasTile(key),ground:s.drawsGround(key)});
      }
      values.missingGround+=Number(!s.drawsGround(key));
      values.missingBuildingSignal+=Number(!s.shows(key));
      values.missingCollision+=Number(!s.collision.hasTile(key));
      values.notNear+=Number(s.tiles.get(key)?.lod!=='near');
      values.background+=Number(document.hidden);
      values.peakResident=Math.max(values.peakResident,s.stats.residentBytes);
      values.peakInflight=Math.max(values.peakInflight,s.stats.inflightBytes);
      values.heap=Math.max(values.heap,performance.memory?.usedJSHeapSize||0);
      values.top=Math.max(values.top,current.speed);
    });
  });
}
async function read(page) {
  return page.evaluate(()=>{
    const b=__hoBridge.state,e=b.explorer,c=e.miniEV,s=e.streetBikeFeed(),v=window.__realRun;
    return {ms:performance.now()-v.t0,mode:b.mode,x:c.position.x,z:c.position.z,y:c.position.y,yaw:c.yaw,
      speed:b.speed,rate:c.r,steer:c.controls.steer,trip:c.trip-v.tripStart,odometer:c.odometer-v.startedWith,
      collisions:c.collisions-v.collisionsAtStart,dist:v.metres,bad:v.discontinuities,hidden:v.background,ground:v.missingGround,
      missing:v.missingBuildingSignal,missingCollision:v.missingCollision,frames:v.frames,waypoints:v.tiles.length,
      tileErrors:s.stats.errors,pressure:s.stats.memoryPressure,
      controllerError:window.__hoDriveInput?.error,completed:window.__hoDriveInput?.finished};
  });
}
async function endMetrics(page) {
  return page.evaluate(()=>{
    const v=window.__realRun;
    v.running=false;v.off?.();
    const {off,dt,...record}=v;
    const sorted=[...dt].sort((a,b)=>a-b);
    const qt=f=>sorted[Math.ceil(f*sorted.length)-1]/10;
    return {...record,elapsedMs:performance.now()-v.t0,frameMs:{p50:qt(.5),p95:qt(.95),p99:qt(.99),max:qt(1)},
      dtsInTenthsMs:dt,horizon:window.hainanHorizon?.snapshot()};
  });
}
async function run(port,out,route,distance){
  const client=await open(port,out,{horizon:process.env.HORIZON!=='0',video:process.env.CAPTURE==='1'});
  const {page,wait,report,save,shot}=client;
  const origin=Number(process.env.START_M||44),start=point(route,origin),speed=Number(process.env.SPEED||43);
  if(!(route.revision==='648759104e4518b8' && Number.isFinite(speed) && speed>0 && speed<106 &&
      distance>0 && origin>=0 && origin+distance<route.length-30)){
    await client.close()
    throw Error('Invalid route, station or speed')
  }
  const held=new Set(),cmd=async(k,use)=>{
    if(use&&!held.has(k)){await page.keyboard.down(k);held.add(k)}
    if(!use&&held.has(k)){await page.keyboard.up(k);held.delete(k)}
  };
  const allUp=async()=>{for(const k of held)await cmd(k,false)};
  let active=false;
  try{
    if(port==='pages')report.build=await page.locator('#hainan-icons-control small').textContent().catch(()=>null)
    report.route={name:route.name,origin,target:distance,revision:route.revision,kmh:speed};
    await stage(client,{x:start.x+3,z:start.z-1.75});
    if(process.env.NATIVE_CYCLE!=='1'){
      await page.evaluate(()=>{hainan.environment.setDisplayHourOverride(15);hainan.environment.setWeather('clear',true)});
    }
    const boardState=await board(client,start.heading);
    await startMetrics(page);active=true;
    const begin=closest(route,boardState.pose);report.start=begin;
    const perFrame=process.env.DRIVE_INPUT==='frame'
    report.input=perFrame?'automated frame keyboard events':'Playwright key events'
    if(perFrame)await startInput(page,route,speed,distance)
    let next=0,stopped=0,nextShot=190,prevTime=0,priorYaw=boardState.pose.bodyYaw,yawRate=0,throttle=true;
    let last,progress=0,shoot=0;
    while(true){
      const p=await read(page),near=closest(route,p);
      const dt=Math.max(.01,Math.min(.25,(p.ms-prevTime)/1000));
      yawRate=.36*yawRate+.64*wrap(p.yaw-priorYaw)/dt;priorYaw=p.yaw;prevTime=p.ms;
      progress=near.station-begin.station;
      const ahead=Math.min(30,Math.max(6,p.speed*.36));
      const target=point(route,near.station+ahead);
      const error=wrap(Math.atan2(p.x-target.x,p.z-target.z)-p.yaw);
      const control=error-yawRate*.19;
      const sample={...p,...near,progress,error,control,yawRate};
      last=sample;
      if(p.ms>=next){
        next=p.ms+500;
        report.records.push(Object.fromEntries(Object.entries(sample).map(([k,v])=>[k,typeof v==='number'?round(v):v])));
        if(report.records.length%10===1){
          console.log('progress',Math.floor(p.ms/1000),round(progress),round(p.speed),round(near.distance),p.bad,p.collisions,p.waypoints);
          save();
        }
      }
      if(p.mode!=='motor'||p.bad||p.hidden||p.missingCollision||p.tileErrors)throw Error('Driving continuity lost: '+JSON.stringify(sample));
      if(p.controllerError)throw Error(p.controllerError)
      if(perFrame?p.completed:(progress>distance && p.dist>distance))break;
      if(near.distance>6.3 || Math.abs(error)>1.2)throw Error('Off route: '+JSON.stringify(sample));
      if(p.speed<1&&p.ms>2500)stopped+=dt;else stopped=0;
      if(stopped>3||p.ms>Math.max(30000, distance*245))throw Error('Stalled: '+JSON.stringify(sample));
      if(perFrame){
        if(progress>nextShot && Math.abs(error)<.025){
          await shot('driving-'+String(++shoot).padStart(2,'0'))
          nextShot=progress+3000
        }
        await wait(180)
        continue
      }
      if(p.speed>speed+.3)throttle=false;
      if(p.speed<speed-1.6)throttle=true;
      await cmd('w',throttle);
      const limit=p.speed<6?.058:.017;
      await cmd('a',control>limit);await cmd('d',control< -limit);
      if(progress>nextShot && Math.abs(control)<.015){
        await allUp();await shot('driving-'+String(++shoot).padStart(2,'0'));
        nextShot=progress+1200;
      }
      await wait(38);
    }
    report.last=last;
    await allUp();await cmd('Space',true);
    await page.waitForFunction(()=>Math.abs(__hoBridge.state.speed)<.4,null,{timeout:10000});
    if(perFrame)report.inputSummary=await stopInput(page)
    await cmd('Space',false);report.stop=await read(page);
    report.metrics=await endMetrics(page);active=false;save();await shot('finish');
    assert.ok(report.metrics.discontinuities===0 && report.metrics.background===0 && report.metrics.missingCollision===0);
    assert.ok(report.stop.odometer*1000>=distance*.96,'odometer discrepancy');
    await exit(client);
    if(report.entry)assert.deepEqual(report.outside,[])
    assert.equal(report.errors.length+report.http.length,0);
    console.log('finished',report.stop);
  } catch(e) {
    await allUp().catch(()=>{});report.error=e.message;
    if(!page.isClosed())report.inputSummary=await stopInput(page).catch(()=>null)
    if(active&&!page.isClosed()){report.last=await read(page).catch(()=>null);report.metrics=await endMetrics(page).catch(()=>null)}
    await shot('drive-stop').catch(()=>{});throw e;
  }finally{
    if(report.metrics){
      fs.writeFileSync(path.join(client.out,'frames.json'),JSON.stringify(report.metrics.dtsInTenthsMs));
      delete report.metrics.dtsInTenthsMs;
    }
    await client.close();
  }
}
module.exports={point,closest,read,startMetrics,endMetrics};
if(require.main===module)run(process.argv[2]==='pages'?'pages':+process.argv[2],process.argv[3],JSON.parse(fs.readFileSync(process.argv[4])),+process.argv[5])
  .catch(e=>{console.error(e);process.exitCode=1});
