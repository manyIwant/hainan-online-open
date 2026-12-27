# 06 · REAL TRAFFIC SEMANTICS 交通设施语义层

本层独立于 POI 数据层，schema 为 **`haikou-traffic/1`**，`epoch` 为 `bf0a0b0536ba9ef4`。实现位于 `traffic/index.mjs`（服务与类型见 `traffic/index.d.mts`，独立构建脚本 `traffic/build.py`，图拓扑导出桥 `traffic/graph.mjs`），通过 `createCityAPI()` 上的 4 个交通方法**惰性加载**（不查交通就不读取任何交通分片）。

## 0. 最重要的诚实声明

- **我们不宣称已经取得全海口厘米级车道数据，也不宣称本数据可直接替代现场交通工程测绘。**
- 海口市四区交通标签在 OpenStreetMap 中非常稀疏：`turn:lanes` = **0** 条、`bus:lanes` = **0** 条、公交线路专用道 `busway` = **0** 条、`lanes:forward` / `lanes:backward` = **0** 条、`median` = **0** 条、`divider` = **0** 条。
- 因此本层把每条数据严格标成 **A（直接证据）/ B（可靠道路属性与图拓扑推导）/ C（游戏编译生成或缺少真实数据时的程序设施）** 三类，**从不把 C 类程序斑马线或 C 类信号灯头说成真实设施**。

## 1. A / B / C 三级证据定义

| 级别 | 定义 | 本层中的对象 |
| --- | --- | --- |
| **A · 直接证据（`evidence: 'A'`）** | OSM 原始标签直接描述的现实设施，带 `version`、`updatedAt`、`tags` 与 WGS84 来源坐标 | `crossing`（`highway=crossing` 节点）、`crossing_path`（`highway=footway` + `footway=crossing` 连线）、`traffic_signal`、`bus_stop`、`mini_roundabout`、`restriction`（OSM `type=restriction` 关系）；`RoadLanes.mapped`（`lanes`、`oneway`、`turn:lanes`、`bus:lanes` 原始标签） |
| **B · 属性与拓扑推导（`evidence: 'B'`）** | 由 A 类精确 ID 连接、OSM 标签推导（`lanes` + `oneway`）或 R25 真实 OMR1 有向图拓扑推导 | `RoadLanes.directionalLanes`（`lanes + oneway` 推导正反向车道数，共 **735** 条 way）；`Intersection` 中绑定到真实 OSM node 的路口（**15,030** 个，`sourceId = 'OMR1/<nodeId>'`，但其路口拓扑来自游戏 OMR 图推导，因此标 B 而非 A）；`stop_link`（**230** 条，把真实 OSM 公交站节点 `mappedId` 与 C 类公交站代理 `proxyId` 按同一道路对齐并记录偏移 `offsetM`）；`CrossingLinks.connections`（从共享节点推导的真实人行步道/机动车道连接，子字段标 `evidence:'B'`） |
| **C · 程序编译与游戏配置（`evidence: 'C'`）** | 由 GENESIS II / 8855 编译器或规则模板生成，用于可玩性，**不是现场实测** | 全部程序 `zebra`（**3,796**）、`stop_line`（**2,152**）、`arrow_straight/left/right`（**425 / 59 / 195**）、`vehicle_head`（**2,152**）、`pedestrian_head`（**7,254**）、无 OSM 节点对应的 `stop_proxy`（非原始公交站来源的 C 部分，C 合计 **2,374**）；`RoadLanes.profile`（编译道路横断面模板，含车道数、人行道最大宽度、非机动车道宽、中央隔离带宽度）；23 个不在原始 OSM node 集中的 OMR 合成路口（`id` 形如 `omr/<n>`，`evidence: 'C'`） |

> 边界查询（`getCrossingsInBounds` 与 `getTrafficControlsInBounds`）的 **`filters.evidence` 默认值为 `['A']`**：默认只返回直接证据，防止 UI 或 AI 在不知情的情况下把程序生成物当成现实。需要程序设施做可视化或游戏逻辑时请显式传 `{ evidence: ['C'] }` 或 `{ evidence: ['A', 'B', 'C'] }`。

