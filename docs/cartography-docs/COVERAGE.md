# 02 / 04 · 海口四区 POI 覆盖、字段统计、多源去重与商业落地

全部统计来自最终运行时数据（458 个 `data/tiles/*.json.gz`，共 2,836 个定位 `CityPlace`），并由 `tools/make_evidence.py` 复算写入机器可读文件 [`cartography-stats.json`](cartography-stats.json)。

## 1. 总量、来源候选与四区分布

- 输入候选：OSM 锚点 **2,289** 条 + Overture Places **556** 条 = **2,845** 条。
- 区划归属：按 `docs/fixtures/osm-districts.geojson`（`districtStatus` 全部为 `osm-working-boundary` 工作边界）用 `covers` 判定。不唯一落在四区内的 **2** 条（跨边界或界外）被挡在区外，不硬塞进某一个区。
- 多源合并：剩余候选中合并 **7** 对跨源重复，被合并 ID 进入 `aliases` 重定向，最终定位 `CityPlace` = 2845 − 2 − 7 = **2,836** 条。
- 验证状态：`mapped` **2,687** 条（94.75%）、`held` **149** 条（5.25%）。`held` 表示有空间冲突、交通/状态风险或靠近但不满足交互安全条件，**核心 API 默认返回，UI 与适配层默认显式传 `includeHeld: false` 过滤**。
- `updatedAt` 非空率：2,836 / 2,836（100%）。OSM 取元素 `timestamp`，Overture 取 `sources[].update_time` 的最大值。
- 坐标完整性：`world` 与 `lonLat` 非空均为 2,836 / 2,836，瓦片归属 `tileId = floor(x/1000)_floor(z/1000)` 经构建时断言逐条一致。

### 优先级与行政区交叉表

| 优先级 | 分类数 | 合计 | 美兰区 | 龙华区 | 琼山区 | 秀英区 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| P0 | 12 | 404 | 168 | 116 | 35 | 85 |
| P1 | 9 | 838 | 304 | 200 | 95 | 239 |
| P2 | 16 | 1594 | 621 | 421 | 133 | 419 |
| **合计** | **37** | **2836** | **1093** | **737** | **263** | **743** |

### 37 个标准分类 × 四区完整矩阵

