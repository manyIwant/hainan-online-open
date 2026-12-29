# 07 · City API / SDK 接口参考（`haikou-cartography/1`）

> 版本化、纯本地模块优先、带 TypeScript 类型定义（`index.d.mts`、`traffic/index.d.mts`、`interface.d.mts`、`runtime.d.mts`）与 Draft 2020-12 JSON Schema（`schema/cityplace.schema.json`）。
> 不需要任何远程服务器：初始化只读 1 个 145 KB 的 gzip 主目录（解压后 458 KB），POI 详情与交通分片按瓦片/哈希桶惰性加载并自动校验 SHA-256。

## 1. 初始化

```ts
import { createCityAPI, CityError, toWorld, toWGS84 } from './cartography/index.mjs';

const api = await createCityAPI({
  baseURL: new URL('./cartography/', import.meta.url), // 可选，默认 index.mjs 所在目录
  cacheTiles: 16,                                     // 可选：详情瓦片 LRU 容量 1..256，默认 16
  fetch: customFetch,                                 // 可选：注入自定义 fetch（测试、内存挂载或非浏览器环境）
});
```

- 初始化时只请求 `<baseURL>/data/places.json.gz`。
- 兼容两种 HTTP 传输方式：宿主返回**原始 gzip 字节**（`Content-Type: application/gzip`，无 `Content-Encoding`），或宿主设置了 `Content-Encoding: gzip` 由浏览器 `fetch` 透明解压。代码通过魔数 `1f 8b` 自动识别：未解压时核对压缩流 `bytes + sha256` 并调用 `DecompressionStream('gzip')` 解压，随后统一核对 `plainBytes + plainSha256`。
- 强校验 `version === 1`、`epoch === 'bf0a0b0536ba9ef4'`、原点经纬度与 `tileSize === 1000`。任何不匹配立即抛 `CityError`，**绝不带着错版本数据运行**（与 8855 城市 epoch 强绑定）。

## 2. 最重要的调用约定（Claude 与所有消费方必读）

1. **核心 API 的 `includeHeld` 默认是 `true`**（方便数据审计查看全部 2,836 条），而 `interface.mjs`（`attachInterface`）的所有 UI 方法显式传 `includeHeld: false`（只给界面 2,687 条 `mapped` 记录）。UI 开发者自己调核心 API 时**建议显式传 `includeHeld: false`**。
2. **同步与异步分离**：
   - 主目录加载完成后，**搜索、附近查询、视口查询、聚合、图例查询是同步返回数组的**（毫秒级以内，不触发网络请求），因此可以直接喂给宿主同步搜索回调 `setDynamicSearch`。
   - `getPlaceById`、`getPlacesInTile`、`getPlaceEntrance`、`getPlaceInteractionState`、`getNavigationTarget`、`searchUnlocated` 与全部交通方法返回 **Promise**，因为它们按需读取详情瓦片/分片。
3. **摘要行（`PlaceSummary` / `SummaryWithDistance`）不含 `interaction`、`building`、`road`、`entrance`**：
   - 摘要行字段固定为：`id, name, aliases, category, district, world, tileId, verification`（`searchPlaces`/`getNearbyPlaces` 还会带 `distanceM`）。
   - 要读 `interaction`、`road`、`entrance` 或 `sources`，**必须调用 `await api.getPlaceById(id)`** 获取完整 `CityPlace`。对摘要行直接判断 `p.interaction` 会拿到 `undefined`（本专项在测试与适配层专门修复并覆盖了这一点）。
4. **坐标一律为游戏世界 XZ**：`[x, z]`（米，东正南正）。经纬度转换只通过 `toWorld([lon, lat], 'WGS84')` 和 `toWGS84([x, z])`。
5. **不可变性**：所有返回值均为 `structuredClone` 深拷贝（顶层返回对象 `Object.freeze`），调用方修改返回对象不会污染内部索引或缓存。

## 3. 通用过滤参数 `PlaceFilters`

