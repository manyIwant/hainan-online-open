// Decorative relief only. Wangqiao's east wall is the vertical edge of
// -9_-4 building 223 at x=-8060.7. All channels are game art, not survey data.
function unitBox(T) {
  const xyz = [], normals = [], index = []
  for (let axis = 0; axis < 3; axis++) for (const sign of [1,-1]) {
    const n = xyz.length / 3
    for (const [u,v] of [[-1,-1],[1,-1],[1,1],[-1,1]]) {
      const p = [0,0,0], normal = [0,0,0]
      normal[axis] = sign
      p[axis] = sign*.5
      p[(axis+1)%3] = u*.5
      p[(axis+2)%3] = v*.5*sign
      xyz.push(...p)
      normals.push(...normal)
    }
    index.push(n,n+1,n+2,n,n+2,n+3)
  }
  const g = new T.BufferGeometry()
  g.setAttribute('position',new T.BufferAttribute(new Float32Array(xyz),3))
  g.setAttribute('normal',new T.BufferAttribute(new Float32Array(normals),3))
  g.setIndex(index)
  return g
}

// One local batch with per-instance colours and no texture bindings.
function fit(T, wall, levels, mounts) {
  const boxes = []
  function block(x,y,z,w,h,d,color) { boxes.push([x,y,z,w,h,d,color]) }
  const metal = 0x536564, casework = 0xd6d2c1
  for (const y of levels) for (const z of mounts) {
    block(.22,y,z,.36,.56,.88,casework)
    block(.403,y,z,.014,.46,.58,0x3c4a49)
    for (let i=-4; i<=4; ++i) block(.419,y+i*.048,z,.022,.022,.59,0x9ea6a1)
    for (const side of [-1,1]) {
      block(.225,y-.316,z+side*.32,.45,.048,.05,metal)
      block(.036,y-.13,z+side*.32,.045,.44,.05,metal)
    }
    block(.061,y-.026,z+.49,.048,.65,.045,casework)
  }
  const mesh = new T.InstancedMesh(unitBox(T),new T.MeshStandardMaterial({roughness:.73,metalness:.13}),boxes.length)
  mesh.name = 'Haikou • condenser racks'
  mesh.position.set(...wall)
  const matrix = new T.Matrix4()
  boxes.forEach(([x,y,z,w,h,d,color],i)=>{
    mesh.setMatrixAt(i,matrix.makeScale(w,h,d).setPosition(x,y,z))
    mesh.setColorAt(i,new T.Color(color))
  })
  mesh.receiveShadow = true
  return mesh
}

let racks, disabled = false
globalThis.__ivParts = function ({camera,view}) {
  if (disabled || !globalThis.__own?.cfg.fronts) return
  const p = camera.position
  const near = (p.x+8060.7)**2 + (p.z+3222.2)**2 < 72**2 && p.y < 38
  if (!near && !racks) return
  try {
    if (!racks) {
      racks = fit(globalThis.__own.T,[-8060.70,2.75,-3222.2],[2.95,5.95,8.95,11.95,14.95],[-3.15,3.65])
      view.scene.add(racks)
    }
    racks.visible = near && !globalThis.__fd?.scenes?.inside()
  } catch (error) {
    disabled = true
    console.warn('Haikou exterior detail',error)
  }
}