| 级别 | 分类 ID | 中文图例 | 标签 minZoom | 总数 | mapped | held | 有名 | 可交互 proxy | 绑建筑 | 真实入口 | 美兰 | 龙华 | 琼山 | 秀英 |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| P0 | `parking` | 停车场 | 13 | **154** | 131 | 23 | 1 | 131 | 0 | 0 | 73 | 21 | 11 | 49 |
| P0 | `restaurant` | 餐饮 | 13 | **117** | 69 | 48 | 110 | 69 | 67 | 0 | 44 | 55 | 7 | 11 |
| P0 | `cafe` | 咖啡店 | 13 | **64** | 42 | 22 | 61 | 42 | 41 | 0 | 29 | 17 | 8 | 10 |
| P0 | `fuel` | 加油站 | 13 | **27** | 19 | 8 | 11 | 19 | 0 | 0 | 6 | 11 | 2 | 8 |
| P0 | `supermarket` | 超市 | 13 | **13** | 10 | 3 | 8 | 10 | 10 | 0 | 8 | 2 | 3 | 0 |
| P0 | `dealer` | 汽车销售 | 13 | **12** | 10 | 2 | 12 | 0 | 6 | 0 | 2 | 6 | 1 | 3 |
| P0 | `repair` | 汽车维修 | 13 | **6** | 6 | 0 | 6 | 0 | 1 | 0 | 1 | 3 | 0 | 2 |
| P0 | `charge` | 充电站 | 13 | **5** | 5 | 0 | 4 | 5 | 0 | 0 | 1 | 1 | 2 | 1 |
| P0 | `convenience` | 便利店 | 13 | **4** | 4 | 0 | 4 | 4 | 3 | 0 | 4 | 0 | 0 | 0 |
| P0 | `auto_service` | 汽车服务 | 13 | **2** | 2 | 0 | 2 | 0 | 0 | 0 | 0 | 0 | 1 | 1 |
| P0 | `pharmacy` | 药店 | 13 | **0** | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| P0 | `tea` | 老爸茶 | 13 | **0** | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| P1 | `bus` | 公交站 | 14 | **247** | 247 | 0 | 132 | 0 | 0 | 0 | 83 | 75 | 28 | 61 |
| P1 | `school` | 学校 | 14 | **182** | 179 | 3 | 156 | 0 | 95 | 0 | 73 | 44 | 28 | 37 |
| P1 | `sport` | 体育设施 | 14 | **143** | 139 | 4 | 49 | 0 | 0 | 0 | 39 | 26 | 13 | 65 |
| P1 | `park` | 公园 | 14 | **131** | 130 | 1 | 79 | 0 | 0 | 0 | 52 | 24 | 8 | 47 |
| P1 | `government` | 政务服务 | 14 | **51** | 51 | 0 | 28 | 0 | 47 | 5 | 24 | 6 | 6 | 15 |
| P1 | `toilet` | 公共厕所 | 14 | **25** | 25 | 0 | 1 | 0 | 0 | 0 | 9 | 7 | 4 | 5 |
| P1 | `bank` | 银行 | 14 | **23** | 23 | 0 | 20 | 0 | 17 | 0 | 11 | 9 | 2 | 1 |
| P1 | `hospital` | 医院 | 14 | **23** | 23 | 0 | 22 | 0 | 11 | 0 | 6 | 8 | 1 | 8 |
| P1 | `library` | 图书馆 | 14 | **13** | 12 | 1 | 10 | 0 | 12 | 1 | 7 | 1 | 5 | 0 |
| P2 | `neighbourhood` | 居住区 | 15 | **780** | 780 | 0 | 774 | 0 | 0 | 0 | 314 | 192 | 60 | 214 |
| P2 | `hotel` | 住宿 | 15 | **178** | 174 | 4 | 171 | 0 | 90 | 0 | 76 | 53 | 12 | 37 |
| P2 | `service` | 其他服务 | 15 | **106** | 90 | 16 | 85 | 0 | 66 | 0 | 40 | 24 | 9 | 33 |
| P2 | `attraction` | 景点 | 15 | **105** | 104 | 1 | 58 | 0 | 0 | 0 | 19 | 27 | 3 | 56 |
| P2 | `culture` | 文化场馆 | 15 | **100** | 100 | 0 | 94 | 0 | 59 | 0 | 29 | 27 | 23 | 21 |
| P2 | `retail` | 商店 | 15 | **84** | 78 | 6 | 81 | 0 | 50 | 0 | 31 | 36 | 4 | 13 |
| P2 | `mall` | 商场 | 15 | **73** | 72 | 1 | 46 | 0 | 62 | 0 | 26 | 23 | 13 | 11 |
| P2 | `transit` | 交通枢纽 | 15 | **40** | 36 | 4 | 39 | 0 | 23 | 0 | 16 | 8 | 2 | 14 |
| P2 | `landmark` | 地标 | 15 | **36** | 35 | 1 | 12 | 0 | 0 | 0 | 26 | 4 | 4 | 2 |
| P2 | `office` | 办公场所 | 15 | **36** | 36 | 0 | 33 | 0 | 31 | 0 | 18 | 11 | 2 | 5 |
| P2 | `food` | 食品饮料 | 15 | **22** | 21 | 1 | 21 | 0 | 11 | 0 | 9 | 10 | 0 | 3 |
| P2 | `market` | 菜市场 | 15 | **12** | 12 | 0 | 9 | 0 | 11 | 0 | 9 | 1 | 0 | 2 |
| P2 | `community` | 社区服务 | 15 | **10** | 10 | 0 | 7 | 0 | 9 | 0 | 2 | 2 | 0 | 6 |
| P2 | `health` | 医疗服务 | 15 | **8** | 8 | 0 | 8 | 0 | 5 | 0 | 4 | 2 | 1 | 1 |
| P2 | `parcel` | 邮政快递 | 15 | **3** | 3 | 0 | 3 | 0 | 3 | 0 | 1 | 1 | 0 | 1 |
| P2 | `hair` | 理发店 | 15 | **1** | 1 | 0 | 0 | 0 | 1 | 0 | 1 | 0 | 0 | 0 |

> **P0 重点品类诚实提示**：药店 `pharmacy` = **0**、老爸茶 `tea` = **0**。经直接扫描原始 OSM PBF（SHA256 `96455791…`）与 Overture 四个分区 GeoJSON：PBF 中 `shop=pharmacy` 或 `amenity=pharmacy` 共 **0** 个，Overture `pharmacy/chemist` 共 **0** 个；PBF 名称含“老爸茶/茶店”的 `shop/amenity` 共 **0** 个（`cuisine` 含 tea 的 4 条均为蜜雪冰城/CoCo 等珍珠奶茶，归入 `cafe`），Overture 名称也无“老爸茶/茶店”（另有 2 条同名“满聚港式茶餐厅”按 Overture `non_alcoholic_beverage_venue` 原样归入 `food`，**未把港式茶餐厅硬猜成老爸茶**）。文字名录中的老爸茶线索见下文 `sourceOnly`。

## 2. 字段级非空覆盖率