## 2. 数据包、分片与完整性 pin

- 清单位置：`traffic/data/manifest.json`（72,173 B）。
  - `schema = "haikou-traffic/1"`，`epoch = "bf0a0b0536ba9ef4"`
  - `blockMetres = 4000`：点要素空间分块边长 4,000 米（键格式 `points-A-<ix>_<iz>`、`points-B-...`、`points-C-...`）。
  - `idShards = 64`：道路与路口按数值 ID 取模 64 分片（`roads-0..63.json.gz`、`junctions-0..63.json.gz`）。
  - `artifacts`：共 **323** 个分片描述符（64 个 `roads-*` + 64 个 `junctions-*` + 35 个 `points-A-*` + 24 个 `points-B-*` + 136 个 `points-C-*` = 323），gzip 字节合计 **2,311,055**（解压后明文合计 **22,370,149**）。磁盘上文件数同为 323 个 `.json.gz`。
  - manifest 文件自身 SHA-256 = **`b9c55d46c10d1185267e7af2010a2836444e665c25e3e48ec0c113f4d1e1b2d9`**，硬编码在 `traffic/index.mjs` 常量 `MANIFEST_SHA` 中。
- 输入 PINS（`traffic/build.py` 对 12 个文件逐一校验 SHA-256，不符即抛错）：
  - OSM 四区参考完整 PBF `osm/haikou-four-districts-reference-complete.osm.pbf`：`96455791303d044ea6b86b6be5ee95effdfca66f9aad5f7b81f1364115473221`（快照时间 `2026-12-12T21:21:21Z`）
  - `osm/road-topology.json.gz`：`6a15c4f4de19dd923cb8697dd83fc685a4b3dc048eac6a7649a7261d86e9f92e`
  - `osm/primary-objects.json.gz`：`5b28b63eea5b5dad0f431334e51bfc30ec28a51f86343ac03e9603f78b796fa9`
  - `osm/turn-restrictions.json.gz`：`bfc574c91cb3635ba5aae8338368c63ba1e4ffbff902a29ec878101609e294fa`
  - `data/manifest.json`、`data/city/overview-map-roads.bin.gz`、`data/lineage/index.json`、`src/r15-role-index.json.gz`、`src/nav-omr.mjs`、`src/nav-graph.mjs`、`src/turn-rules.json`、`docs/fixtures/osm-districts.geojson`（SHA 见 `traffic/build.py` 的 `PINS` 字典与 manifest `inputs`）。

### 空间边界与四区口径（解释 12,290 与 14,888 的区别）

原始 PBF 是整个外圈参考裁剪框（经度约 `108.694..110.758`、纬度 `18.312..20.048`，北界接近海口北岸而南界伸入海南腹地），其中共有 29,675 条 way、14,888 条带 `highway` 标签的 way。交通层 `road-topology.json.gz` **只收录四区工作边界内的 highway way，共 12,290 条**（美兰 5,067 + 龙华 2,136 + 琼山 1,487 + 秀英 3,600 = 12,290，`unassigned = 0`）。不在四区工作边界内的 2,598 条 highway way（其中 1,548 条为远郊 `motorway` 高速）不计入四区交通覆盖，这是区划边界筛选而非数据丢失。所有 highway 节点对坐标也在构建时与 PBF 逐一核对（`require(max(abs(lon diff), abs(lat diff)) < 1e-9)`），检查节点数 **108,328** 个全部吻合。

## 3. API 与数据 Schema 说明

### 3.1 `getRoadLanes(roadId)` → `Promise<RoadLanes | null>`

接受 ID 格式：`118909018`、`"118909018"`、`"way/118909018"`、`"w118909018"`、`"r:osm:w118909018"`。找不到返回 `null`。

返回对象字段：

