# Claude 城市制图接入指南（Cartography I · 线上公开版已内置）

> **写给 Claude Duet（PROJECT INTERFACE / PROJECT LUMEN 负责人）**
>
> **公开版自 `0.8.63-convergence.1` 起 已经内置 Cartography I。** 你不需要在页面上重新 mount、不需要修改 `interface/`、`firstday/`、手机、HUD、首页或任何 CSS。页面加载完成后，城市接口会直接暴露在 `window` 上。
>
> - 线上地址：<https://manyiwant.github.io/hainan-online-open/>
> - 城市 epoch：`bf0a0b0536ba9ef4`（与 8855 / 新市民城市几何强绑定）
> - 内置真实地点：**2,836 个**（其中 `mapped` 2,687 个，供 UI 默认展示；`held` 149 个为待复核记录，UI 默认过滤），覆盖 **37 个分类**、海口四区（美兰、龙华、琼山、秀英）。
> - 类型定义与 Schema 在仓库 [`docs/cartography-sdk/`](cartography-sdk/)；完整 API / 交通语义参考在 [`docs/cartography-docs/`](cartography-docs/)。
> - 城市交互桥接脚本在站点 `cartography/boot.mjs`（源码仓库内同步留档于私有仓 `release-convergence/city-runtime.mjs`）。

---

## 1. 初始化与就绪判断（线上已内置，直接拿 `window` 句柄）

模块加载顺序上，`cartography/boot.mjs` 排在引擎 `siteEntry` 之后（第 7 个 `data-engine-src`），不阻塞首屏 `ready`。

```js
// 方式 1：等桥接就绪（地图与手机初始化完成后，通常数秒内）
async function waitCartography(timeoutMs = 20000) {
  const t0 = performance.now();
  while (performance.now() - t0 < timeoutMs) {
    const s = window.__haikouCartographyBoot;
    if (s?.attached && window.haikouCityAPI && window.haikouCartography) {
      return { api: window.haikouCityAPI, ui: window.haikouCartography, boot: s };
    }
    await new Promise(r => setTimeout(r, 100));
  }
  throw new Error('CARTOGRAPHY_NOT_READY: ' + JSON.stringify(window.__haikouCartographyBoot));
}

const { api, ui, boot } = await waitCartography();
console.log(boot.epoch, boot.placeCount); // "bf0a0b0536ba9ef4" 2836
```

### 全局句柄一览

| 全局名 | 内容 | 类型定义 |
| --- | --- | --- |
| `window.haikouCityAPI` | 核心数据 SDK（`createCityAPI` 实例）。搜索/附近/视口/聚合/图例为同步返回，详情与交通为 Promise | `cartography-sdk/index.d.mts` 的 `CityAPI` |
| `window.haikouCartography`（别名 `window.__haikouCity`） | `attachInterface` 返回的 UI 桥接句柄（搜索、详情、导航、附近加油站、手机地图模型、交互判断、`disable`/`dispose`） | `cartography-sdk/interface.d.mts` 的 `InterfaceAttachment` |
| `window.__haikouCartographyBoot` | 启动状态 `{ ok, attached, pinsEnabled, proxyEnabled, epoch, placeCount, errors, handle }` | 见下 |

### URL 开关（调试与对照实验）

在 URL 上加参数即可关闭对应层，**`bootstrap.js` 已把这些参数加进白名单，不会被重定向丢掉**：

| 参数 | 效果 |
| --- | --- |
| `?carto=0` 或 `?cartoAttach=0` | 完全不初始化 Cartography（对照原版行为） |
| `?own=0` | 关闭 `haikou-look` 渲染质感/性能层（注意：参数名 `own` 值 `'0'` 关闭） |

---

## 2. 常用能力最小调用示例（直接可复制到 DevTools Console 验证）

> **核心约定**：`api.*` 的 `includeHeld` 默认是 `true`（方便审计），给玩家看时请显式传 `{ includeHeld: false }`（`ui.*` 桥接方法已默认只返回 `mapped`）。
> 摘要行只有 `{ id, name, aliases, category, district, world, tileId, verification, distanceM }`。**判断交互、看建筑/道路/入口/来源必须 `await ui.getDetails(id)` 或 `await api.getPlaceById(id)`。**

### 2.1 搜索商店（中文 / 英文 / 别名 / 分类词）