| 字段 | 非空数量（共 2,836） | 覆盖率与口径说明 |
| --- | ---: | --- |
| id / category / district / world / lonLat / tileId / sources / updatedAt / verification | 2,836 | 100%，结构性必填字段 |
| name（中文优先或原始名） | 2,157 | 76.06% |
| nameZh（中文名） | 1,865 | 65.76% |
| nameEn（英文名） | 378 | 13.33% |
| aliases 非空数组 | 2,157 | 76.06% |
| subcategory（原始标签子类） | 2,821 | 99.47%（15 条 Overture 无 basic_category，打 `unclassified` flag） |
| confidence 非 null | 555 | 19.57%（全部来自 Overture 原始 confidence；OSM 无该字段一律为 null，不伪造置信度分数） |
| operatingStatus != unknown | 12 | 0.42%（全部 12 条来自 Overture `operating_status=open`，其余 2,824 条为 `unknown`） |
| road（投影最近机动车道） | 2,575 | 90.80%（有路名 1092 条） |
| building（关联建筑轮廓） | 731 | 25.78%：`contains` 487 条、`nearby`（8m 内）244 条；其中 `facade` 临街立面推断 511 条（`basis: inferred-road-facing-edge`） |
| entrance（真实 `entrance` 节点） | 6 | 0.212%（仅 6 处，缺真实测绘时保持 null） |
| site（地块/屋顶/建筑外环） | 149 | 5.25%：`mapped-area` 89、`building` 48、`roof` 12 |
| legacy（旧加油站模型关联） | 25 | 0.88%（25 个旧 `fuelStation` 模型挂接，标注为非入口推断） |
| flags 非空 | 1,447 | 51.02% |

### `flags` 风险与来源标记分布

| flag | 数量 |
| --- | ---: |
| `long-last-metre` | 1,064 |
| `no-road-in-range` | 261 |
| `road-ambiguity` | 145 |
| `interaction-needs-review` | 98 |
| `coincident-review` | 26 |
| `ambiguous-building` | 24 |
| `unclassified` | 15 |
| `canopy-not-plot` | 12 |
| `cross-source-match` | 7 |
| `restricted` | 7 |
| `multiple-entrances` | 6 |
| `state-conflict` | 4 |
| `unavailable-tile` | 2 |

补充说明：
- `long-last-metre`（1,064 条）：POI 到最近投影机动车道的垂距 > 45m。这些店往往藏在巷内、商场内部或小区深处，不能把导航终点直接设到店中心的点坐标。
- `no-road-in-range`（261 条）：125m 范围内无可用地面机动车道，`getNavigationTarget` 仍可基于附近步行/最近可用道路判断，但无 `road` 的条目 `getNavigationTarget` 返回 `null`。
- `road-ambiguity`（145 条）：存在另一条机动车道与最近道路距离差 < 1m（如平行辅路/上下匝道），道路归属有歧义。
- `coincident-review`（26 条）：Overture 坐标完全重合（距离 ≤1m）但名称不相同的两个 POI，疑似地理编码默认点。保留记录但**禁止绑定经济交互**（`binding: none`）。

## 3. 游戏交互绑定状态（两种动作口径严格分开）

`interaction.action` 字段表示该**类别在游戏规则里对应的动作类型**；而 `interaction.binding === 'proxy'` 才表示数据层判定**可以挂交互代理点**（排除了 `held`、`restricted`、`state-conflict`、`unavailable-tile`、`unclassified`、`coincident-review`、`no-road-in-range` 以及 `interaction-needs-review`）。

| 动作 | 全量 `interaction.action` 计数（含未开放绑定） | 实际 `binding === 'proxy'` 可挂代理数 | 说明 |
| --- | ---: | ---: | --- |
| `park`（停车） | 154 | **131** | 停车场动作半径 7m |
| `eat`（就餐） | 117 | **69** | 餐饮半径 4m |
| `drink`（饮品） | 64 | **42** | 咖啡/老爸茶类半径 4m |
| `refuel`（加油） | 27 | **19** | 27 个加油站中 12 个 `building=roof` 顶棚被标 `canopy-not-plot`，最终 19 个开放 `refuel` proxy，锚点取道路接近点（≤45m 内） |
| `charge`（充电） | 5 | **5** | 5 个充电站全部开放 proxy |
| `shop`（购物） | 17 | **14** | 便利店 4 + 超市 10（3 个超市因审查 flag 未开） |
| `none` / 未绑定 | 2452 | —（`binding: none` 共 2,556 条） | 公共服务、住宿、景点等不设默认经济动作 |
| **合计** | **2,836** | **280** | `binding` 交叉表：`mapped\|proxy` = 280、`mapped\|none` = 2407、`held\|none` = 149 |

**游戏功能边界（重要）**：`binding: 'proxy'` 只表示「数据层允许挂代理交互点」，**不代表宿主 PROJECT INTERFACE 的经济/库存/扣费系统已自动接入**。R25 独立客户端已通过 `runtime.mjs`（`bindCity`）把 `shop`/`eat`/`drink`/`refuel`/`charge`/`park` 接入 Living World 账本并完成 9/9 实机交易验证（详见 [`RUNTIME-EVIDENCE.md`](RUNTIME-EVIDENCE.md)）。商品价格、扣费金额、补货规则均为虚构玩法，现实名称与坐标是真实数据。在 `31c60b3` 宿主上，本专项**不擅自改写 Claude 的经济系统**，只通过 `canInteract(id)` 和 `appendInteractionTargets` 提供能力查询与可挂载目标。