| 字段 | 证据级别 | 结构与语义 |
| --- | --- | --- |
| `id` / `sourceId` | — | 固定为 `way/<OSM way ID>` |
| `name` / `district` / `crossesBoundary` | A | OSM `name`（可为 `null`）、四区名称、`crosses_city` 是否跨界 |
| `version` / `updatedAt` | A | OSM way 版本与最后修改时间 |
| `mapped` | **A** | `{ evidence:'A', tags, lanes: number\|null, direction: 'forward'\|'reverse'\|'both'\|null, turnLanes: string\|null, busLanes: string\|null }`。`tags` 是 `TAGS` 与交通相关前缀子集。`direction` 由 `oneway` 标签映射：`yes→forward`、`"-1"→reverse`、`no→both`，无 `oneway` 键时为 `null`（注意：`direction === null` 不等于双向允许，需看运行时拓扑） |
| `directionalLanes` | **B** | 仅当同时存在整数 `lanes` 标签且 `oneway` 为 `yes` 或 `-1` 时非空：`{ evidence:'B', forward: 正向车道数, reverse: 反向车道数, basis:'lanes+oneway' }`（反向时 `forward:0, reverse:lanes`）。**全库共 735 条**满足此推导条件 |
| `profile` | **C** | 8855 编译街道横断面参数：`{ evidence:'C', lanes, sidewalkMaxWidthM, cycleWidthM, medianM, pairedCarriageway, split, template }`。共 **9,891** 条 way 有 profile（其中 818 条同时有 A 类 `lanes` 标签）。这是**游戏路面建模模板**，不是车道线实测宽度 |
| `runtime` | 拓扑事实（B/A ID 连接） | 来自 R25 OMR1 与街道瓦片：`{ sourceId:'r:osm:w…', roadClass, widthM, oneway, direction, order:'forward'\|'reverse'\|null, bridge, tunnel, motorSegments, totalShapeSegments, junctions: JunctionId[], geometryTiles: string[], maxMatchedOffsetM }`。无运行时路形（如 `construction` 176 条、`proposed` 9 条、`road` 1 条等共 186 条 absent way）时为 `null` |
| `conflicts` | — | 数组，可含 `'lane_count'`（A 类 `lanes` 标签与 C 类 `profile.lanes` 不一致）或 `'direction'`（A 类 `oneway` 方向与 OMR 节点顺序方向不一致）。**出现冲突时 A 和 C 原样并列保留，绝不篡改一方去迎合另一方**；带冲突的 way 同时记入 `coverage.json` 的 `held` 列表 |

坐标一致性核对：83,855 个匹配的 OMR 顶点与原始 OSM 节点坐标中，75,488 个偏差 ≤0.071m，75,797 个 ≤0.1m，78,835 个 ≤0.5m，80,405 个 ≤1m，最大偏差 `maxM = 12.10835m`（通常为节点在编译曲线拟合中的微调，非逐车道偏移）。**`maxM > 1m` 的存在本身就说明不能把道路中心线顶点当作厘米级车道标线。**

### 3.2 `getIntersectionSemantics(id)` → `Promise<Intersection | null>`

返回路口/连接节点语义：

- `id`：`node/<OSM node ID>`（B 类，原始节点存在于 OSM）或 `omr/<OMR 合成 ID>`（C 类，`nid >= 10^12`）。输入纯数字时若 `n >= 1e12` 会自动按 `omr/` 前缀查找，否则按 `node/` 查找。传入 `omr/...` 字符串不会被错误解析为 OSM node。
- `sourceId`：`'OMR1/<n>'`；`evidence`：`'B'`（15,030 个）或 `'C'`（23 个）。
- `kind`：`'intersection'`（≥3 个连接臂，12,836 个）或 `'transition'`（<3 个臂的道路过渡节点，2,217 个）。
- `x, z, tileId, tileAvailable, district`：游戏世界坐标与瓦片/区划状态。
- `arms`：数组 `{ roadId: 'way/...', neighbor: number, edgeIndex: number, enters: boolean, exits: boolean }`。
  - `enters` 表示从相邻边**驶入本路口**，`exits` 表示从本路口**驶出到相邻边**（有向图方向语义，可直接供车辆 AI 判断合法进出方向）。
  - **关键 ID 纪律**：`neighbor` 为负数或 `>= 1e12` 时，它是内部 OMR 顶点编号，对应 `omr/<n>`，**绝不能拼成 `node/<neighbor>` 去当真实 OSM 节点查询**。
