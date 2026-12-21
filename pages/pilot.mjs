// A portal remains pedestrian-only and is never counted as travelled distance.
export function pilotButtons({state,controls,button,details,status,summary}) {
  const flag=new URLSearchParams(location.search).get('spatial')
  if(!['1','0'].includes(flag))return
  summary.textContent=flag==='1'?'三片实验 · 8815':'原版对照 · 8815'
  const label=document.createElement('small')
  label.textContent='步行状态下可切换片区。请等地面和建筑加载完成。'
  details.append(label)
  const sites=[
    ['府城',-3661.15,3219],
    ['海甸岛',-5432,-3601.7],
    ['世纪大桥片区',-7369.4,-2135.6]
  ]
  for(const [name,x,z] of sites)button(name,async()=>{
    const b=state(),e=b?.explorer
    if(!e?.playing||b.mode!=='pedestrian'||e.driving||e.inVehicleTransition||
      e.overlay||e.photoMode||e.simulationPaused||e.transit?.active||controls.busy)
      throw Error('请进入漫游，下车并关闭菜单')
    const spot=e.collision.safeSpawn([x,z])
    if(!spot?.every(Number.isFinite)||Math.hypot(x-spot[0],z-spot[1])>70)throw Error('未找到安全落点')
    controls.busy=true
    try {
      status('正前往'+name+'…')
      await e.travel(spot,'portal')
      e.skipArrival?.()
      status('已定位至'+name+'。')
      details.open=false
    } finally {controls.busy=false}
  })
}