## 4. 多源匹配与去重报告

匹配与去重原则（`tools/build.py` 的 `match_decision` / `dedup`）：

1. **绝不按品牌、网格或建筑合并**；同楼两家沙县小吃、两家奶茶店或同一连锁不同分店保留独立 ID。
2. **不做传递闭包（transitive union）**：只合并两两互认的唯一候选对，防止 A≈B、B≈C 把整条街串成一家店。
3. 同名同址且属于同一来源提供方（两个 OSM 节点或两个 Overture 点）默认标 `same-provider-review` **不合并**（唯一例外：`hotel`/`neighbourhood` 类、距离 ≤8m、规范名长度 ≥3 完全相同、双方无 flag、OSM node 精确落在同名 OSM way 多边形内部）。
4. 跨源（OSM × Overture）合并必须同时满足：同 `category`、同 `district`、无冲突 flag、规范化名称集合有交集且最长共同名长度 ≥3、距离 ≤12m、双方互不为对方的其他候选（`count[id] === 1`）。满足后保留 OSM ID 为主 ID，Overture ID 进入 `aliases`，Overture `sources` 记录并入 `sources`，双方 `aliases` 合并，打 `cross-source-match` flag。

### `nearby-review.json` 审查对明细（数组长度 `len = 114`）

| 判定类别 | 数量 | 处理 |
| --- | ---: | --- |
| `merged` | 7 | 通过唯一候选检验并实际合并（即主库减少的 7 条，7 个 `alias`） |
| `same-provider-review` | 46 | 同一数据源内相近同名，保留两条待人工/实景核对 |
| `conflict` | 34 | 类别或行政区不一致（100m 邻域检索中的近邻不同类） |
| `different-name` | 12 | 名称不匹配（仅保留距离 ≤2m 或名称有交集的近距离记录用于审查） |
| `review` | 12 | 跨源同名但距离 >12m、名称长度 <3 或类别在排除列表（公交站/停车场/小区/地标等） |
| `ambiguous` | 3 | 候选不唯一（一对多或多对一），为避免错误合并而全部保留原样 |
| **合计** | **114** | 与 `nearby-review.json` 的 `len()` 完全一致 |

已合并的 7 对示例（保留 OSM 主 ID ← 合并的 Overture ID）：

- `osm:node/12305196545` ← `osm:way/1329988578`（距离 4.841m）
- `osm:node/12305196655` ← `osm:way/1329988605`（距离 0.61m）
- `osm:node/12334525674` ← `osm:way/1333209970`（距离 1.868m）
- `osm:node/12334526068` ← `osm:way/1333209982`（距离 3.067m）
- `osm:node/12334942172` ← `osm:way/1333245828`（距离 4.911m）
- `osm:node/13272010102` ← `osm:way/481033464`（距离 2.302m）
- `osm:node/7681513344` ← `ov:978f59b3-26e8-4502-ac9f-2c14757126f1`（距离 10.07m）

### 同一建筑多个地点不合并（`sharedBuildings`）

- 有 **60** 栋游戏建筑轮廓（`building.id`）关联了 **2 个及以上** POI。
- 每栋关联 POI 数分布：2 个 POI 的建筑 40 栋, 3 个 POI 的建筑 12 栋, 4 个 POI 的建筑 5 栋, 5 个 POI 的建筑 1 栋, 7 个 POI 的建筑 2 栋。
- 典型真实例子（同楼多店/多业态全部保留独立 `CityPlace`）：
- `b:-10_-4:89`：天空之山卷宗书店（`retail`，osm:node/12315826514）；DOO咖啡厅（`cafe`，osm:node/12315826515）；Matata Coffee（`cafe`，osm:node/12315826860）；卷宗盒子展览区（`library`，osm:node/12315826882）；天空之山驿站（`library`，osm:way/1166044651）
- `b:-10_0:289`：海口希尔顿酒店（`hotel`，osm:node/11496691251）；Hilton Haikou（`hotel`，ov:3153efcc-8ce2-4a8b-abc5-b1901ac25da6）
- `b:-10_0:482`：海南中信化工有限公司海口办公室（`office`，osm:node/11380845233）；百方大厦（`office`，osm:way/543891737）；星巴克宜欣城店（`cafe`，ov:545b65ba-1b93-402a-abf9-9948c3a284b2）；Sofitel Hotel Haikou（`hotel`，ov:e5cc378a-35c3-4ca1-bd9a-6d77359aaaa6）
- `b:-12_1:945`：漳禾酒店（`hotel`，osm:node/11786853669）；海秀街道（`culture`，ov:d5b13bb9-7908-4867-80dd-55767b0a3846）
- `b:-12_5:247`：（无名）（`food`，osm:node/6902833865）；（无名）（`mall`，osm:way/784084198）