| 参数 | 类型 | 默认值 | 约束与行为 |
| --- | --- | --- | --- |
| `categories` | `readonly string[]` | 不过滤 | 必须是字符串数组，否则 `BAD_CATEGORIES`；取集合精确匹配 `category` |
| `district` | `string` | 不过滤 | 取 `'美兰区' / '龙华区' / '琼山区' / '秀英区'` 精确字符串；非字符串抛 `BAD_DISTRICT` |
| `limit` | `number` | `searchPlaces` 为 **50**，其他为 **10000** | 必须是 `0..10000` 的整数，否则 `BAD_LIMIT`；`limit: 0` 返回空数组 |
| `zoom` | `number` | 不按缩放过滤 | `0..24` 有限数，否则 `BAD_ZOOM`。语义为“该级别应显示的标签”：`P0`（`minZoom: 13`）、`P1`（`minZoom: 14`）、`P2`（`minZoom: 15`）。即 `zoom: 13` 只返回 P0，`zoom: 14` 返回 P0+P1，`zoom >= 15` 返回全部 |
| `at` | `readonly [number, number]` | 无 | 世界坐标 `[x, z]`。传入后给每行附加 `distanceM`（欧氏距离米），并按 `distanceM` 升序、再按 `id` 字典序排序。`searchPlaces` 不传 `at` 时保持索引顺序（不承诺相关性排序） |
| `includeHeld` | `boolean` | `true`（核心 API） | 设为 `false` 时排除 `verification === 'held'` |

## 4. 方法签名与行为明细

### POI 查询与详情

| 方法 | 签名与返回类型 | 行为说明 |
| --- | --- | --- |
| `getPlaceCategories()` | `() => Category[]`（同步） | 返回 37 个分类：`{ id, label, priority: 'P0'\|'P1'\|'P2', minZoom: 13\|14\|15 }` |
| `searchPlaces(query, opts?)` | `(query: string, opts?: PlaceFilters) => SummaryWithDistance[]`（**同步**） | 对 `query` 做 NFKC 规范化、小写化并去除非字母数字字符（保留 `\p{L}\p{N}`）。在 `name`（`nameZh` 或原始名）、`aliases`、以及 `category` 图例中文标签（如输入“加油站”“超市”“麦当劳”）里做子串匹配。**输入空白字符串**：若 `query.trim()` 为空则返回过滤后的前 `limit` 条（可当默认推荐列表）；若 `query` 非空但规范化后无有效字符（如纯标点）则返回 `[]`。`query` 非字符串抛 `BAD_QUERY` |
| `getNearbyPlaces(position, radius, categories?, opts?)` | `(position: [number,number], radius: number, categories?: readonly string[] \| null, opts?: Omit<PlaceFilters,'categories'>) => SummaryWithDistance[]`（**同步**） | `position` 为世界坐标 `[x,z]`，`radius` 单位米（`0..150000`，超出抛 `BAD_RADIUS`）。先用瓦片边界框裁剪再精确过滤圆距离，自动按距离升序排列并带 `distanceM` |
| `getPlacesInBounds(bounds, opts?)` | `(bounds: [minX, minZ, maxX, maxZ], opts?: PlaceFilters) => SummaryWithDistance[]`（**同步**） | 地图视口查询。`bounds` 必须为 `[minX, minZ, maxX, maxZ]` 且 `minX <= maxX, minZ <= maxZ`，否则 `BAD_BOUNDS`。内部只遍历相交的 1000m 瓦片；超大视口自动退化为线性扫描避免遍历数亿个瓦片格 |
| `getPlaceClusters(bounds, zoom, opts?)` | `(bounds, zoom: number, opts?: Omit<PlaceFilters,'zoom'>) => Cluster[]`（**同步**） | 视口聚合。格网边长 `metres = max(24, 1280 * 2^(12 - zoom))`。返回 `Cluster[]`：`{ id: "<zoom>:<gx>_<gz>", world: [平均x, 平均z], count, counts: {[category]: 数量}, placeId }`。**`count` 统计该格内所有满足类别/区划/`includeHeld` 条件的地点，不受 `zoom` 对 `minZoom` 标签隐藏的影响**；仅当格内恰好 1 条记录时 `placeId` 为该 POI ID，否则为 `null`。按 `count` 降序排列后截断至 `limit`（默认 10000） |
| `getPlacesInTile(tileId, opts?)` | `(tileId: string, opts?: PlaceFilters) => Promise<SummaryWithDistance[]>` | 按需加载 `data/tiles/<tileId>.json.gz`（校验哈希与成员关系）。`tileId` 必须匹配 `^-?(0\|[1-9]\d*)_-?(0\|[1-9]\d*)$`，否则抛 `BAD_TILE`；无数据的合法瓦片返回 `[]` |
| `getPlaceById(id)` | `(id: string) => Promise<CityPlace \| null>` | 支持主 ID 或 `aliases` 中的旧合并 ID（自动 canonical 化）。找不到返回 `null`（不抛错）。非字符串或空字符串抛 `BAD_ID` |
| `getPlaceEntrance(id)` | `(id: string) => Promise<Entrance \| null>` | 只返回有真实 OSM `entrance` 节点测绘数据的入口（`{ kind: 'mapped-building-entrance', source: 'node/...', world: [x,z] }`），没有则为 `null`（全库仅 6 个非空）。**道路接近点请用 `getNavigationTarget`** |
| `getPlaceInteractionState(id)` | `(id: string) => Promise<InteractionState \| null>` | 返回 `interaction` 完整对象 `{ action, binding: 'proxy'\|'none', world: [x,z]\|null, radiusM: number\|null, basis: 'game-rule'\|'unbound' }` |
| `getNavigationTarget(id)` | `(id: string) => Promise<NavigationTarget \| null>` | 返回车辆/道路导航终点：`{ id, world: p.road.approach, roadId: p.road.id, kind: 'projected-motor-road', destination: p.world, entrance: p.entrance, lastMetres: 距真实POI距离, flags }`。以下情况返回 `null`：地点不存在、`verification === 'held'`、`road === null`（无可用机动车道）、或 flags 含 `unavailable-tile`。**`world` 是道路接近点，`destination` 才是真实 POI 坐标**，地图钉应画在 `destination`、路径终点应指向 `world` |

