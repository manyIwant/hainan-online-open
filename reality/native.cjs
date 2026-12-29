// Project Reality, local native client regression helpers. No saved browser profile.
'use strict';
const {chromium}=require('playwright');
const fs=require('node:fs'), path=require('node:path');
async function open(port, target, options={}) {
  const web = {staging:'http://127.0.0.1:8831/hainan-online-open/',pages:'https://manyiwant.github.io/hainan-online-open/'};
  if (![8815,8818,8822].includes(port) && !Object.hasOwn(web,port)) throw Error('Unknown preview target');
  const out=path.resolve(target);
  if ((out+'/').startsWith(path.resolve(__dirname,'..')+'/')) throw Error('Store captures outside Git');
  fs.mkdirSync(out,{recursive:true});
  const viewport=options.viewport||{width:1040,height:650};
  const browser=await chromium.launch({headless:false,executablePath:process.env.REALITY_CHROME||undefined});
  const report={port,browser:browser.version(),viewport,start:new Date().toISOString(),errors:[],failures:[],http:[],tiles:[],direct:{},warnings:[],records:[]};
  const context=await browser.newContext({viewport,deviceScaleFactor:options.deviceScaleFactor||1,...(options.video?{recordVideo:{dir:out,size:viewport}}:{})});
  const page=await context.newPage().catch(async e=>{await browser.close();throw e});
  const url=new URL(web[port] || 'http://127.0.0.1:'+port+'/index.html?localPlay=nanning&review=1&gov=0&adaptive=off');
  if(!web[port])url.searchParams.set('horizon',options.horizon?'1':'0');
  if(web[port] && options.spatial!==undefined)url.searchParams.set('spatial',options.spatial?'1':'0');
  const base=web[port]||url.origin+'/';
  if(web[port]){
    report.entry=url.href;
    report.pilot=[];
    report.nativePaths=[];
    report.packed=0;
    report.outside=[];
  }
  const local=u=>u.startsWith(base);
  const safe=u=>local(u)?new URL(u).pathname:'external resource';
  const save=()=>fs.writeFileSync(path.join(out,'run.json'),JSON.stringify(report,null,2)+'\n');
  const consoleError=e=>report.errors.push(String(e).slice(0,200));
  page.on('pageerror',e=>consoleError(e.message)).on('console',m=>{if(m.type()==='error')consoleError(m.text());if(m.type()==='warning' && /院落|生活层|分块|瓦片|地形|失败|地标/.test(m.text()))report.warnings.push(m.text().slice(0,160))})
    .on('requestfailed',r=>report.failures.push([safe(r.url()),r.failure()?.errorText]))
    .on('response',r=>{
       const key=safe(r.url());
       if(web[port] && r.url().startsWith('http')){
         if(r.headers()['x-8815-bundle'])report.packed++;
         if(!local(r.url())) report.outside.push(key);
         else if (!key.includes('/assets/public/'))report.nativePaths.push(key);
       }
       if (key.startsWith('/city/') || key.startsWith('/hainan-online-open/city/'))report.direct[key]=r.status();
       if(r.status()>=400)report.http.push([key,r.status()]);
       if(/\/city\/(tiles|life|styles|compounds|streets)\//.test(key))report.tiles.push([key,r.status(),Date.now()]);
    });
  if(web[port])page.on('console',m=>{
    if(m.text().startsWith('[8815 pilot] '))report.pilot.push(JSON.parse(m.text().slice(13)));
  });
  const wait=t=>page.waitForTimeout(t);
  async function close(){
    const video=page.video();save();
    try{await context.close();if(video){await video.saveAs(path.join(out,'game.webm'));await video.delete()}}
    finally{await browser.close();save()}
  }
  async function shot(name){
    if(!/^[a-zA-Z0-9_-]+$/.test(name))throw Error('Invalid evidence key');
    await page.screenshot({path:path.join(out,name+'.png'),timeout:30000});
    save();
  }
  try{
    await page.goto(url.href,{waitUntil:'domcontentloaded',timeout:60000});
    await page.bringToFront();
    const start=page.getByRole('button',{name:'开始漫游',exact:true});
    await start.click({timeout:web[port]?200000:70000});
    await page.waitForFunction(()=>!!window.__hoBridge?.state?.explorer?.playing && window.hainan?.actors?.car==='ready',null,{timeout:75000});
    await page.bringToFront();
    await page.waitForFunction(()=>{
      const e=__hoBridge.state.explorer;
      return !document.hidden && !e.inVehicleTransition && !e.overlay && !e.simulationPaused;
    },null,{timeout:25000});
    await wait(2200);
    const overlay=await page.evaluate(()=>({open:!!__hoBridge.state.explorer.overlay,
       map:document.body.innerText.includes('CITY MAP') || document.body.innerText.includes('地点地标')}));
    if (overlay.open && overlay.map){
      report.initialMap=true;
      await page.keyboard.press('Escape');
    }
    await page.waitForFunction(()=>{const e=__hoBridge.state.explorer;
      return e.playing&&!e.overlay&&!e.simulationPaused&&!e.transit.active&&!document.hidden;
    },null,{timeout:15000});
    report.ready=await page.evaluate(()=>{
      const b=__hoBridge.state,e=b.explorer;
      return {elapsed:performance.now(),pose:b.pose,playing:e.playing,mode:b.mode,icons:!!window.projectIcons,
       firstPerson:e.firstPersonView,hero:hainan.actors.hero,car:hainan.actors.motor,screen:document.visibilityState,
       labels:document.body.innerText.match(/.{0,14}(?:南宁|NANNING|TinyEV|青秀雨巷).{0,15}/ig)};
    });
    console.log('ready',JSON.stringify(report.ready));save();
    if(port!==8815&&!report.ready.icons)throw Error('R6 missing');
  }catch(e){
    report.error=e.message; await shot('boot-failure').catch(()=>{});await close();throw e;
  }
  return {browser,page,report,shot,close,save,wait,out};
}
module.exports={open};