注：对于 Overture 英文名与 OSM 中文名指向同一家酒店但距离超过 12m、或名称交集不足的情形（例如某酒店英文条目与中文条目），本专项选择**保守不合并**并保留各自来源 ID，也不纳入 `sharedBuildings` 强制去重，避免误伤同楼不同商户。

## 5. 八个代表性片区邻域样本（真实名称、ID 与坐标）

### 府城（忠介路—中山路片区）

- 采样圆心 WGS84：`[110.3505, 20.0026]`，世界坐标 XZ：`[-4340.29, 2982.64]`，半径：**1200m**（邻域圆采样，非行政区划边界）
- 范围内 POI：**41** 个（`mapped` 40，`held` 1，有名称 38）
- 主要类别 Top 5：culture 10, bus 6, school 5, park 3, hotel 3
- 最近的真实样本（前 8 个，按距离排序）：
  - `ov:42beefee-927f-4a7e-b909-cf956fe68e97` · 海瑞故居（清正园） · `culture` · 琼山区 · WGS84 `[110.349381, 20.003593]` · 距圆心 160.98m · `mapped`
  - `osm:way/1389532885` · 琼台书院 · `park` · 琼山区 · WGS84 `[110.3520459, 20.0014175]` · 距圆心 208.49m · `mapped`
  - `ov:f60cd7c1-c360-40ce-b9fb-e2f3838baa2b` · 海口 瓊台書院 · `culture` · 琼山区 · WGS84 `[110.3523169, 20.0013101]` · 距圆心 238.17m · `mapped`
  - `ov:a794c9ad-5f33-407a-9383-6940536fa258` · 海口 瓊台書院 · `culture` · 琼山区 · WGS84 `[110.3509283, 20.0049272]` · 距圆心 262.91m · `mapped`
  - `osm:node/12361353785` · 府城街道 · `neighbourhood` · 琼山区 · WGS84 `[110.3492063, 20.0050129]` · 距圆心 300.76m · `mapped`
  - `osm:node/10065676011` · （无名，显示类别） · `school` · 琼山区 · WGS84 `[110.3467487, 20.0038869]` · 距圆心 417.67m · `mapped`
  - `osm:node/9964109438` · 琼山中学 · `school` · 琼山区 · WGS84 `[110.3547621, 20.0036994]` · 距圆心 462.25m · `mapped`
  - `ov:23270e01-3920-4dea-88fe-5af8a399a5cb` · 星巴克 · `cafe` · 琼山区 · WGS84 `[110.3451669, 20.0023765]` · 距圆心 558.32m · `held`

### 海甸岛

- 采样圆心 WGS84：`[110.324, 20.063]`，世界坐标 XZ：`[-7111.84, -3741.06]`，半径：**2500m**（邻域圆采样，非行政区划边界）
- 范围内 POI：**478** 个（`mapped` 466，`held` 12，有名称 384）
- 主要类别 Top 5：neighbourhood 179, parking 38, park 30, hotel 25, school 22
- 最近的真实样本（前 8 个，按距离排序）：
  - `osm:node/13112630229` · 中国联通 · `retail` · 美兰区 · WGS84 `[110.3233125, 20.0632973]` · 距圆心 79.15m · `mapped`
  - `ov:235c96d8-7938-4201-ab2b-a17de578a956` · 海南大学旅游学院 · `hotel` · 美兰区 · WGS84 `[110.3240191, 20.0622168]` · 距圆心 87.21m · `mapped`
  - `osm:way/334250877` · 旅院食堂 · `restaurant` · 美兰区 · WGS84 `[110.3236375, 20.0622472]` · 距圆心 91.98m · `mapped`
  - `osm:node/2271289849` · 南国超市 · `supermarket` · 美兰区 · WGS84 `[110.3234521, 20.0641677]` · 距圆心 142.06m · `mapped`
  - `osm:way/1441621561` · （无名，显示类别） · `mall` · 美兰区 · WGS84 `[110.3238021, 20.0643972]` · 距圆心 156.91m · `mapped`
  - `osm:node/6203833785` · chinese 7-eleven · `convenience` · 美兰区 · WGS84 `[110.3235035, 20.0643918]` · 距圆心 163.4m · `mapped`
  - `osm:node/6203833786` · Food Market · `restaurant` · 美兰区 · WGS84 `[110.3231426, 20.0643013]` · 距圆心 170.37m · `mapped`
  - `osm:node/2271289850` · 咖啡乌海口百花谷餐厅 · `cafe` · 美兰区 · WGS84 `[110.3220806, 20.0644675]` · 距圆心 258.81m · `held`

### 国贸（金贸—国贸商圈）

