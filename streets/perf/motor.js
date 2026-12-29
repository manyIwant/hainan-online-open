// Hand a prepared scene to exactly one controller. A second instance
// needs independent wheel transforms and per-car lamp materials.
const prepared = new Map()
async function loadScene(spec) {
  const {GLTFLoader} = await import('../../assets/GLTFLoader-6nDolQch.js')
  const url = new URL('../../native/' + spec.file, import.meta.url)
  const {scene} = await new GLTFLoader().loadAsync(url.href)
  return scene
}

function prepareDefaults() {
  if (started || new URLSearchParams(location.search).get('assets') === 'original' ||
      navigator.connection?.saveData) return
  for (const slot of ['scooter', 'mini-ev']) {
    const spec = fleet[slot]
    const task = loadScene(spec)
    prepared.set(spec, task)
    // A speculative failure must not poison the normal mount path.
    task.catch(() => prepared.delete(spec))
  }
}

let started = false
if (globalThis.requestIdleCallback) requestIdleCallback(prepareDefaults, {timeout: 1200})
else setTimeout(prepareDefaults, 0)
