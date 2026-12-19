/** Original authored landmark models, visual-only integration in the large-area preview. */
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
const base='/assets/scenes/haikou-city/landmarks/';
export async function mountCityLandmarks(scene, world) {
  const loader=new GLTFLoader();
  const loaded=await Promise.all((world.landmarks||[]).map(async meta=>{
    const models=await Promise.all([loader.loadAsync(base+meta.near),loader.loadAsync(base+meta.far)]);
    const nodes=models.map((m,i)=>{
      const obj=m.scene;
      obj.name='City landmark '+meta.id+(i?' far':' near');
      obj.position.set(meta.x,meta.y,meta.z);
      obj.traverse(n=>{if(n.isMesh){n.castShadow=false;n.receiveShadow=true;}});
      obj.visible=false;scene.add(obj);return obj;
    });
    return {meta,nodes};
  }));
  return {loaded,update(camera){for(const {meta,nodes} of loaded){
    const d=Math.hypot(camera.position.x-meta.x,camera.position.z-meta.z);
    nodes[0].visible=d<meta.nearRadius;
    nodes[1].visible=d>=meta.nearRadius&&d<meta.farRadius;
  }}};
}