- 采样圆心 WGS84：`[110.321, 20.0325]`，世界坐标 XZ：`[-7425.59, -345.81]`，半径：**1200m**（邻域圆采样，非行政区划边界）
- 范围内 POI：**112** 个（`mapped` 106，`held` 6，有名称 101）
- 主要类别 Top 5：neighbourhood 17, hotel 16, bus 11, retail 11, restaurant 9
- 最近的真实样本（前 8 个，按距离排序）：
  - `osm:node/4179824926` · 国家税务总局海南省税务局 · `government` · 龙华区 · WGS84 `[110.3213478, 20.0327803]` · 距圆心 47.92m · `mapped`
  - `osm:node/1875783189` · （无名，显示类别） · `bus` · 龙华区 · WGS84 `[110.3220077, 20.0336427]` · 距圆心 165.19m · `mapped`
  - `osm:node/1875783187` · （无名，显示类别） · `bus` · 龙华区 · WGS84 `[110.3232653, 20.0320574]` · 距圆心 241.99m · `mapped`
  - `ov:d5b498b5-0529-446b-8083-285a3874c312` · Fule Restaurant Guomao 富乐鸡饭店国贸 · `restaurant` · 龙华区 · WGS84 `[110.31875, 20.031528]` · 距圆心 259.0m · `mapped`
  - `ov:43fe4322-d008-4608-8f06-6b8675d4d39b` · Sharky Haikou · `food` · 龙华区 · WGS84 `[110.3200989, 20.0302811]` · 距圆心 264.38m · `mapped`
  - `ov:474fc1de-86d4-446f-894b-b3a1f5d6d70d` · Hainan · `culture` · 龙华区 · WGS84 `[110.32398, 20.03342]` · 距圆心 328.06m · `mapped`
  - `osm:way/1348091396` · （无名，显示类别） · `sport` · 龙华区 · WGS84 `[110.3189855, 20.0348479]` · 距圆心 335.71m · `mapped`
  - `osm:node/3673313350` · 龙华区人民政府 · `government` · 龙华区 · WGS84 `[110.3243929, 20.0329648]` · 距圆心 358.6m · `mapped`

### 海府路沿线

- 采样圆心 WGS84：`[110.349, 20.028]`，世界坐标 XZ：`[-4497.17, 155.12]`，半径：**1500m**（邻域圆采样，非行政区划边界）
- 范围内 POI：**176** 个（`mapped` 161，`held` 15，有名称 136）
- 主要类别 Top 5：bus 26, neighbourhood 21, mall 19, hotel 18, restaurant 15
- 最近的真实样本（前 8 个，按距离排序）：
  - `osm:node/1877863505` · （无名，显示类别） · `bus` · 美兰区 · WGS84 `[110.3502563, 20.0260814]` · 距圆心 250.76m · `mapped`
  - `osm:node/12361352897` · 海府街道 · `neighbourhood` · 美兰区 · WGS84 `[110.3477043, 20.0301163]` · 距圆心 271.78m · `mapped`
  - `osm:node/1877863511` · （无名，显示类别） · `bus` · 美兰区 · WGS84 `[110.3458429, 20.0284301]` · 距圆心 333.64m · `mapped`
  - `osm:way/738518647` · 名门广场 · `neighbourhood` · 美兰区 · WGS84 `[110.3478463, 20.0251777]` · 距圆心 336.55m · `mapped`
  - `osm:way/1238738723` · 三优花园 · `neighbourhood` · 美兰区 · WGS84 `[110.3495695, 20.0248015]` · 距圆心 361.0m · `mapped`
  - `ov:989e421a-9096-4b62-866a-eefb076eb08e` · 海口大唐養生會館 · `sport` · 美兰区 · WGS84 `[110.3455723, 20.029146]` · 距圆心 380.51m · `mapped`
  - `ov:541466b4-e4d8-4377-9cc5-f0599731d962` · Main Plaza · `mall` · 美兰区 · WGS84 `[110.3474367, 20.0248505]` · 距圆心 386.85m · `mapped`
  - `osm:node/4789273021` · 38 · `bus` · 美兰区 · WGS84 `[110.3456523, 20.0301212]` · 距圆心 422.31m · `mapped`

### 秀英（秀英大道—海秀路片区）

