# 海口市 OSM 数据包 · 2026-12-12

**范围是同一快照里的 OSM 海口市行政关系 r2784613，不是法律或地籍边界。** 包含水域。四区合并与市界的对称差为 0；按 UTM 49N 算约 2546.703 km²。只表示所选数据库已记录的对象，不代表现实建筑无遗漏。经纬度顺序为 lon,lat，WGS84（EPSG:4326）；面积、长度、邻近关系使用 EPSG:32649。禁止把经纬度直接当米。

## 取数、许可与复跑

- 数据及该 OSM 派生库：© OpenStreetMap contributors · [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/)，[署名要求](https://www.openstreetmap.org/copyright)。展示时保留清晰署名和许可链接；对外使用或分发前核查派生数据库的同许可、提供获取方式等义务，不与授权不兼容的库合并。此声明不对仓库其他来源或软件重新授权。
- 2026-12-13 云端自 [Geofabrik Hainan](https://download.geofabrik.de/asia/china/hainan/) 取得 [hainan-261212.osm.pbf](https://download.geofabrik.de/asia/china/hainan/hainan-261212.osm.pbf)，10,282,241 字节；[原站 MD5](https://download.geofabrik.de/asia/china/hainan/hainan-261212.osm.pbf.md5) 匹配 1a7ea66468ee53599210ea0b0bff9d5c，SHA-256 61da854793acbb4d53d31fce00d14beba2cc175d47cc42285b58fc1fd0d940be。原站会轮换归档；下载不到时须找同哈希副本，不能以 latest 冒充。PBF 复制时刻 2026-12-12T21:21:21Z，所选对象最后编辑跨度 2008-04-10 至 2026-12-12，**不是建造时间或实测时间**。
- 不保留编辑者身份。原 OSM 中可有公开机构联系方式、地址或设施标签，游戏导入仅取必要字段，不应默认展示原始标签值。没有高德、百度、Esri 或游戏客户端资源。
- 在 data/haikou 下执行；输出写入新的空目录。数据无需上游 PBF 即可导入或验收。

```sh
# Python 3.12.16
python -m pip install osmium==4.4.0 shapely==2.2.0 pyproj==3.8.0 numpy==2.5.5
python tools/osm_verify.py .
python tools/osm_links.py .
# 仅重建时需要：
curl -fL https://download.geofabrik.de/asia/china/hainan/hainan-261212.osm.pbf -o hainan.osm.pbf
python tools/osm_extract.py hainan.osm.pbf fresh
python tools/osm_verify.py fresh --write
python tools/osm_links.py fresh --write
```

## 直接导入

```python
from pathlib import Path
import gzip, json
def objects(layer):
    for path in sorted(Path(layer,'osm').glob('*.geojson.gz')):
        with gzip.open(path, 'rt', encoding='utf8') as stream:
            for f in json.load(stream)['features']:
                yield f['id'], f['geometry'], f['properties']
with gzip.open('compounds/osm-membership.json.gz','rt') as f:
    assignments={r['id']:r for r in json.load(f)}
for k, geom, props in objects('buildings'):
    print(k, props['tags'].get('building:levels'), assignments[k]['compound'])
    break
```

- 49 个非空分片，文件名为 xiuying、longhua、qiongshan、meilan。每层每个 ID 只出现一次；按内部代表点归区，代表点在市外时按固定区序首个相交分片，**跨区读取需要合并分片再空间索引**。按相交筛选，保留触边和跨界对象原形，例如海南岛大面；crosses_city 表示并非整面/整线均在市内。只做无损环方向调整和 WGS84 序列化，关系面由 libosmium 组装，闭合 way 的面/线判断见 osm_extract.py:polygon。无效对象隔离，不矫形，不截断楼栋。
- Feature.id 是 n/w/r 加十进制 OSM ID，properties.tags 是原标签；version、timestamp 是原对象元数据。道路等带原顺序 nodes 可重建共享节点，不要把几何相交直接作互通；若面环方向调整，nodes 仍为上游引用顺序。area_m2、length_m 为完整对象测算，不能直接当市内面积、里程或施工尺寸。
- 13 个主题视图按 ID 去重后 30,280 条：5,056 节点、25,072 way、152 个关系面。不同层可能出现同一 ID，不得叠加计数。relations/osm-members.json.gz 提供 216 个相关关系的原成员及角色（含路线、边界、限制等）；成员可能在市外或没有独立标签，**这不是引用闭包或可直接导航的图**。没有把无标签原始节点独立制作成 POI。
- buildings 3,961 条（含屋顶、坝体、建设中等，不等于实体楼栋总数），building-parts 253 条，不可叠加为栋数。2,571 条只给 building=yes，243 条有 building:levels，88 条有 height，楼面没有 building:colour、building:material；只有 2 条含 start_date。缺失不补猜。
- roads 12,290 条 highway 线，含 footway 1,658、service 1,570、construction 176，不是全部可通车。仅 5 条含 width，0 条含 width:carriageway。**切勿据估宽切楼。** road-features 含桥、隧道、节点和道路面等；transit 含站点、轨道等设施；access 包括入口、栏杆等。hydrography、coastline、green、landuse 表示水、海岸、绿地和用地主题。landuse 也含行政面，不得直接涂满地形。其他带标签对象在 other。
- compounds 是 2,543 个住宅、学校、商业、机构、施工等地块候选，其中住宅用地 1,822，800 个含 name；不是 2,543 个实测小区。poi 的 3,551 条广义设施/地名包含岛屿、运动场、大地块和线/面，非商户数。将 amenity、shop、tourism、healthcare、public_transport 等按需筛选，勿按同名直接合并。 
- validation/osm-intake.json 记各层数量；osm-verified.json 记全部分片及控制文件的 SHA-256、缺失、几何读回。osm-quarantine.json 有 5 个省级原始输入组装问题：3 个无效非海口关系（r13045615、r13053695、r2417005）；国家和省关系 r270056、r2128285 在省提取中无法组装。不是海口内有 5 栋无效建筑。

## 关联和保护：只读、可撤回

- compounds/osm-membership.json.gz 每栋的 coverage 为 [地块ID,重叠占楼面积比] 数组；最大比例 ≥98% 且第二名 ≤2% 才给 compound（1,963），部分或嵌套 89，未匹配 1,909；均为推断，不是权属。direct 是该建筑自身的材料、楼层等白名单标签，不覆盖。compounds/osm-profiles.json.gz 提供地块自身名称及土地/设施语义，可按 compound 作为共享上下文；不将地块用途硬写到单楼。17 块地、72 个楼面边界 1.5m 内有入口/闸口候选，不代表可通车。
- poi/osm-links.json.gz 选 2,551 个点/面设施（排除大行政单元和 >50,000 m² 大面等）；building_covers 仅表投影完整覆盖，含自身同 ID。520 个有覆盖，其中 99 个有覆盖且非自引用。axis 是 60m 内最近的任意 highway 线及距离（米），不是法定出入口。没有证据的颜色、材料、年代留空。
- validation/osm-protected-pairs.json.gz 为只读 F 式审查队列，不是引擎碰撞验收。STRtree 全分片索引后做精确投影相交：建筑内部与道路轴线相交长度 >1cm 共 223 对（92 对 footway，20 对含 tunnel 或 building_passage，可能合法），楼面-楼面 39、楼面-水面 3（>0.01m²），墙线穿轴 5、墙线穿楼 1。保留层级、隧道和桥梁线索，**全部 retain_and_review，零自动几何修复**；尚不包含停车、树木、游戏派生设施及完整路幅。退回时不用关联表即可。validation/osm-links.json 记全分片输入哈希与派生文件哈希。