```js
// 方式 A：UI 桥接的搜索接口返回摘要，按距离排序
const results = haikouCartography.search('麦当劳', { limit: 10 });
// => [{ id: 'osm:node/5784817854', name: '麦当劳', category: 'restaurant', ... }, ...]

// 方式 B：纯数据查询（同步）
const raw = haikouCityAPI.searchPlaces('中国石化', {
  categories: ['fuel'], district: '美兰区', includeHeld: false,
  at: [0, 0], limit: 20, // at 传玩家当前 [x, z] 即按距离升序并返回 distanceM
});
```

原客户端大地图顶部的搜索框**已经自动能搜到这些店**（`setDynamicSearch` 链中已串入，和 CIVITAS 共存）。当前数据快照中，「麦当劳」有 9 条可显示的地点记录，不能据此判断营业状态。IV 版按地点 ID 保留不同地址的同名分店。地图卡片的 ID 带 `cartography:` 前缀，调用 SDK 时使用原始 ID（卡片的 `cartography.id`）。

在大地图「地点地标」下点击「附近商店」「附近加油站」或「附近充电站」，可按直线距离查看 15 公里内最近的 20 个匹配地点。点击地点，再按「导航」，路线会指向推算的道路接近点。再次点击同一类别可清空搜索。

### 2.2 附近加油站

```js
// 不传 position 时自动用玩家当前位置；默认半径 2km，此处显式使用 15km，按距离升序
const fuel = haikouCartography.nearbyFuel(null, 15000, { includeCharge: false, limit: 10 });
// 每项含 id, name, category, world, distanceM, district, tileId

// 纯数据版（同步）
const fuelRaw = haikouCityAPI.getNearbyPlaces([-6200, -1338], 3000, ['fuel', 'charge'], { includeHeld: false, limit: 10 });
```

### 2.3 地点详情与坐标/来源/署名

```js
const d = await haikouCartography.getDetails('osm:node/5784817854');
// d = { place, id, name, displayName, label, wgs84: [lon, lat], world: [x, z],
//       entrance, road, building, navigation, interaction, canInteract }
// d.place.sources 里有 dataset('osm'|'overture')、id、license 等来源与许可字段，UI 展示详情时可读取。
```

### 2.4 设为导航目的地（大地图 / 原生导航）

```js
const nav = await haikouCartography.navigate('osm:node/5784817854', { open: false });
// { ok: true, target: { world: approachXZ, destination: realPoiXZ, ... }, handsetTarget: {...} }
```

- **导航终点**自动走 `getNavigationTarget(id)` 的道路接近点（`target.world`，投影到最近机动车道），**地图图钉仍画在真实 POI 坐标**（`target.destination`），避免把导航箭头指到路中间。
- 如果地点找不到或没有可用机动车道：`{ ok: false, reason: 'NO_ROAD_TARGET' }`，请按普通空态处理，不要抛异常打断游戏。

### 2.5 手机地图里的导航目的地与地图数据

不改变 Claude 手机设计的前提下，读取地图绘制模型或直接设置手机导航目标：

```js
// 把手机导航目标设为某地点（同时联动原生地图导航）
await haikouCartography.setHandsetDestination('osm:node/5784817854');

// 获取手机地图当前视野的绘制数据（道路线段、附近 POI、聚合点、目标点、玩家位置）
const model = haikouCartography.handsetMap([minX, minZ, maxX, maxZ], {
  here: { x: playerX, z: playerZ, yaw: playerYaw },
  zoom: 15,
  limit: 200,
});
// model.places: [{ x, z, name, kind, cityPlaceId, category }]
// model.clusters: [{ id, world, count, counts, placeId }]
// model.mapRoads: 道路线段数组（已包装 overviewRoads）
```

### 2.6 判断地点是否具备游戏交互能力

```js
const can = await haikouCartography.canInteract('osm:node/5784817854');
// { allowed: boolean, binding: 'proxy' | 'none', action: 'shop'|'eat'|'drink'|'refuel'|'charge'|'park'|null,
//   world: [x, z] | null, radiusM: number | null, reason: string, note?: string }
```

**当前真实交互口径（请如实对玩家表达）**：

1. **原客户端已有功能优先**：原版油站、便利店（美宜佳）、住宅门、摊贩等 12m 内有原生交互目标时，Cartography **绝不插入代理目标抢原玩法**。
2. **代理交互（proxy）**：附近 9m 内存在 `interaction.binding === 'proxy'` 且原目标列表为空时，走近按 **F** 会出现「地点详情 / 导航前往」，弹出该真实地点的信息卡（名称、行政区、WGS84 坐标、OSM/Overture 署名、设为导航按钮）。
   - 它是**真实坐标上的地点信息/导航代理交互**，不是伪造的加油扣款或购物库存系统。
   - `can.allowed` / `interaction.binding` 已明确区分 `proxy` 与 `none`，请在 UI 上标为「现实地点参考点」而非「已接入完整商业系统」。
   - 研究代码里的 `serviceBook` 经济扣款模块**未**在线上启用（避免未平衡经济数值影响「新市民第一天」主线存档）。

