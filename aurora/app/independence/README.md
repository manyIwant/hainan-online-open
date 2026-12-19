# 海口行车手记 · Aurora 独立车队 1.0

在 macOS 上运行本目录的 `Play.command`，需要 Node.js 22 或更新版本。源码检出时会自动安装两个锁文件中的依赖。离线包已包含依赖。也可在 aurora 目录执行以下命令，浏览器访问 [长堤路](http://127.0.0.1:4785/app/independence/index.html)。

```sh
npm ci --ignore-scripts
npm --prefix app/independence ci --ignore-scripts
node tools/serve_aurora.mjs 4785
```

默认驾驶海府路 1988 三脚猫。按 F 接单，W 加速，S 倒车，A/D 转向，空格刹车。距离站点 2.55 m 内且速度低于 0.22 m/s 时自动上下客。两站相距 82 m，送达自动结算 12 游戏币。再次按 F 接返程单。余额存在浏览器同源 localStorage，随机端口启动会产生新存档。R 取消当前行程并复位，保留已结算收入。E 上下车，步行时按住左 Shift 跑步。靠近驾驶位再按 E。C 切换视角，L 开关灯，N 在空闲时轮换三名成年人。右上角选择车型。历史车默认不进入 NPC 车流。

## 给 ANG 和城市生成器的接口

基于 experiment/project-aurora 的 e9d6081。遵循 engine/interfaces/contracts.js 的 IVehicleController 和 Aurora II 的 aurora-city-v2 世界数据。所有变更限定在 app/independence，未改原渲染管线。接口联调以该提交的实际代码和浏览器结果为准，尚待 ANG 人工评审。

- 复制 library.js 和 library 即可在 Three r172 导入映射下使用。catalog() 合并 catalog.json 与 additions.json，返回以稳定编号为键的记录，所有路径相对模块解析。load(record, level=0, plain=false) 返回独立场景，release(scene) 在切车时释放独占几何体、材质、骨架。不要对仍在共享的实例使用 release。
- 标识符为 fleet_、street_、adult_ 加永久小写键。显示名可改，编号不得回收。遵循语义化版本，破坏轴向、节点或单位兼容性需升主版本。米制，+Y 向上，−Z 向前，+X 向右，欧拉角用弧度。bounds 为局部包围盒最小与最大点。尺寸均为设计近似。
- 车辆的 lods 在 0、32、90 m 切换，360 m 后剔除。url 为 Meshopt 版本，plain 为未压缩 GLB，材质嵌入文件。玩家使用独立近景活动节点，普通车流经 district.js 交给 ANG 的 InstancedAssetManager 分材质合批，使用静态部件姿势。驾驶车辆与附近 25 m 车流代理发生物理交互。预加载的合批模板常驻，不能把 JS 堆变化解读为总显存变化。
- 锚点 Seat 是坐垫，Passenger 加数字为乘客位，Entry 和 Step 描述进出路径。pivots 以节点名映射局部支点。collision.circlesXZ 为横坐标、纵坐标、半径三元组。边斗独立侧轮和不对称复合碰撞体沿用原创建模数据。Rapier 负责平面动态刚体、车辆接触及连续碰撞，转向用轴距模型，建筑调用 Aurora 胶囊检测，贴地查询流式道路网格。未实现独立悬挂、侧倾翻车或完整轮胎动力学。
- 人物通过 15 骨 island-1 与共同绑定姿势共享 pose.js 的实时双段 IK。main.js 控制上下车、踏步、转身、门动作和座位过渡。动作运行时求解，GLB 中不含烘焙动作片段。人物是程序化雕塑与服装原型，面部、布料、手指握持和个别进出姿势仍需近景美术校验。当前仅三轮客运任务触发乘客。
- 批量铺放示例使用已完成 initWorld 的 DistrictAssets 实例。瓦片释放时调用其 removeTile 方法。新街景以场景演示点位放置，不回写全城数据。

```js
import { catalog } from './library.js'
const records = await catalog()
for (const p of placements) {
  const rec = records[p.assetId]
  if (rec?.category !== 'prop') continue
  assets.addInstance({id:p.id, tileId:p.tileId, assetId:p.assetId,
    x:p.x, y:p.y, z:p.z, yaw:p.yaw ?? 0, scale:1, radius:5})
}
```

街景编号包括 street_shelter、street_tea、street_coconut、street_shade、street_utility、street_areca、street_booth、street_shophouse、street_bollards、street_market。茶座带 3 个坐席参考点。

## 来源、许可与回退

- assets/haikou-fleet 固定于 7029620622b9cfbdc8774f01a8b047dd92f2871e。migrate.py 只读取该检出的原创 GLB、Blend 及自有锚点与碰撞元数据。运行时不需要旧工程。回退可直接启动原 Aurora 的 /app/index.html，第三版仅在其既有授权边界内使用。
- LicenseRef-Hainan-Project 表示项目内部资产登记，未代权利人授予对外再分发许可。先前 Aurora II 台账已列为 MIT 的 23 个 GLB 保留原声明，见对应记录 auroraNotice 以及 [原始台账](../../docs/asset-provenance-licenses.md)。不将该声明扩展到其余文件。
- Dot data/haikou-reality-atlas 22978f1 的 batch04/street-assets.json、batch05/production-evidence.json 与 traditional-passenger-trikes 提供设计依据。茶座参考德福里长卡座、木色平凳和矩形桌的并置。其余新物件为原创概念。无第三方照片、商标或人脸导入。
- Three.js 0.172.0 与 meshoptimizer 解码器遵循 MIT，Rapier 0.21.0 遵循 Apache-2.0。地图沿用 Aurora 归属说明，包括 © OpenStreetMap contributors (ODbL 1.0)、3D-GloBFP (CC BY 4.0)、Copernicus DEM 与 ESA WorldCover。保留各自许可文件和署名。

## 验收与复现

在本目录执行 python3 verify.py。连接独立空白后台 Blender MCP 后，使用安装了 mcp 的 Python 执行 rebuild_mcp.py 可只读核查 26 份源文件。显式传入 --build 会清空后台场景并重建三个人物和五组新街景，覆盖对应导出件。保留手工编辑前先备份。迁移脚本仅在需要重新导入第三版时使用。

启动上面的 4785 服务后，运行 node acceptance.mjs，需另装 Playwright Chromium，可通过 PLAYWRIGHT 指定其 index.mjs、CHROME 指定浏览器。脚本会重写 evidence。浏览器回放使用油门、转向、刹车控制和固定步长，最后重载后测试真实键盘事件和存档。右侧 5 m 前方的偏置障碍在约 3.45 m 挡停边斗。13 车验证含上下车、转向、轮转、灯光、驾驶和骨骼矩阵检查。

实测见 [完整记录](evidence/report.json)。Apple M5，Chromium ANGLE Metal，WebGL2，1280×720，GTAO 开启，加载全部 16 个瓦片。每档预热 40 帧，记录 100 个帧间隔。车辆数含一辆玩家车，其他为双向移动的合批实例。约 60 FPS 受到刷新率限制。JS 堆为浏览器采样，显存仅为 ANG 引擎估算。空闲玩家加三个近邻代理的物理微基准约 0.014 ms/步，不代表百辆完整动力学或移动端性能。

| 同屏车辆 | FPS | P95 帧间隔 ms | JS 堆 MiB | 引擎估算显存 MB |
|---|---:|---:|---:|---:|
| 10 | 60.0 | 17.6 | 172.5 | 169.9 |
| 50 | 60.0 | 17.6 | 171.5 | 169.9 |
| 100 | 60.0 | 17.7 | 172.2 | 170.1 |