- `restrictions`：数组 `{ from, to, via, rule, id }`（来自 OMR 图 `forbidden` 列表，包含 OSM `restriction` 关系施加的限制）。**仅 3 条 `turnRules` 生效于有向图、`restrictedWays` 为 118 条，因此 `restrictions` 为空绝不代表法律上允许转弯，只代表数据中没有显式禁止记录**。
- `mappedControlId`：若该路口位置存在 OSM `traffic_signals` 点则为 `'node/<id>'`，否则 `null`。
- `rawPositionDeltaM`：OMR 节点位置与原始 OSM 节点位置的差（米）；合成 `omr/` 节点为 `null`。

### 3.3 `getCrossingsInBounds(bounds, filters?)` 与 `getTrafficControlsInBounds(bounds, filters?)`

`bounds` 接受 `[minX, minZ, maxX, maxZ]` 或 `{ minX, minZ, maxX, maxZ }`（要求有限数且 `min <= max`，否则 `TypeError`）。

`TrafficFilters`：
- `evidence`：`('A'|'B'|'C')[]`，**默认 `['A']`**。传 `[]` 返回 `[]`。
- `kinds`：可选种类过滤（非法 kind 抛 `TypeError`）。
- `district`：可选区名精确过滤。
- `limit`：默认 `Infinity`（非负整数或 `Infinity`；`limit: 0` 立即返回 `[]`）。

读取模型：只遍历与视口相交的**已签名 4km 分块注册表键**（不会为大范围或界外视口生成无限键名）；每批最多 **4 个分块并发加载**，结果逐个追加并在达到 `limit` 时停止。任何需要的分片加载或 SHA 校验失败都会使整个 Promise **reject**（抛 `Error('E_TRAFFIC_...')`），绝不静默返回不完整结果。

返回对象主要 `kind`：

| `kind` | `evidence` | 特有字段 | 数量 |
| --- | --- | --- | ---: |
| `crossing` | A | `lon, lat, tags, roadIds, marking: 'zebra'\|'unmarked'\|'marked'\|null, connections: {evidence:'B', sharedNodes: [{nodeId, motorRoads, footways, sidewalks}]}`, `version, updatedAt` | 232 |
| `crossing_path` | A | `path: XZ[]`（世界坐标折线）、`nodeIds: string[]`、`tags`、`connections`（同上） | 85 |
| `zebra`（程序斑马线） | C | `ownerTile, vector: [dx,dz], lengthM, spanM` | 3,796 |
| `traffic_signal` | A | `lon, lat, tags, roadIds`（标签里有 `highway=traffic_signals`） | 42 |
| `bus_stop` | A | `lon, lat, tags, roadIds` | 235 |
| `mini_roundabout` | A | `lon, lat, tags, roadIds` | 16 |
| `restriction` | A | `roadIds: [fromWay, toWay], via: 'node/...', rule`（`no_left_turn` 等原始标签） | 3 |
| `stop_link` | B | `roadIds: [way], proxyId: 'bus:...'（C 类代理 ID）, offsetM` | 230 |
| `stop_proxy` | C | `roadIds: [way], generatorId, mappedId`（`mappedId` 非 null 时表示能对应到 A 类公交站 ID） | 2,374 |
| `stop_line` | C | `lengthM, spanM, vector, ownerTile` | 2,152 |
| `arrow_straight` / `arrow_left` / `arrow_right` | C | `lengthM, spanM, vector, ownerTile` | 425 / 59 / 195 |
| `vehicle_head` / `pedestrian_head` | C | `reachM, phaseCode, vector, ownerTile`（注意：`phaseCode` 只是游戏编译信号配时编码，**不是实测路口信号相位秒数**） | 2,152 / 7,254 |

## 4. 四区与 A/B/C 精确覆盖统计