### 无坐标名录线索

`await api.searchUnlocated(query = '')` → `Promise<UnlocatedFact[]>`

- 惰性读取 `data/unlocated.json.gz`（6,276 B gzip），对 `name`、`category`、`district` 做小写子串匹配（不做去标点折叠）。
- 返回固定 9 字段对象，**`location` 恒为 `null`，`use` 恒为 `'review-only'`**。只可用于“相关名录线索（位置待核）”列表，绝不可画上地图。

### 交通语义接口（惰性加载 `traffic/` 模块）

| 方法 | 签名 | 说明 |
| --- | --- | --- |
| `getRoadLanes(roadId)` | `(number \| string) => Promise<RoadLanes \| null>` | `roadId` 接受 `123`、`"123"`、`"way/123"`、`"w123"`、`"r:osm:w123"`。返回车道标签（A）、方向推导（B）、8855 道路横断面 profile（C）、运行时道路几何关联及 `conflicts`。详见 [`TRAFFIC.md`](TRAFFIC.md) |
| `getIntersectionSemantics(id)` | `(number \| string) => Promise<Intersection \| null>` | `id` 支持 `node/<id>`、`omr/<id>` 或纯数字。**注意**：`Intersection.arms[].neighbor` 为负数或 `>= 1e12` 时是内部 OMR 顶点 ID（`omr/<n>`），**绝不能格式化成 OSM node ID**。缺少转向限制记录 **不等于** 允许转弯 |
| `getCrossingsInBounds(bounds, filters?)` | `(bounds: [x0,z0,x1,z1] \| {minX,minZ,maxX,maxZ}, filters?: TrafficFilters) => Promise<Crossing[]>` | **`filters.evidence` 默认 `['A']`**（只返回有 OSM 直接证据的过街设施）！需要 B 推导连接或 C 程序斑马线时必须显式传 `evidence: ['A','B','C']` 或子集。还支持 `kinds`、`district`、`limit`（默认 `Infinity`） |
| `getTrafficControlsInBounds(bounds, filters?)` | 同上 | 交通信号灯、公交站、环岛、转向限制、停止线、箭头、信号灯头等。`evidence` 同样默认 `['A']` |

