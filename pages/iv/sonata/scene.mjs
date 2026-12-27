// Read the same coordinates and clock that the handset and first-day story use.
export function sceneFor(state={}, fd, ctx) {
  const {pose:p, region, hours, kind, riding, car}=state
  const inside=!!fd?.scenes?.inside?.()
  const playing=!!ctx?.explore?.playing
  const busy=/商场|商圈|广场|商业|国贸|商贸|明珠|步行街|购物|商厦/.test(region?.name)
  const shore=fd?.home?.shore
  const coast=!!(p && ((p.x>-8080 && p.x< -7930 && p.z> -3020 && p.z< -1570) ||
    (shore && Math.hypot(p.x-shore.x,p.z-shore.z)<shore.r+60))) ||
    /滨海|世纪大桥|海湾|海滩|海岸|海边|海港|海口湾|海秀港/.test(region?.name)
  const night=Number.isFinite(hours) && (hours>=18.8 || hours<5.8)
  const weather=ctx?.view?.weather?.()
  const rain=playing && (/rain|storm|flood/.test(weather) || ctx?.view?.rainIntensity?.()>.08)
  const speed=Math.min(1,(Number(state.speed)||0)/85)
  const electric=kind==='ride' || car?.energy?.kind==='electric'
  const engine=kind==='car' && !electric
  const vitals=ctx?.explore?.player?.vitals
  const urgent=vitals?.health<=.23*(vitals?.maxHealth??100) || vitals?.knockedOut>0 || (riding && state.speed>132)
  const track=!playing?'title':fd?.film?.playing?'dawn':inside?'home':urgent?'tension':
    rain?'rain':night && riding?'night':/骑楼|中山路|水巷口|博爱北路|得胜沙/.test(region?.name)?'arcade':
    coast?'coast':busy?'shops':/小区|住宅|公寓|社区|花园|家园|新村|宿舍|府城|里巷|海甸|村/.test(region?.name)?'lane':'day'
  return {track,night,rain,speed,coast,playing,inside,riding,engine,electric,busy}
}