- 采样圆心 WGS84：`[110.29, 20.023]`，世界坐标 XZ：`[-10667.78, 711.72]`，半径：**1800m**（邻域圆采样，非行政区划边界）
- 范围内 POI：**179** 个（`mapped` 176，`held` 3，有名称 143）
- 主要类别 Top 5：neighbourhood 86, bus 25, attraction 13, school 9, service 7
- 最近的真实样本（前 8 个，按距离排序）：
  - `osm:node/11792773470` · （无名，显示类别） · `bus` · 龙华区 · WGS84 `[110.2905041, 20.0231457]` · 距圆心 55.16m · `mapped`
  - `osm:way/1235354306` · 滨海悦湾 · `neighbourhood` · 秀英区 · WGS84 `[110.2888171, 20.0238049]` · 距圆心 152.76m · `mapped`
  - `osm:node/11792772570` · （无名，显示类别） · `bus` · 龙华区 · WGS84 `[110.2902779, 20.021276]` · 距圆心 194.1m · `mapped`
  - `ov:541b037f-a443-4bff-a6c7-b30597851df4` · 星巴克 · `cafe` · 龙华区 · WGS84 `[110.2902251, 20.0207857]` · 距圆心 247.62m · `mapped`
  - `osm:way/1235354303` · 滨海电力城 · `neighbourhood` · 龙华区 · WGS84 `[110.2916666, 20.0213046]` · 距圆心 256.91m · `mapped`
  - `osm:way/1235354304` · 宝安·滨海豪庭 · `neighbourhood` · 龙华区 · WGS84 `[110.2904285, 20.0252946]` · 距圆心 259.34m · `mapped`
  - `osm:way/1235354307` · 金域湾畔 · `neighbourhood` · 秀英区 · WGS84 `[110.2887057, 20.0252987]` · 距圆心 289.49m · `mapped`
  - `osm:way/1235354309` · 罗牛山·玖悦台 · `neighbourhood` · 秀英区 · WGS84 `[110.2872988, 20.0236643]` · 距圆心 292.02m · `mapped`

### 普通住宅区：海甸岛万兴路—海恒路

- 采样圆心 WGS84：`[110.3175, 20.067]`，世界坐标 XZ：`[-7791.65, -4186.34]`，半径：**900m**（邻域圆采样，非行政区划边界）
- 范围内 POI：**63** 个（`mapped` 62，`held` 1，有名称 58）
- 主要类别 Top 5：neighbourhood 30, school 6, hotel 4, restaurant 3, sport 3
- 最近的真实样本（前 8 个，按距离排序）：
  - `osm:way/1390061409` · 九九海景花园 · `neighbourhood` · 美兰区 · WGS84 `[110.3175125, 20.0669372]` · 距圆心 7.12m · `mapped`
  - `osm:way/1390061410` · 伊甸家园 · `neighbourhood` · 美兰区 · WGS84 `[110.3163984, 20.0666931]` · 距圆心 120.17m · `mapped`
  - `osm:way/1390061407` · 瑞州嘉园 · `neighbourhood` · 美兰区 · WGS84 `[110.3186842, 20.0669795]` · 距圆心 123.87m · `mapped`
  - `osm:way/1390261135` · 红泥月亮湾花园 · `neighbourhood` · 美兰区 · WGS84 `[110.3169398, 20.0681213]` · 距圆心 137.89m · `mapped`
  - `osm:way/1390061406` · 滨海华庭 · `neighbourhood` · 美兰区 · WGS84 `[110.3192272, 20.0662937]` · 距圆心 197.01m · `mapped`
  - `osm:way/1390061408` · 兆南绿岛家园 · `neighbourhood` · 美兰区 · WGS84 `[110.3168093, 20.0650948]` · 距圆心 224.06m · `mapped`
  - `osm:way/1390261134` · 海口市滨海第九小学美丽沙分校 · `school` · 美兰区 · WGS84 `[110.3191628, 20.0683411]` · 距圆心 229.2m · `mapped`
  - `osm:way/1390061404` · 海口景山学校（海甸分校） · `school` · 美兰区 · WGS84 `[110.3187201, 20.0647748]` · 距圆心 278.64m · `mapped`

### 城中村：秀英区业里村（实测观察点）

- 采样圆心 WGS84：`[110.2664501, 19.9880968]`，世界坐标 XZ：`[-13130.78, 4597.13]`，半径：**900m**（邻域圆采样，非行政区划边界）；同圆心 800m 半径内仅 **2** 个
- 范围内 POI：**4** 个（`mapped` 4，`held` 0，有名称 3）
- 主要类别 Top 5：neighbourhood 1, service 1, parcel 1, school 1
- 最近的真实样本（前 4 个，按距离排序）：
  - `osm:way/480841974` · 业里村 · `neighbourhood` · 秀英区 · WGS84 `[110.2663156, 19.9878232]` · 距圆心 33.55m · `mapped`
  - `ov:f463d29c-602e-43fb-8d12-3483343ec3a4` · JHONO Industry&Trade construction machine from China · `service` · 秀英区 · WGS84 `[110.267395, 19.9865801]` · 距圆心 195.63m · `mapped`
  - `osm:way/1116949809` · 中国邮政 · `parcel` · 秀英区 · WGS84 `[110.2691755, 19.9951827]` · 距圆心 838.72m · `mapped`
  - `osm:way/1116949847` · （无名，显示类别） · `school` · 秀英区 · WGS84 `[110.2601102, 19.9832606]` · 距圆心 854.1m · `mapped`

### 商业街：中山路骑楼老街