交通方法参数非法或分片校验失败时抛的是 `Error('E_TRAFFIC_*')` 或 `TypeError('Invalid traffic ...')`，**不是 `CityError`**。边界查询任一所需分片加载失败会整体 reject，绝不返回半张图的部分结果。

## 5. `CityError.code` 全表（核心 API 与适配层）

`catch (e)` 后通过 `e instanceof CityError` 或 `typeof e.code === 'string'` 判断：

| `code` | 触发场景 |
| --- | --- |
| `CRS_UNSUPPORTED` | `toWorld` 第二参数不是 `'WGS84'`（如传入 GCJ-02 / UTM） |
| `BAD_LON_LAT` | 经纬度格式错或超出海口合理范围（lon `109..112`、lat `18..22`） |
| `BAD_POSITION` | `position`/`at`/`here` 不是两个有限数的数组 |
| `BAD_CATEGORIES` | `categories` 非字符串数组 |
| `BAD_DISTRICT` | `district` 非字符串 |
| `BAD_LIMIT` | `limit` 非 `0..10000` 整数 |
| `BAD_ZOOM` | `zoom` 非 `0..24` 有限数 |
| `BAD_BOUNDS` | `bounds` 非 `[minX, minZ, maxX, maxZ]` 或 `min > max` |
| `BAD_TILE` | `tileId` 格式不合法 |
| `BAD_ID` | `getPlaceById` 收到非字符串或空字符串 |
| `BAD_QUERY` | 搜索词非字符串 |
| `BAD_RADIUS` | `radius` 非 `0..150000` 有限数 |
| `BAD_CACHE_SIZE` | `cacheTiles` 非 `1..256` 整数（核心；交通层对非法 `cacheTiles` 抛 `TypeError`） |
| `BAD_ROW` | 主目录内部行 ID 重复、`world` 与 `tileId` 不符或类别不在图例中 |
| `UNSUPPORTED_RELEASE` | 主目录 `version`/`epoch`/原点/`tileSize` 与当前代码不符 |
| `NETWORK` | `fetch` 抛网络异常 |
| `HTTP` | HTTP 响应 `!ok`（如 404/500） |
| `HASH_MISMATCH` | 压缩字节长度或压缩流 SHA-256 与 pin 不符 |
| `PAYLOAD_MISMATCH` | 解压后明文长度/SHA-256 与 pin 不符，或非压缩响应未声明明文 pin |
| `INVALID_DATA` | 解压失败、UTF-8 解码失败或 JSON 解析失败 |
| `WRONG_TILE` | 瓦片文件内 `epoch` / `tileId` / `places` 与请求不符 |
| `TILE_MEMBERSHIP` | 瓦片内 POI ID 集合、归属 `tileId` 与主目录索引不一致 |
| `EPOCH_MISMATCH` | `runtime.mjs` 中 API `epoch` 与运行中世界 `world.info.revision` 不一致 |
| `SAVE_INVALID` | `localStorage` 中存档版本、余额、油量或账本结构非法 |
| `INTERFACE_UNAVAILABLE` | `attachInterface` 时宿主地图/搜索/导航句柄尚未就绪或不存在 |
| `INTERFACE_DISPOSED` | `handle.dispose()` 之后再次调用 `handle` 上的方法 |

`toHandsetMap` / `handsetMap` 的 `bounds` 或 `target.point` 错误同样抛 `CityError('BAD_BOUNDS')` / `CityError('BAD_POSITION')`。

## 6. 数据打包、缓存与并发模型

