// Never parent the shared instancing pools to a tile. An acquired cell can
// spend multiple frames in a detached tile before that tile enters the scene.
let pendingScene = false
function requestScene() {
  if (pendingScene || !cells.size) return
  pendingScene = true
  requestAnimationFrame(() => {
    pendingScene = false
    if (!cells.size) return
    for (const cell of cells.keys()) {
      let root = cell
      while (root.parent) root = root.parent
      if (!root.isScene) continue
      if (group.parent !== root) {
        root.add(group)
        dirty = true
      }
      return
    }
    requestScene()
  })
}