### 4.1 分区覆盖明细

| 指标 | 美兰区 | 龙华区 | 琼山区 | 秀英区 | 合计 |
| --- | ---: | ---: | ---: | ---: | ---: |
| highway way 数（OMR 对齐集） | 5067 | 2136 | 1487 | 3600 | **12290** |
| 带 `lanes` 标签（A） | 185 | 244 | 149 | 246 | **824** |
| 带任意 `oneway` 键（A，含 `oneway=no`） | 1240 | 731 | 461 | 1067 | **3499** |
| 有编译横断面 `profile`（C） | 3700 | 1913 | 1340 | 2938 | **9891** |
| A 类 `mappedZebra`（标 `crossing:markings=zebra` 等斑马线的点） | 6 | 5 | 0 | 2 | **13** |
| A 类公交站 `bus_stop` | 80 | 71 | 27 | 57 | **235** |
| A 类过街点 `crossing` | 28 | 37 | 9 | 158 | **232** |
| A 类过街连线 `crossing_path` | 16 | 5 | 1 | 63 | **85** |
| A 类信号灯 `traffic_signal` | 13 | 25 | 0 | 4 | **42** |
| A 类迷你环岛 `mini_roundabout` | 0 | 12 | 0 | 4 | **16** |
| A 类转向限制关系 `restriction` | 2 | 0 | 1 | 0 | **3** |
| B 类 `stop_link`（公交站点与 C 停车代理关联） | 80 | 69 | 26 | 55 | **230** |
| B 类路口 `intersection`（≥3 臂） | 5003 | 2559 | 1381 | 3862 | **12805** |
| B 类连接节点 `transition`（<3 臂） | 761 | 425 | 410 | 616 | **2212** |
| C 类合成路口 `generatedGraph.intersection` | 4 | 7 | 3 | 9 | **23** |
| C 类程序斑马线 `zebra` | 1101 | 880 | 463 | 1343 | **3787** |
| C 类停止线 `stop_line` | 638 | 484 | 292 | 729 | **2143** |

`unassigned`（落在四区边界外的点/图元）另有：C 类 `pedestrian_head` 17、`stop_line` 9、`stop_proxy` 3、`vehicle_head` 8、`zebra` 9（合计 46 个 C 类点）；B 类图节点 `graph` 共 `intersection` 8、`transition` 5 = 13 个，C 类 `generatedGraph` 为 0。全局路口合计因此为 **15,053** 个 = 四区 15,040 + 界外 `unassigned` 13（其中 B 类 15,030 = 四区 15,017 + 界外 13，C 类 23 = 四区 23 + 界外 0；`intersection` 12,836 = B 12,813 + C 23，`transition` 2,217 全部为 B，全部核对一致）。

### 4.2 OSM 交通标签覆盖率（多口径并列，严禁混淆）