- **空间分块**：主目录 458 个非空 POI 瓦片共 **699,458 B gzip**（单瓦片 min 483 B / p50 940 B / mean 1,527 B / p95 4,649 B / max 10,639 B）。主索引 gzip **145,051 B**（明文 458,021 B）。
- **LRU 缓存**：详情瓦片缓存为 LRU（`Map` 插入序刷新），容量由 `cacheTiles`（默认 16）控制，超出后驱逐最久未访问瓦片并计入 `stats.evictions`。交通服务由核心 `api` 传入同一个 `cacheTiles` 值（单独用 `createTraffic` 时默认 12）。
- **并发请求合并（in-flight coalescing）**：同一瓦片并发请求共享同一个 `pending` Promise。M5 实测 20 个并发 `getPlaceById` 同一瓦片只产生 **1 次**网络读取（`api.getStats().reads` 只加 1）。
- **失败可重试**：交通 manifest 或 `searchUnlocated` 加载失败后会清空缓存中的 pending 引用，后续调用可以重试而不会永久卡在 rejected Promise 上。
- **性能观测**：`api.getStats()` 返回 `{ bytes, reads, hits, evictions, places: 2836, totalTiles: 458, cachedTiles, pending }`。
- 核心 API 不依赖 Web Worker（主线程热查询 mean 0.015–0.03ms，见 [`M5-PERFORMANCE.md`](M5-PERFORMANCE.md)）。若未来接入更大规模离线数据，`createCityAPI({ fetch })` 在 Worker 内运行同样无需改动接口。

## 7. 真实数据示例与最小调用示例

仓库内已放置 4 条真实完整 `CityPlace` 示例：[`../examples/places.json`](../examples/places.json)。Schema 测试对 `data/tiles` 中全部 2,836 条完整对象、2,836 条摘要、4 条示例与全部负例执行了 Draft 2020-12 校验。

下面是真实加油站 `osm:way/1382284724`（「沿江加油站」）的核心字段节选（完整对象还包含 `building`/`site` 等字段）：

```json
{
  "id": "osm:way/1382284724",
  "name": "沿江加油站",
  "nameZh": "沿江加油站",
  "nameEn": null,
  "aliases": [
    "沿江加油站"
  ],
  "category": "fuel",
  "subcategory": "amenity=fuel",
  "district": "美兰区",
  "lonLat": [
    110.32915063,
    20.0516128
  ],
  "world": [
    -6573.1486,
    -2473.44
  ],
  "tileId": "-7_-3",
  "verification": "mapped",
  "operatingStatus": "unknown",
  "updatedAt": "2025-04-29T11:58:20Z",
  "road": {
    "approach": [
      -6579.3875,
      -2497.6128
    ],
    "basis": "projected-motor-road",
    "distanceM": 24.965,
    "id": "way/1378973124",
    "name": "海甸三西路",
    "nodes": [
      12769162152,
      12797735248
    ]
  },
  "interaction": {
    "action": "refuel",
    "basis": "game-rule",
    "binding": "proxy",
    "radiusM": 7,
    "world": [
      -6579.3875,
      -2497.6128
    ]
  },
  "flags": [],
  "legacy": {
    "approachXZ": [
      -6573.714,
      -2483.2729
    ],
    "basis": "legacy-inferred-not-entrance",
    "id": "was-fuel-osm-way-1382284724",
    "modelXZ": [
      -6569.48,
      -2466.81
    ],
    "offsetM": 7.577
  },
  "sources": [
    {
      "category": "amenity=fuel",
      "dataset": "osm",
      "id": "way/1382284724",
      "license": "ODbL-1.0",
      "lonLat": [
        110.32915063,
        20.0516128
      ],
      "originalName": "沿江加油站",
      "updated": "2025-04-29T11:58:20Z",
      "version": 1
    }
  ]
}
```

### 最小 HTML / ES Module 调用示例（无框架、无服务器端代码）

在浏览器页面里通过外部 `<script type="module" src="./demo.mjs">` 引入（满足严格 CSP，不用内联脚本）：

`demo.mjs`：

