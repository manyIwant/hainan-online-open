// Fixed-site inspection only. Never credited toward player travel.
'use strict';
const {open}=require('./native.cjs'),fs=require('node:fs');
const {wgs,lonlat}=require('../8815/bundle/runtime/core.mjs');

async function inspect(client,row) {
  const {page,report,shot,wait}=client;
  if(row.crs && row.crs!=='WGS84')throw Error('Supply a reviewed WGS84 observation');
  const [x,z]=row.lonlat?wgs(row.lonlat):[row.x,row.z];
  const key=Math.floor(x/1000)+'_'+Math.floor(z/1000);
  if(![x,z,row.bearing,row.pitch,row.height,row.fov,row.hour].every(Number.isFinite) ||
    row.fov<=0 || row.fov>=150 || row.height<0 || row.height>400 || Math.abs(row.pitch)>90)throw Error('Bad observation');
  await page.bringToFront();
  await page.waitForFunction(()=>{const e=__hoBridge.state.explorer;return !e.overlay&&!e.simulationPaused&&!e.inVehicleTransition&&!document.hidden});
  const t=Date.now();
  await page.evaluate(async({x,z})=>{
    const b=__hoBridge.state,e=b.explorer;
    if(b.mode!=='pedestrian'||e.overlay||e.inVehicleTransition||e.simulationPaused)throw Error('Not free to position');
    const dest=e.collision.safeSpawn([x,z]);
    if(!dest?.every(Number.isFinite)||Math.hypot(dest[0]-x,dest[1]-z)>150)throw Error('Invalid travel approach');
    await e.travel(dest,'portal');e.skipArrival?.();
  },{x,z});
  const ready=await page.waitForFunction(key=>{
    const stream=__hoBridge.state.explorer.streetBikeFeed?.();
    return stream?.shows(key) && stream?.drawsGround(key) && stream.collision.hasTile(key);
  },key,{timeout:13000}).then(()=>true,()=>false);
  const latency=Date.now()-t;
  const setup=await page.evaluate(({x,z,row})=>{
    const {environment:env,camera:c}=hainan;
    let collision=__hoBridge.state.explorer.collision;
    for(let i=0;i<8 && collision.target;i++)collision=collision.target;
    const terrain=collision.terrain.heightAt(x,z), y=row.eyeY??(terrain+row.height);
    if(!Number.isFinite(y)||document.hidden)throw Error('No terrain or game in background');
    const yaw=row.bearing*Math.PI/180, pitch=row.pitch*Math.PI/180;
    const old=env.updateWeatherEffects,originalFov=c.fov;
    env.setWeather(row.weather,true);env.setDisplayHourOverride(row.hour);
    const style=document.createElement('style');
    style.textContent='body * {visibility:hidden!important} body canvas#world {visibility:visible!important}';
    document.head.append(style);
    const state=window.__matched={frames:0,restore(){
      env.updateWeatherEffects=old;c.fov=originalFov;c.updateProjectionMatrix();style.remove();delete window.__matched;
    }};
    env.updateWeatherEffects=function(...args){
      const ret=old.apply(this,args);state.frames++;
      c.position.set(x,y,z);
      c.up.set(0,1,0);c.lookAt(x+Math.sin(yaw)*Math.cos(pitch),y+Math.sin(pitch),z-Math.cos(yaw)*Math.cos(pitch));
      c.fov=row.fov;c.updateProjectionMatrix();return ret;
    };
    return {terrain,y};
  },{x,z,row});
  try{
    await page.waitForFunction(()=>window.__matched.frames>=8);
    await wait(Number(process.env.SETTLE_MS||2400));
    const observe=await page.evaluate(key=>{
      const b=__hoBridge.state,e=b.explorer,stream=e.streetBikeFeed(),tile=stream.tiles.get(key);
      const {camera:c,environment:env}=hainan;
      const direction=c.getWorldDirection(c.position.clone());
      const native=document.querySelector('canvas#world');
      return {mode:b.mode,pose:b.pose,visible:!document.hidden,frames:__matched.frames,
        eye:[c.position.x,c.position.y,c.position.z],fov:c.fov,canvas:[native.width,native.height],
        bearing:(360+Math.atan2(direction.x,-direction.z)*180/Math.PI)%360,
        pitch:Math.asin(direction.y)*180/Math.PI,hour:env.displayHours(),weather:env.weatherChoice(),
        showed:stream.shows(key),ground:stream.drawsGround(key),collision:stream.collision.hasTile(key),
        lod:tile?.lod,indexed:stream.tiles.size,errors:stream.stats.errors,
        geometry:tile?.group?.children?.length,iconState:window.projectIcons?.read().map(i=>[i.id,i.state,i.lod])};
    },key);
    if(!observe.visible||observe.frames<1||Math.hypot(x-observe.eye[0],setup.y-observe.eye[1],z-observe.eye[2])>.02||
       Math.abs((observe.bearing-row.bearing+540)%360-180)>.01||Math.abs(observe.pitch-row.pitch)>.01)
      throw Error('Camera drift '+JSON.stringify(observe));
    const record={...row,x,z,lonlat:lonlat([x,z]),key,latency,ready,setup,observe,registered:row.reference?'manual-review':'no-reference'};
    report.records.push(record);
    await shot(row.id);
    console.log(row.id,key,latency,JSON.stringify(observe));
  }finally{await page.evaluate(()=>window.__matched?.restore())}
}
async function run(port,out,sites){
  const client=await open(port,out);
  try{
    const {page,report}=client;
    if(port===8815) await page.evaluate(async()=>{
      const set=await import('/assets/main-DiIRlPxv.js');
      set.eP('high');set.e2({renderResolution:1.25,viewDistance:1.5,detailDistance:1.25,foliageDistance:1.25,shadowDistance:1,shadows:true,reflections:true,shadowQuality:'high',reflectionQuality:'high',cloudQuality:'high',sunShafts:true,frameCap:60,grain:false,speedFx:0});
    });
    for(const row of sites) await inspect(client,row);
    console.log('errors',report.errors.slice(0,5),report.http.slice(0,5),'aborted',report.failures.length);
    if(report.records.some(r=>!r.ready)||report.http.length||report.errors.length)process.exitCode=1;
  }finally{await client.close()}
}
module.exports={inspect};
if(require.main===module)run(+process.argv[2],process.argv[3],process.argv[4]?JSON.parse(fs.readFileSync(process.argv[4])):require('./pilot.json'))
  .catch(e=>{console.error(e);process.exitCode=1});
