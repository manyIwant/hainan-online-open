// The host can retire a material or a geometry from a later draw in the
// same pass. Invalidate the backend lookup immediately, but let all open
// command encoders submit before destroying the underlying GPUBuffer.
// Nested shadow renders and post passes share the outer render's lifetime.
function hnRetireBuffer(backend, buffer) {
  const pending = backend.hnRetired
  if (pending) pending.push(buffer)
  else buffer.destroy()
}

function hnRender(renderer, scene, camera, output) {
  const backend = renderer.backend
  if (!backend.isWebGPUBackend || backend.hnRetired) {
    return renderer.hnRenderScene(scene, camera, output)
  }
  const pending = backend.hnFreeList ??= []
  backend.hnRetired = pending
  try {
    return renderer.hnRenderScene(scene, camera, output)
  } finally {
    backend.hnRetired = null
    // GPUQueue.submit is synchronous. Destruction after submission is
    // safe and doesn't stall the CPU waiting for the GPU to finish.
    for (const buffer of pending) buffer.destroy()
    pending.length = 0
  }
}