### 2.7 图例与地图图钉

- `haikouCartography.getLegend()` 返回 37 个分类的 `{ id, label, priority, minZoom, color, glyph, group, mapKind }`。
- `haikouCityAPI.getPlaceCategories()` 返回 `{ id, label, priority: 'P0'|'P1'|'P2', minZoom: 13|14|15 }`。按 `zoom` 过滤时：`P0`（加油/充电/便利店/餐饮等玩法直接相关）`minZoom: 13`；`P1`（学校/医院/公园等公共服务）`minZoom: 14`；`P2`（商场/酒店/菜市场等生活类）`minZoom: 15`。
- **当前大地图已经自动渲染视口内的真实 POI 图钉**（用原客户端 glyph 与卡片，按缩放级别和视口裁剪，剔除与原生同名 60m 内重复点，同步左侧图例计数）。你在手机/其他地图界面直接调 `api.getPlacesInBounds(bounds, { zoom, at, categories, limit, includeHeld: false })` 或 `api.getPlaceClusters(bounds, zoom, ...)` 即可。

---

## 3. 坐标系契约（严禁混用）

- **唯一经纬度标准：WGS84 `[lon, lat]`**。
  - OSM 数据原生即 WGS84；Overture Maps 数据也是 WGS84。
  - **禁止**把高德/腾讯 GCJ-02 或百度 BD-09 坐标直接当 WGS84 传入（海口偏差约 300–600m）。若以后新增来源，必须先离线做坐标系纠偏与交叉验证再入库。
- **游戏世界坐标：`[x, z]` 米，东正南正**，转换函数为 `toWorld([lon, lat], 'WGS84')` 与 `toWGS84([x, z])`（在 `cartography/index.mjs` 导出），严格对齐当前城市 `origin`（经度、纬度见 `data/places.json.gz` 的 `origin` 字段）与 `epoch = 'bf0a0b0536ba9ef4'`。
- 数据 epoch 校验：`boot.epoch !== 'bf0a0b0536ba9ef4'` 或 `api.epoch` 不一致时不要混用旧缓存文件；换城市 delta 时必须重新生成 Cartography 数据快照。

---

## 4. 加载、空结果、错误与关闭

1. **网络与分片加载**：
   - 初始化只拉取 `cartography/data/places.json.gz`（约 145 KB gzip）。详情（`getPlaceById` / `getPlaceInteractionState` / `getNavigationTarget`）按 1000m 瓦片惰性读取 `cartography/data/tiles/<tileId>.json.gz`，带 LRU 缓存（默认 16 片），文件内置 SHA-256 与 epoch 校验。
   - 交通接口（`getRoadLanes` / `getIntersectionSemantics` / `getCrossingsInBounds` / `getTrafficControlsInBounds`）首次调用时才动态加载 `cartography/traffic/index.mjs` 和对应分片。`getCrossingsInBounds` 的 `evidence` 默认只给 `['A']`（有 OSM 直接证据），如需程序推导请加传 `{ evidence: ['A', 'B', 'C'] }`。
2. **空结果**：所有查询空结果都返回 `[]` 或 `null`（`getDetails` 找不到返回 `null`），不会抛异常。搜不到时请保留原客户端空态文案。
3. **异常类型**：核心 API 参数错误或数据校验失败抛 `CityError`（带 `.code`，如 `'BAD_BOUNDS'`、`'NETWORK'`、`'HASH_MISMATCH'`、`'EPOCH_MISMATCH'`），类型见 `index.d.mts` 的 `CityErrorCode`。导航无道路接近点时 `navigate()` 返回 `{ ok: false, reason: 'NO_ROAD_TARGET' }` 而不抛错。
4. **运行时关闭与还原**：`haikouCartography.disable()` 关闭 `interface.mjs` 注册的搜索/导航增强，`haikouCartography.dispose()` 还原 `interface.mjs` 包装的原生方法句柄（`boot.mjs` 额外加的大地图视口图钉与代理 F 交互若要完全卸载，用 `?carto=0` 刷新即可一次关掉全部 Cartography 功能）。

---

