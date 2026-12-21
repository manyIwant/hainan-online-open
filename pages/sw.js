// Project-scoped, same-origin GET transport. No account, navigation or storage operations.
const table = /* BUNDLE_TABLE */{}
const base = new URL(self.registration.scope)
const inFlight = new Map()
const cooldown = new Map()
const delay = ms => new Promise(resolve => setTimeout(resolve, ms))
self.addEventListener('install', event => event.waitUntil(self.skipWaiting()))
self.addEventListener('activate', event => event.waitUntil(self.clients.claim()))

async function download(request) {
  for (let attempt = 0; ; ++attempt) {
    try {
      const response = await fetch(request)
      if (attempt >= 2 || (response.status !== 429 && response.status < 500)) return response
      await response.body?.cancel()
    } catch (error) {
      if (attempt >= 2 || request.signal?.aborted) throw error
    }
    await delay(240 * (1 << attempt))
  }
}

async function readBundle(digest, compressed) {
  const url = new URL('bundles/' + digest + '.pack', base)
  const response = await download(new Request(url, {mode:'same-origin', redirect:'error', cache:'force-cache'}))
  if (!response.ok) throw Error('bundle '+response.status)
  const raw = await response.arrayBuffer()
  const hash = new Uint8Array(await crypto.subtle.digest('SHA-256', raw))
  if (Array.from(hash, x => x.toString(16).padStart(2,'0')).join('') !== digest) throw Error('bundle digest')
  if (!compressed) return raw
  return new Response(new Blob([raw]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer()
}

async function resolveAsset(request, key, descriptor) {
  const [digest, offset, length] = descriptor
  const image = key.endsWith('.webp')
  if ((cooldown.get(digest) || 0) > Date.now() || (!image && !self.DecompressionStream)) return download(request)
  let job = inFlight.get(digest)
  if (!job) {
    job = readBundle(digest, !image)
    inFlight.set(digest, job)
    // Bound temporary RAM even when workers stay active for a long drive.
    setTimeout(() => inFlight.delete(digest), 60000)
  }
  try {
    const pack = await job
    if (offset < 0 || length < 1 || offset + length > pack.byteLength) throw Error('invalid bundle slice')
    const mime = image ? 'image/webp' : key.endsWith('.css') ? 'text/css' : 'text/javascript'
    return new Response(pack.slice(offset, offset + length), {headers:{
      'Content-Type':mime, 'Content-Length':String(length), 'X-8815-Bundle':digest.slice(0,12)
    }})
  } catch {
    cooldown.set(digest, Date.now() + 60000)
    return download(request)
  }
}

self.addEventListener('fetch', event => {
  const request = event.request
  if (request.method !== 'GET' || request.mode === 'navigate' || request.headers.has('range')) return
  const url = new URL(request.url)
  if (url.origin !== base.origin || !url.pathname.startsWith(base.pathname)) return
  const key = url.pathname.slice(base.pathname.length)
  if (!/^(assets|native|city|haikou-ui|__icons|__genesis|ui|fonts|audio|models|garage)\//.test(key)) return
  const descriptor = !url.search && table[key]
  event.respondWith(descriptor ? resolveAsset(request, key, descriptor) : download(request))
})