| 标签 | 四区 OMR 对齐集（12,290 条 way）中的计数 | 整个 PBF 全部 14,888 条 highway way 中的计数 | 占四区对齐集比例 |
| --- | ---: | ---: | ---: |
| `lanes`（含数值车道数） | **824** | 2,272 | **6.71%** |
| `oneway`（任意值：`yes` / `no` / `-1`） | **3,499** | 5,435 | 28.47% |
| `oneway=yes`（OMR 判定单向 `oneway=true`） | **3,435**（OMR 口径；反向重定向 `oneway=-1` 单独统计 13 条） | — | 27.95% |
| `turn:lanes`（转向车道箭头标签） | **0** | **0** | **0%** |
| `bus:lanes` / `lanes:bus` | **0 / 0** | **0 / 0** | **0%** |
| `busway` | **0** | **0** | **0%** |
| `lanes:forward` / `lanes:backward` | **0 / 0** | **0 / 0** | **0%** |
| `sidewalk`（键本身） | **2**（另有 `sidewalk:left` 1 条、`sidewalk:right` 1 条；任意 `sidewalk*` 键合计 **4** 条） | 2（加左右任意 `sidewalk*` 共 **4** 条） | **0.016%（键本身）/ 0.033%（任意 sidewalk*）** |
| `footway` | **148**（其中 `footway=sidewalk` 为 **2** 条——`coverage.json` 的 `osmSidewalkWays` 字段实际统计的是 `footway === 'sidewalk'`） | `footway` **148**（其中 `footway=sidewalk` 共 **63** 条，其余 61 条位于四区对齐集外的远郊 way） | 1.20% |
| `highway=cycleway`（自行车道 way 的道路等级值） | **18** 条 way（`coverage.json` 的 `osmCyclewayWays` 字段统计的是 `highway === 'cycleway'`，**不是 `cycleway=*` 标签键**） | **18** | 0.15% |
| `cycleway:right` 标签键 | **12** 条 | **35** | 0.10% |
| `cycleway` 标签键（`cycleway=yes/lane/...`） | **0** 条 | **17** 条（全在远郊非四区对齐集 way 上） | **0%** |
| `crossing` 标签（在 way 上） | **75** | 75 | 0.61% |
| `crossing:markings` 标签 | **68** | 68 | 0.55% |
| `width` 标签 | **5** | — | 0.04% |
| `bridge` / `tunnel` | 2,029 / 174（PBF 全 highway 口径；`runtime.bridge`/`runtime.tunnel` 按 OMR 几何单独提供） | 2,029 / 174 | — |

### 4.3 人行过街与人行道/机动车道连接证据

- A 类 `highway=crossing` 节点 232 个，其中明确标为斑马线（`crossing=zebra` 或 `crossing:markings=zebra`）的只有 **13** 个（`directZebraNodes = 13`）！
- 232 个 A 类 `crossing` 节点中，同时具备 `footways` 与 `motorRoads` 共享节点连接的有 **171** 个（`directCrossingLinks = 171`）。
- A 类 `crossing_path` 共 **85** 条，其中与机动车道共享节点连接的有 **83** 条、与人行道（`sidewalk`/`footway`）共享节点连接的有 **41** 条。
- C 类 `stop_link` 关联偏移：230 条 `stop_link` 中，公交站代理与真实公交站位置偏移 ≤2m 的有 **63** 条，最大偏移 `16.073m`。

### 4.4 `held` 数据隔离（15 条）

`coverage.json` 的 `held` 数组共 **15** 条：

1. **1 条不完整转向限制关系**：`r15772875`（`reason: "incomplete_restriction_members"`，成员含 `["n", 10845647685, "via"]` 缺失或不完整，未进入生效限制）。
2. **14 条属性冲突**：其中 **13** 条为 `direction` 冲突（OSM `oneway` 方向与 OMR 图节点顺序方向不一致），**1** 条为 `lane_count` 冲突（OSM `lanes` 与游戏横断面 `profile.lanes` 不一致）。

冲突的 road 记录本身仍可通过 `getRoadLanes` 查询（`conflicts` 字段明示冲突），但 `coverage.held` 把它们显式列出，供质量门控筛选。

### 4.5 不可用瓦片与 DriveGraph 指标

- 8855 manifest 总瓦片 2,322，其中不可用瓦片 **125** 个（`missing`），有道路几何的运行时瓦片道路 way 10,261 条，有 `profile` 的 way 9,891 条（横断面行合计 17,748 条）。
- `driveGraph`：`sourceRows` 12,104、`eligibleWays` 9,801、`nodes` 91,854、`directedEdges` 156,080、`shapeEdges` 98,701、`missingTileEdges` 1,028（因瓦片不可用而缺边的数量）、`turnRules` 3、`restrictedWays` 118、`unclassifiedWays` 0。

## 5. 后续玩法语义接口边界（供车辆 AI / NPC / 警察系统接入）

本阶段**不改写车辆物理、NPC 骨骼、警察追逐或驾驶核心系统**，但提供以下稳定的语义挂点：

