// 领车：车行里挑一台，记在谁名下。只有规则和账，不碰页面。
// 车从哪来：客户端车库里已经能开的那些车，一台都不新造，锁着的不拿出来。
// 账记在哪由 store 决定：现在是这台电脑（localFleet），以后换成账号的，形状不变（docs/01-接口契约.md 第八节）。
const KEY = 'hainan.firstday.vehicle/1';
export const localFleet = (storage) => ({
  load() { try { return JSON.parse(storage?.getItem(KEY) ?? 'null'); } catch { return null; } },
  save(doc) { try { storage?.setItem(KEY, JSON.stringify(doc)); } catch { /* 存不下就只在这一局里记着 */ } },
});

/** garage()：客户端的车库对象；want：想摆出来的车，按先后 */
export function createFleet({store, garage, want, now = () => Date.now()}) {
  const got = store.load(); let mine = got?.v === 1 && typeof got.id === 'string' ? got : null;
  const open = () => (garage()?.visible() ?? []).filter((o) => o.kind && !garage().lock(o));
  const api = {
    get mine() { return mine; },
    /** 摆出来的车：先按 want 找，不够三台就从别的两轮车里补 */
    offers() { const all = open(), out = want.map((id) => all.find((o) => o.id === id)).filter(Boolean); for (const o of all) if (out.length < 3 && o.category === 'two' && !out.includes(o)) out.push(o); return out.slice(0, 3); },
    find: (id) => open().find((o) => o.id === id) ?? null,
    /** 领一台。领过了就不再领第二台 */
    claim(id, hour = null) { if (mine) return {ok: false, why: 'claimed', mine}; const o = api.find(id); if (!o) return {ok: false, why: 'gone'}; mine = {v: 1, id: o.id, at: now(), hour}; store.save(mine); return {ok: true, mine}; },
    /** 叫到身边：走车库自己的 summon，叫不来它会自己说为什么 */
    async bring() { const o = mine && api.find(mine.id); return !!o && !!await garage().ports.summon(o.kind); },
  };
  return api;
}