```js
import { createCityAPI, toWorld, toWGS84 } from './cartography/index.mjs';

const api = await createCityAPI({ baseURL: './cartography/' });

// 1. 中文搜索（同步），排除 held
const mcd = api.searchPlaces('麦当劳', { limit: 5, includeHeld: false });
const detail = mcd[0] ? await api.getPlaceById(mcd[0].id) : null;

// 2. 国贸中心附近 3km 的加油站（WGS84 [lon, lat] 转游戏世界 [x, z]）
const guomao = toWorld([110.321, 20.0325], 'WGS84');
const fuel = api.getNearbyPlaces(guomao, 3000, ['fuel'], { includeHeld: false, limit: 10 });

// 3. 导航目标（道路接近点 + 真实 POI 位置）
const navTarget = fuel[0] ? await api.getNavigationTarget(fuel[0].id) : null;

// 4. 判断交互绑定状态（必须读详情或 getPlaceInteractionState）
const interaction = detail ? await api.getPlaceInteractionState(detail.id) : null;

console.log({
  count: mcd.length,
  firstName: detail?.name,
  backToWGS84: detail ? toWGS84(detail.world) : null,
  fuel: fuel.map(f => [f.name ?? f.category, Math.round(f.distanceM)]),
  navApproach: navTarget?.world,
  interaction,
});
```

### Node.js 本地最小运行示例（无需 HTTP 服务器，直接读本地文件）

适合 Claude 在命令行或构建期直接验证 SDK：

```bash
node --input-type=module -e "
import {createCityAPI} from './cartography/index.mjs';
import fs from 'node:fs/promises';
const api = await createCityAPI({
  fetch: async u => new Response(await fs.readFile(u)),
});
console.log(api.searchPlaces('加油', {includeHeld: false, limit: 3}));
"
```

（相对 `index.mjs` 所在 URL 的 `fetch` 输入在 Node 下是 `file://` URL，`fs.readFile` 可直接读取。）

## 8. R25 独立客户端运行时绑定（`runtime.mjs`，与 City API 数据层分离）

`runtime.mjs` 只被 `independent-playable/src/main.mjs` 在 `boot()` 玩家点击开始后加载，暴露 `window.haikouCity`（类型见 `runtime.d.mts`），不修改任何 HUD/地图 DOM：

- `await haikouCity.ready()` → `CityAPI`（强制核对 `api.epoch === world.info.revision`，不符抛 `CityError('EPOCH_MISMATCH')`）。
- `await haikouCity.navigate(placeId)` → `{ ok: true, target, points, metres }` 或 `{ ok: false, reason: 'NO_ROAD_TARGET' | 'NOT_PLAYING' | 'NO_ROUTE' }`。调用真实 `nav.plan` 规划到道路接近点的路线。
- `await haikouCity.visit(placeId, requestKey)` → 交互交易。依次检查：
  1. 地点存在、`verification !== 'held'`、`interaction.binding === 'proxy'`（否则 `UNBOUND`）；
  2. `isPlaying()` 为真（否则 `NOT_PLAYING`）；
  3. 玩家与交互点都在已加载常驻区域（`world.canAdvance`，否则 `NOT_RESIDENT`）；
  4. 模式匹配：`refuel`/`park`/`charge` 必须 `mode === 'drive'`，`shop`/`eat`/`drink` 必须步行（否则 `MODE`）；
  5. 必须停稳：`|speed| <= 0.15` 且 `grounded`（否则 `STOP_FIRST`）；
  6. 距离交互锚点 `<= radiusM`（4m 或 7m，否则 `TOO_FAR`）；
  7. **防穿墙视线检查**：从玩家到交互锚点每 0.2m 采样一次 `world.ground` 与 `world.blocked`，高差 > 0.8m 或被阻挡返回 `BLOCKED`；
  8. 通过 `serviceBook.transact` 扣费并写入幂等键 `visit:<requestKey>`（重复 requestKey 返回 `DUPLICATE`）。
- **经济规则是虚构玩法**：店名与位置是真实的，但商品价格（便利店/超市取 CATALOG `market`/`retail` 第 0 项，餐饮取 `breakfast` 第 0 项，咖啡/茶取 `teahouse` 商品并恢复 20 点体力，加油 35 元/5L、充电 12 元/20%、停车 3 元）与 `isOpen: () => true` 全部是游戏虚构规则，**不代表真实门店售价或当前营业时间**。初始启动金 30,000 分（300 椰城币）在首次创建存档时立即原子落盘，避免两个实例同时初始化重复领取启动金。

