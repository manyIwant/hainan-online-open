// Run before the native entry, just as the signed Mac launcher's URL does.
(() => {
  const url = new URL(location.href)
  for (const key of [...url.searchParams.keys()]) {
    if (!['renderer', 'horizon', 'view', 'lang', 'adaptive', 'bike', 'lead', 'revision', 'spatial'].includes(key))
      url.searchParams.delete(key)
  }
  url.searchParams.set('localPlay', 'nanning') // 8815 world key. Geography comes from the Haikou index.
  url.searchParams.set('review', '1')
  url.searchParams.set('gov', '0')
  if (!url.searchParams.has('adaptive')) url.searchParams.set('adaptive', 'off')
  history.replaceState(history.state, '', url)
  const root = document.documentElement
  const fail = () => {
    if (document.querySelector('#start:not(:disabled)')) return
    root.classList.add('boot-failed')
  }
  addEventListener('error', e => {
    if (e.target instanceof HTMLScriptElement) fail()
  }, true)
  addEventListener('DOMContentLoaded', () => {
    const loading = document.getElementById('web-loading')
    function refresh() {
      if (document.getElementById('ho-loading') || document.getElementById('start')) {
        loading.hidden = true
        observer.disconnect()
      }
    }
    const observer = new MutationObserver(refresh)
    observer.observe(document.body, {childList:true, subtree:true})
    refresh()
  })
})()
