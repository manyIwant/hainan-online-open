// 阿海车行桥头店：路边一间门面房，和手机里的一页。走到柜台前按 F（客户端自己的互动键），挑一台，车就叫到身边。
import {page, esc} from '../../interface/civitas/views.js';
import {put, arrows} from '../../interface/citizen/live.js';
import {icon} from '../../interface/client/icons.js';
import {carName} from '../../interface/client/names.js';
import {unpack} from './bridge.js';
export const atShop = (p, s) => !!(p && s) && Math.hypot(p.x - s.x, p.z - s.z) < s.r;
/** 柜台前那个点，和站得够不够近 */
export const counter = (s) => { const [x, z] = place(s)(...s.desk); return {x, z}; };
export const atCounter = (p, s) => { const c = counter(s); return !!p && Math.hypot(p.x - c.x, p.z - c.z) < 1.8; };
/** 领完转过身朝着街：客户端把车停在镜头正前方，车就开到店门口，不会停到墙背后去 */
export function faceStreet(e, s) { const p = e?.player; if (!p || !atCounter(p.position, s)) return false; const x = Math.sin(s.yaw), z = Math.cos(s.yaw); e.thirdPerson.yaw = Math.atan2(-x, -z); p.faceTowards?.(x, z); return true; }
/** 车头也朝街。客户端叫来的车一律朝同一个方向，在这里正好对着店里；趁它还在“送达”那几秒没露面，用车自己的 reset 原地转过来。转好了返回 true */
export function park(e, s) {
  const v = e?.garage && [e.scooter, ...e.cars].find((c) => c && e.garage.isPresenting(c)); if (!v) return false; const c = counter(s), at = [v.position.x, v.position.z], y = e.player.position.y, yaw = Math.atan2(-Math.sin(s.yaw), -Math.cos(s.yaw));
  if (Math.hypot(at[0] - c.x, at[1] - c.z) < 9) v === e.scooter ? v.reset(at, y, yaw) : v.reset(at, yaw, y); return true;
}
/** 站在柜台跟前时，给客户端的互动清单添一项。形状是它自己的（和敲门、和人说话同一种） */
export const target = (shop, mine, at, use) => ({id: 'firstday:shop', at: (({x, z}) => new at.constructor(x, at.y, z))(counter(shop)), height: 1.1, radius: .8, prompt: {title: shop.name, detail: mine ? '叫我的车' : '领一台车'}, use});

/** 手机里那一页。约定和“今天”一样：mount / unmount / back / badge / tick */
export function createShopPage({shop, fleet, picture, hour = () => null, showing = () => true, close, home, onClaim, turn = () => {}}) {
  let root = null, said = '';
  const fact = (o) => (o.stats ?? []).slice(0, 2).map(([k, v]) => `<div><dt>${esc(k)}</dt><dd>${esc(v)}</dd></div>`).join('');
  const card = (o, mine) => `<article class="fd-bike">${picture(o) ? `<img alt="" loading="lazy" src="${esc(picture(o))}">` : `<span class="hc-no">${icon('bike', 'u')}</span>`}<div><b>${esc(carName(o.name))}</b><dl>${fact(o)}</dl><button type="button" class="cv-b ${mine ? 'cv-b-soft' : 'cv-b-main'}" data-fs="${mine ? 'bring' : 'claim'}" data-id="${esc(o.id)}">${mine ? '叫到身边' : '领这台'}</button></div></article>`;
  function html() {
    const m = fleet.mine, o = m && fleet.find(m.id);
    if (o) return page(shop.name, '你的车', `${card(o, true)}<p class="hc-say">${said || '钥匙在你手机里，哪儿都能叫过来。'}</p>`, {back: '主屏', kind: 'shop', key: 'mine'});
    const l = fleet.offers();
    return page(shop.name, l.length ? '新市民可以领一台' : '今天没有车', `<p class="hc-say">${esc(shop.hello)}</p>${l.map((q) => card(q, false)).join('') || '<p class="cv-none">车库还没准备好，过一会儿再来。</p>'}`, {back: '主屏', kind: 'shop', key: 'offers'});
  }
  const letGo = () => { if (!root) return; root.removeEventListener('click', click); root.removeEventListener('keydown', key); root = null; }, mine = () => { if (root && !showing()) letGo(); return !!root; };
  const click = (e) => {
    if (!mine()) return; const b = e.target.closest?.('[data-fs],[data-cv="back"],[data-cv="close"]'); if (!b) return; e.preventDefault(); e.stopPropagation();
    if (b.dataset.cv === 'back') return home(); if (b.dataset.cv) return close();
    if (b.dataset.fs === 'claim') { const r = fleet.claim(b.dataset.id, hour()); if (r.ok) onClaim(r.mine); else return put(root, html()); }
    close(); turn(); Promise.resolve(fleet.bring()).catch((x) => console.warn('车没有叫来', x));
  };
  const key = (e) => { if (mine() && arrows(e, root)) { e.preventDefault(); e.stopPropagation(); } };
  const app = {
    mount(node) { if (root === node) return app.tick(); app.unmount(); root = node; root.classList.add('cv'); root.dataset.shell = 'phone'; root.addEventListener('click', click); root.addEventListener('keydown', key); put(root, html()); root.querySelector('[data-fs]')?.focus({preventScroll: true}); },
    unmount() { if (!root) return; root.removeEventListener('click', click); root.removeEventListener('keydown', key); root.classList.remove('cv'); delete root.dataset.shell; root._h = null; root.replaceChildren(); root = null; },
    back: () => false, badge: () => 0, tick() { if (mine()) put(root, html()); },
  };
  return app;
}