- 采样圆心 WGS84：`[110.342, 20.0448]`，世界坐标 XZ：`[-5229.28, -1715.04]`，半径：**900m**（邻域圆采样，非行政区划边界）
- 范围内 POI：**81** 个（`mapped` 67，`held` 14，有名称 69）
- 主要类别 Top 5：hotel 10, restaurant 9, park 8, service 7, neighbourhood 7
- 最近的真实样本（前 8 个，按距离排序）：
  - `ov:7eda1602-051b-4158-b021-7299bdd8bd3b` · The Westin Haikou · `hotel` · 美兰区 · WGS84 `[110.342, 20.0458]` · 距圆心 111.32m · `held`
  - `ov:ede6c48a-edd3-4144-b765-22fba49f25c6` · 海南省国兴中学（Hainan Guoxing Middle School · `school` · 美兰区 · WGS84 `[110.342, 20.0458]` · 距圆心 111.32m · `held`
  - `ov:7b2bf4fa-5d19-40ae-8b51-792b13a8e599` · 海口华彩华邑酒店 · `hotel` · 美兰区 · WGS84 `[110.3415084, 20.0429097]` · 距圆心 216.62m · `mapped`
  - `ov:5a8fa398-75f8-4e9c-9969-fb02e22bea08` · Hainan University · `service` · 美兰区 · WGS84 `[110.3420029, 20.0428002]` · 距圆心 222.62m · `held`
  - `ov:e8a7b0d7-4cac-4dce-8415-27580fe9d77f` · ဝင့်ဝါ အဆီကျ မြန်မာပြည်ထုတ်ကုန် · `service` · 美兰区 · WGS84 `[110.3420029, 20.0428002]` · 距圆心 222.62m · `held`
  - `ov:1633948f-7359-49b2-95ef-b4f7ecc6b226` · NH Haikou Meilan Airport Hotel · `hotel` · 美兰区 · WGS84 `[110.342, 20.0428]` · 距圆心 222.64m · `held`
  - `ov:7fc5a3ef-2d02-4253-9d1b-8862ac28b578` · Hainan Tropical Wildlife Park and Botanical Garden · `park` · 美兰区 · WGS84 `[110.342, 20.0428]` · 距圆心 222.64m · `held`
  - `ov:bbd943af-43af-42e8-a396-dd24540c054d` · Island Bike Shop and Cafe · `retail` · 美兰区 · WGS84 `[110.342, 20.0428]` · 距圆心 222.64m · `held`

## 6. 无可靠坐标的公开名录线索（`sourceOnly`，共 162 条）

来自 ATLAS-III `POI-FACTS.jsonl`（R1/R7）、`PLANNED-GROCERY-SITES.jsonl` 和 `BUS-CHANGE-EVIDENCE.jsonl` 的文字事实只有名称、类别、区名、日期与 URL，原始坐标字段为 0。**本专项不为它们生成坐标**，统一存于 `data/unlocated.json.gz`，通过 `api.searchUnlocated(query)` 单独查询，返回固定字段：

```json
{"id": "r7-...", "name": "...", "category": "old_dad_tea", "district": "meilan", "url": "https://...", "date": "...", "status": "...", "location": null, "use": "review-only"}
```

- `category === 'old_dad_tea'` 共 **22** 条（例如「幸福老爸茶」「南珍茶楼·海南传统老爸茶(琼山店)」「御茗香茶楼(文明东店)」）。
- `name` 字面包含“老爸茶”三个字的共 **14** 条（例如某些店名写“XX茶楼(文明东店)”但类别为 `old_dad_tea`，而名字本身不含“老爸茶”三字，所以 `searchUnlocated('老爸茶')` 匹配 `name`/`category`/`district` 时返回 **14** 条——E2E 真机实测 `unlocatedDadTeaCount = 14`）。
- 所有 162 条 `location` 均为 `null`、`use` 均为 `'review-only'`，**永远不会作为地图 POI 点显示，也不会绑定交互**。后续只有找到带开放许可的精确坐标（如 OSM 补充测绘或合法授权地理编码核对）并经过去重，才能把它们升格为 `CityPlace`。

| `category` | 条数 |
| --- | ---: |
| `coconut_chicken` | 4 |
| `coconut_dessert` | 3 |
| `community_commerce` | 3 |
| `dessert` | 3 |
| `discount_grocery` | 8 |
| `elder_meal` | 8 |
| `farmers_market` | 14 |
| `fermented_vinegar` | 3 |
| `hainan_chicken` | 7 |
| `hainan_noodle` | 5 |
| `hainan_snacks` | 1 |
| `market` | 3 |
| `market_host` | 5 |
| `market_registry_public_service` | 51 |
| `night_market` | 5 |
| `old_dad_tea` | 22 |
| `pepper_soup_rice` | 3 |
| `public_reading` | 6 |
| `public_sport` | 1 |
| `restaurant` | 5 |
| `seafood_farm` | 1 |
| `wholesale_market` | 1 |
| **合计** | **162** |