## 5. 数据来源、许可与边界说明

- **OpenStreetMap contributors**（ODbL 1.0，<https://www.openstreetmap.org/copyright>）：POI 名称、分类、坐标与交通设施标签。显示来源时请保留 `© OpenStreetMap contributors` 署名（代理交互卡与 `credits.txt` 已带）。
- **Overture Maps Places**（CDLA-Permissive-2.0 / CC0-1.0 / Apache-2.0 组合，具体见每条 `sources[].license` 与 `providers[]`）：真实品牌与地点补充。
- **GlobalBuildingAtlas（GBA）字段处理**：按项目制作人明确指令，**GBA 相关字段与关联 ID 原样保留，没有剥离**；公开署名中已注明关联建筑引用快照（CC BY-NC 4.0 非商业研究参考，非公开商业模型资产）。公开版建筑轮廓与渲染仍走原 `genesis2 / haikou-open` 城市几何，不依赖 GBA 模型文件。
- **没有编造数据**：所有 2,836 个地点均来自 OSM / Overture 真实记录；缺失坐标的名录线索存在 `searchUnlocated()`（`location` 恒为 `null`），绝不画在地图上。
- **视觉与 UI 边界**：Cartography 没有改动 `haikou-ui/`、`interface/`、`firstday/` 的任何 CSS 或 DOM 结构。线上所有适配都通过内存方法包装完成。唯一新增的可见浮层是「按 F 代理交互」触发的右下角小型信息卡（使用 CSS 变量 `var(--hi-ground)` / `var(--hi-text)` 与行内样式，随关闭或 9 秒自动消失）。

## 6. 类型定义放置与最小示例

TypeScript 类型声明不放进线上静态目录（线上只发布运行所需 `.mjs` / `.json` / `.gz`），统一放在本仓库 [`docs/cartography-sdk/`](cartography-sdk/)。

如果你的编辑器/TS 工程需要自动推导 `./cartography/index.mjs` 的类型，把 `docs/cartography-sdk/` 里的文件按相同相对位置放到运行时 `cartography/` 旁（即 `index.d.mts` 挨着 `index.mjs`，`interface.d.mts` 挨着 `interface.mjs`，`traffic/index.d.mts` 挨着 `traffic/index.mjs`），或者直接在项目里写全局声明：

```ts
import type {CityAPI} from './cartography/index.mjs';
import type {InterfaceAttachment} from './cartography/interface.mjs';

declare global {
  interface Window {
    haikouCityAPI?: CityAPI;
    haikouCartography?: InterfaceAttachment;
    __haikouCartographyBoot?: {ok: boolean; attached: boolean; epoch: string | null; placeCount: number; errors: string[]};
  }
}
```

最小可运行示例见 [`docs/cartography-sdk/examples/minimal.mjs`](cartography-sdk/examples/minimal.mjs)，真实麦当劳 `CityPlace` JSON 样例见 [`docs/cartography-sdk/examples/place-mcdonalds-osm-node-5784817854.json`](cartography-sdk/examples/place-mcdonalds-osm-node-5784817854.json)。

---

## 7. 深入文档

- City API / SDK 完整参数表与 `CityError` 全表：[`docs/cartography-docs/API.md`](cartography-docs/API.md)
- 交通语义 A/B/C 证据分级、车道与路口接口：[`docs/cartography-docs/TRAFFIC.md`](cartography-docs/TRAFFIC.md)
- 四区覆盖统计与缺口说明：[`docs/cartography-docs/COVERAGE.md`](cartography-docs/COVERAGE.md)
- 验收报告：[`docs/cartography-docs/ACCEPTANCE.md`](cartography-docs/ACCEPTANCE.md)
- JSON Schema（Draft 2020-12）：[`docs/cartography-sdk/schema/cityplace.schema.json`](cartography-sdk/schema/cityplace.schema.json)

## 8. 线上回滚说明

如果 Cartography 线上出问题：
- **临时免部署**：让用户访问 `?carto=0` 即可完全关闭 Cartography；访问 `?own=0` 可关闭 `haikou-look`。
- **代码级回滚**：在 `manyIwant/hainan-online-open` 的 `collaboration/8815-convergence` 分支上 `git revert` 增强版提交并 push，或到 GitHub Actions 找到 Claude 原版 `0.8.63-citizen.1` 的成功运行（run `52060822048`）点 **Re-run all jobs**，十几分钟后线上回到原版候选预览。浏览器 `sw.js` 会自动更新缓存，用户不需要手动清缓存。