1. **车辆 AI / 车道级导航**：
   - 用 `roadId`（`way/<id>`）调用 `getRoadLanes`：优先采信 `mapped`（A）中的限制标签（如 `access`/`motor_vehicle`/`vehicle`/`motorcar`），其次参考 `runtime` 的 `direction`/`order`（有向图真实可行驶方向）与 `bridge`/`tunnel`；`profile.lanes` 标为 C 类，只可用于在没有 `mapped.lanes` 时的游戏车道宽度预算。
   - 转向合法性必须结合 `Intersection.arms[].enters/exits` 与宿主 DriveGraph 的有向边判断；**`restrictions` 缺记录不等于允许转弯**（尤其全库 `turn:lanes = 0`）。
2. **NPC 过街与行走**：
   - 默认调用 `getCrossingsInBounds(bounds, { evidence: ['A'] })` 获取真实过街点/过街路径；若某个可视路口需要游戏可玩性过街，应显式申请 `evidence: ['C']` 并在 NPC 行为层标记为“程序过街点”，不能上报为现实测绘设施。
   - `crossing.connections.sharedNodes` 直接给出共享的 `motorRoads`、`footways`、`sidewalks` OSM ID，可用于把过街动作挂到人行路网节点。
3. **警察/执法玩法**：
   - `bus_stop`（A）、`traffic_signal`（A）、`restriction`（A，仅限 3 条 OSM 关系）可作为“有现实依据的事件触发位置”。
   - `stop_line`、`arrow_*`、`vehicle_head`/`pedestrian_head`（C）若用于闯红灯判定，必须清楚它们是**按编译模型放置的代理判定线**，位置与真实停止线偏差未做全量实景校准，且 `phaseCode` 不是实测信号秒数。建议执法玩法只对 A 类设施使用“现实语义”标签，对 C 类设施使用“游戏交通违规规则”标签。

## 6. 调用示例与错误处理

参见 `traffic/examples.mts`（TypeScript 示例）或下方最小 JS：

```js
const api = await createCityAPI({ baseURL: './cartography/' }); // 已初始化 POI 主索引

// 1. 查海府路附近一条路的 lane 信息（A/B/C 分开看）
const lanes = await api.getRoadLanes('way/118909018');
console.log({
  verifiedLanes: lanes?.mapped.lanes ?? null,          // A：没有标签就是 null
  derivedDirectional: lanes?.directionalLanes ?? null, // B：lanes+oneway 推导，可能为 null
  gameProfileLanes: lanes?.profile?.lanes ?? null,     // C：游戏横断面模板，不是实测
  conflicts: lanes?.conflicts ?? [],
});

// 2. 查询 1.5km × 1.5km 区域内的真实交通信号灯（默认 evidence:['A']）
const signals = await api.getTrafficControlsInBounds([-3950, -10, -2450, 1490], { kinds: ['traffic_signal'] });
console.log('A 类信号灯数：', signals.length, '全部为 A？', signals.every(s => s.evidence === 'A'));

// 3. 显式查询程序斑马线（只有显式请求 C 才会返回）
const generatedZebra = await api.getCrossingsInBounds([-5000, -1000, -3000, 1000], { evidence: ['C'], kinds: ['zebra'], limit: 20 });
```

错误码约定：

- 参数类型/范围错误：`TypeError('Invalid traffic ID' | 'Invalid traffic XZ bounds' | 'Invalid traffic evidence' | ...)`。
- 数据读取或完整性错误：`Error('E_TRAFFIC_MANIFEST_SHA')`、`E_TRAFFIC_MANIFEST`、`E_TRAFFIC_SHARD_REFERENCE`、`E_TRAFFIC_SHARD_SHA`、`E_TRAFFIC_PAYLOAD_SHA`、`E_TRAFFIC_PAYLOAD`、`E_TRAFFIC_HTTP <status> <file>`。
- 可用 `getTrafficStats()`（仅在单独 `createTraffic()` 实例上暴露；`api.getStats()` 返回 POI 索引统计）查看 `{ requests, hits, coalesced, bytes, cached, inFlight }`。M5 实测冷 `getRoadLanes` 约 **4.2ms**（含首次 manifest + roads 分片读取与 SHA 校验），热缓存 **0.0ms**。
