// Search with the same provider and cards used for place names. Keep world
// coordinates on the pin. The host's navigate action resolves the road.
const groups = [
  ['附近商店', ['convenience', 'supermarket', 'retail', 'market'], ['身边商店','附近便利店和超市']],
  ['附近加油站', ['fuel'], ['附近加油','最近加油站','附近油站']],
  ['附近充电站', ['charge'], ['附近充电','最近充电站','附近充电桩']]
]
const categories = new Map(groups.flatMap(([label, ids, aliases]) =>
  [label, ...aliases].map(q => [q, ids])))

function nearby(api, q, x, z, limit) {
  const ids = categories.get(q.replace(/\s+/g, ''))
  if (!ids || !Number.isFinite(x) || !Number.isFinite(z)) return null
  return api.getNearbyPlaces([x,z], 15000, ids, {includeHeld:false, limit:Math.min(limit, 20)})
}

function install(browser) {
  const label = browser.input?.closest('.wmap-search')
  if (!label || browser.root.querySelector('[data-iv-nearby]')) return
  const bar = document.createElement('div')
  bar.className = 'wmap-chips'
  bar.dataset.ivNearby = ''
  bar.setAttribute('role','group')
  bar.setAttribute('aria-label','附近地点，15 公里内按距离排列')
  bar.style.cssText = 'flex:none;flex-wrap:nowrap;overflow-x:auto'
  for (const [query] of groups) {
    const b = document.createElement('button')
    b.type = 'button'
    b.textContent = query
    b.style.cssText = 'justify-content:center;flex:1 0 auto;padding-inline:.5em'
    b.title = '15 公里内，最多显示最近的 20 个地点'
    b.addEventListener('click', () => {
      if (browser.selected) browser.hooks.select(null)
      browser.kind = 'all'
      browser.input.value = browser.query === query ? '' : query
      browser.input.dispatchEvent(new Event('input', {bubbles:true}))
      browser.list.scrollTop = 0
    })
    bar.append(b)
  }
  const refresh = browser.refresh
  browser.refresh = function (...args) {
    const result = refresh.apply(this,args)
    bar.hidden = this.activeTab === 'home'
    bar.style.display = bar.hidden ? 'none' : 'flex'
    for (const b of bar.children) b.setAttribute('aria-pressed', String(this.query === b.textContent))
    if (!bar.hidden && categories.has(this.query)) this.listTitle.textContent = '附近 · 15 公里内'
    return result
  }
  label.after(bar)
  browser.refresh()
}

globalThis.__ivCarto = {nearby,install}
