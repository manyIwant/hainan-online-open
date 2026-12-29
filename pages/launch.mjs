// The no-worker path loads the same single-player engine and resources directly.
async function transport() {
  if (!('serviceWorker' in navigator)) return
  const sw = navigator.serviceWorker
  await sw.register('./sw.js', {scope:'./',updateViaCache:'none'})
  if (sw.controller) return
  await new Promise(resolve => {
    sw.addEventListener('controllerchange', resolve, {once:true})
    if (sw.controller) resolve()
  })
}
try {
  await Promise.race([
    transport().catch(() => {}),
    new Promise(resolve => setTimeout(resolve, 3500))
  ])
  const scripts = Array.from(document.querySelectorAll('script[data-engine-src]'), tag => tag.dataset.engineSrc)
  await import(scripts[0]) // Install the existing Haikou UI bridge ahead of siteEntry.
  await Promise.all(scripts.slice(1).map(path => import(path)))
} catch (error) {
  document.documentElement.classList.add('boot-failed')
  console.error('8815 模块加载失败', error)
}