/** 模型和贴图都由 tools/build_dealer.py 画好：房子一次绘制，车一次，夜里地上的光一次 */
export async function fetchDealer(base = new URL('../assets/', import.meta.url)) {
  const get = async (n) => { const r = await fetch(new URL(n, base)); if (!r.ok) throw new Error(`${n} ${r.status}`); return r; };
  const [head, bin, ...pictures] = await Promise.all([get('dealer.json').then((r) => r.json()), get('dealer.bin').then((r) => r.arrayBuffer()), ...['dealer.webp', 'dealer-light.webp'].map(async (n) => { const b = await createImageBitmap(await (await get(n)).blob()), c = document.createElement('canvas'); c.width = b.width; c.height = b.height; c.getContext('2d').drawImage(b, 0, 0); return c; })]);
  return {parts: unpack(head, bin).shop, size: head.size, pictures};
}
/** 门面在自己的坐标里：x 向右，z 朝街。返回世界坐标 */
export const place = (s) => { const co = Math.cos(s.yaw), si = Math.sin(s.yaw); return (x, z) => [s.x + x * co + z * si, s.z - x * si + z * co]; };
/** 走不进去的地方：两侧和后面的墙、柱子、柜台、货架、修着的车、门口两排车。[左, 后, 右, 前, 高] */
export const SOLID = [[-4.25, -5, -4, 0, 4.2], [4, -5, 4.25, 0, 4.2], [-4.2, -5.1, 4.2, -4.4, 4.2], [-.2, -.3, .2, 0, 2.9], [-4.2, -.3, -3.84, 0, 2.9], [3.84, -.3, 4.2, 0, 2.9], [-3.5, -1.48, -1.5, -.84, 1.08], [1.1, -2.9, 2.95, -1.5, 1.1], [3.25, -1.3, 4, -.6, .7], [.25, 1.55, 4.45, 3.2, 1.05], [-6.6, .75, -4.95, 2.3, 1.05]];

export function createDealer({shop, load = fetchDealer, warn = console.warn}) {
  let world = null, data = null, asked = false, group = null, mats = null, night = -1;
  function build() {
    const {mats: native, group: root, colliders} = world.landmarks; let Mesh = null, page = null; for (const l of world.streamer.batches.pages.values()) if (l[0]) { page = l[0]; break; } world.group.traverse((o) => { if (!Mesh && o.isMesh && !o.isInstancedMesh && !o.isBatchedMesh && !o.isSkinnedMesh) Mesh = o.constructor; });
    const Texture = native?.rbConcrete?.map?.constructor; if (!Mesh || !page || !Texture) return false;
    const Geometry = page.geometry.constructor, Attribute = page.geometry.index.constructor, Plain = native.rbCableWhite.constructor;
    const [map, emissiveMap] = data.pictures.map((c) => { const t = new Texture(c); t.colorSpace = 'srgb'; t.anisotropy = 8; t.needsUpdate = true; return t; }), lit = {emissive: 0xffffff, emissiveMap, emissiveIntensity: 0};
    mats = {house: new Plain({map, roughness: .82, ...lit}), bikes: new Plain({map, roughness: .42, metalness: .08, ...lit}), pool: new Plain({color: 0, roughness: 1, transparent: true, blending: 2, depthWrite: false, ...lit})};
    group = new root.constructor(); group.name = '阿海车行'; group.position.set(shop.x, shop.y, shop.z); group.rotation.y = shop.yaw;
    for (const [name, d] of Object.entries(data.parts)) { const g = new Geometry(); g.setAttribute('position', new Attribute(d.position, 3)); g.setAttribute('normal', new Attribute(d.normal, 3)); g.setAttribute('uv', new Attribute(d.uv, 2)); g.setIndex(new Attribute(d.index, 1)); g.computeBoundingSphere(); const m = new Mesh(g, mats[name]); m.name = `阿海车行 ${name}`; m.castShadow = m.receiveShadow = name !== 'pool'; group.add(m); }
    root.add(group); group.updateMatrixWorld(true); const at = place(shop); for (const [x0, z0, x1, z1, h] of SOLID) colliders.push({ring: [at(x0, z0), at(x1, z0), at(x1, z1), at(x0, z1)], base: shop.y - .5, height: shop.y + h}); world.landmarks.physicsRevision++;
    return self.ready = true;
  }
  const self = {ready: false, tick, stats: () => group && ({ready: self.ready, night, shown: group.children.filter((m) => m.visible).map((m) => [m.name, m.geometry.index.count / 3])})};
  /** 每帧：600 米内才取文件，车 90 米外不画；灯跟着客户端夜里的泛光灯开关走，白天店里也留一点灯 */
  function tick(w, camera) {
    if (!w?.landmarks?.mats || !camera) return; if (world !== w) { world = w; self.ready = false; group = null; }
    const p = camera.position, d = Math.hypot(p.x - shop.x, p.z - shop.z); if (d > 600) { if (group) group.visible = false; return; }
    if (!data) { if (!asked) { asked = true; load().then((v) => { data = v; }).catch((e) => warn('车行没有搭起来', e)); } return; }
    if (!self.ready) { try { if (!build()) return; } catch (e) { warn('车行没有搭起来', e); data = null; return; } }
    if (!group) return; group.visible = true; group.children[1].visible = d < 90; const e = w.landmarks.mats.rbFloodCool?.emissive?.g ?? 0; if (e === night) return; night = e; const n = Math.min(1, e / shop.full);
    mats.house.emissiveIntensity = .16 + 1.0 * n; mats.bikes.emissiveIntensity = .1 + .8 * n; mats.pool.emissiveIntensity = .42 * n; group.children[2].visible = n > .02;
  }
  return self;
}
