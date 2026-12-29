# 网页版发布和回滚

## 当前线上版本：增强集成版 `0.8.63-convergence.1`

在 Claude 已完成并验收的「新市民第一天 + 世纪大桥」候选版 `0.8.63-citizen.1`（源码提交 `ed4375596b60d5647a79b1e9756fad1e453c4441`）之上做增量集成，**首页、手机、HUD、过场、光照基准与「新市民第一天」主线全部沿用 Claude 版本，不做 UI 重设计**。

- 线上固定入口：<https://manyiwant.github.io/hainan-online-open/>（无需 GitHub 登录，无需本地服务器，建议电脑 Chrome / Edge 键盘鼠标游玩）。
- 发布分支：`collaboration/8815-convergence`。
- 发行包切分与解锁流程与 `0.8.63-citizen.1` 相同：分片上传至 `web-citizen-<12hex>` Release，`pages/citizen.lock.json` 固定每片 SHA-256 与整包 SHA-256；Actions 下载、逐片校验、展开并再次全量校验后发布，发布完再从 HTTPS 探测入口、脚本顺序、城市瓦片、世纪大桥、名册与 Cartography 分片。

### 相比 `0.8.63-citizen.1` 新增内容

1. **`haikou-look` 质感与绘制优化（`e43c8e2` 第一轮已验证部分）**
   - 材质质感/对比细节、接触阴影、路灯状态平滑（减少反复重编译材质）、分格可见性剔除、倒影随光照变化刷新等。
   - 模块挂在 `/__own/`，脚本顺序为：`__own/start.mjs` → `haikou-ui/boot.js` → `interface/client/boot.js` → `firstday/client/boot.js` → `assets/siteEntry-*` → `__genesis/flora/flora.mjs` → `cartography/boot.mjs`。
   - **两处按 M5 WebGPU 实机安全与完成度默认关闭**：
     - `unseen: false`：水面遮挡查询（`occlusionTest`）在 Three.js WebGPU 预分配查询池上动态加槽，会触发 `Query index (1) exceeds the number of queries (1) in occlusionQuerySet` 并使 command buffer 失效。关闭 `unseen` 后其余全部保留，`mirror()` 仍按光照变化刷新倒影。
     - `CONFIG.fronts` 保持 `false`：第二轮 40 种原创立面贴图在作者交接文档中标为未完成（clean/lived 风格待选、雨天 16 贴图槽未核对、`play.py` 未接入网页版），不强行开启半成品。
   - `bootstrap.js` 白名单加入 `own`、`carto`、`cartoAttach`、`ui`，保证 `?own=0` / `?carto=0` 调试参数生效。

2. **Cartography I 城市语义与真实 POI（城市 epoch `bf0a0b0536ba9ef4`，与当前城市几何完全一致）**
   - **2,836 个真实地点**（`mapped` 2,687 个供 UI 展示，`held` 149 个审计留档默认隐藏），**37 个分类**，覆盖海口美兰、龙华、琼山、秀英四区。
   - **真实商店搜索**：大地图搜索框接入 Cartography（与 CIVITAS 搜索链共存、去重）。此前海口因 `world.id !== 'nanning'` 搜索商店返回 0 条；现在搜「麦当劳」返回 4 家真实门店，搜「中国石化」等直接出结果。
   - **大地图视口 POI 图钉**：在原世界地图上用原客户端 glyph 与卡片渲染视口内真实 POI（按缩放级别控制密度，自动剔除与原生同名 60m 内重复点，同步左侧图例分类计数）。不改 `haikou-ui` / `interface` 任何 CSS 与 DOM 布局。
   - **地点导航**：`cartography.mjs` 适配层 + 原生 `mapNavigation.start`，导航路线终点设为 `getNavigationTarget(id).world`（最近机动车道接近点），地图图钉保持在真实 POI 坐标 `destination`。
   - **附近加油站**：`haikouCartography.nearbyFuel()` 与 SDK `getNearbyPlaces` 提供按距离排序的真实加油站/充电站查询。
   - **「按 F」代理交互**：原生交互目标（油站、便利店、门、摊贩等）在 12m 内一律优先；仅在无原生目标且玩家靠近真实 POI 的代理锚点（9m 内）时，提供「地点详情 / 导航前往」交互与小型信息卡（标明「现实地点」，附坐标与 OSM/Overture 署名，绝不伪装成已扣款商业系统）。不启用研究代码里的 `serviceBook` 经济扣款模块，避免影响主线存档。
   - **GBA 数据字段完整保留**：按制作人明确指令，GBA 相关字段与关联编号（如 `b:gba:`、`GBA-NC`）在数据中一个不动，打包门禁不拦截 GBA 字段；公开包仍使用 `haikou-open` 开放版城市几何，不打包 GBA 模型。`credits.txt` 与 `DATA-SOURCES.txt` 如实列出 OSM（ODbL-1.0）、Overture Maps（CDLA-Permissive-2.0 / CC0-1.0 / Apache-2.0）及建筑关联引用来源说明。
   - **Claude 接入文档与 SDK 类型定义**：见仓库 [`CLAUDE_CARTOGRAPHY_INTEGRATION.md`](CLAUDE_CARTOGRAPHY_INTEGRATION.md) 和 [`cartography-sdk/`](cartography-sdk/)（`.d.mts` / `.md` 只放仓库文档目录，不进静态发布包）。

3. **数据完整性与内容寻址强校验**
   - 构建时强制核对所有 `assets/public/<64hex>/...` 文件的 SHA-256 与路径中的内容地址一致（本次共 15,092 个全部通过），不一致立即中止构建。
   - `citizen_site.py` 保留文件后缀白名单、单文件 < 50 MB、敏感路径/凭据（`SENSITIVE`、`.ssh`/`.pem`/私钥/token 等）、`/Users/`、`/home/claude` 本机路径检查；按制作人要求移除 `GBA-NC` / `b:gba:` 字符串拦截。

### 回滚（两层回滚目标，均保留可重跑）

浏览器端无需手动清缓存：`launch.mjs` 会注册新 `sw.js` 并等待 `controllerchange` 后再按新顺序加载模块，旧分片由哈希隔离不会混用。

1. **回滚到 Claude 原版候选预览 `0.8.63-citizen.1`（推荐第一回滚位）**
   - 发行提交：`14633af3e8fe7bdce7d2ad6372d47f2eef20f97a`
   - 分片 Release tag：`web-citizen-a78adf1963f4`
   - 原成功部署 Actions run：`52060822048`（仓库 Actions → **8815 native Pages** → 找到该次成功运行 → **Re-run all jobs**，它会用原提交和当时的 `pages/citizen.lock.json` 重新构建、发布并跑线上校验）。
   - 或永久回退代码：在 `collaboration/8815-convergence` 分支对增强版发行提交执行 `git revert <sha>` 后 `git push`（切勿强推覆盖历史）。
2. **回滚到更早的线上 8815.4**
   - 提交：`7e3ca434a9475495bc6eb75a1f30f2982b950795`
   - 远端备份 tag：`release-8815.4-online-7e3ca434`（指向上述提交）
   - 原成功部署 Actions run：`50653275373`（同样用 **Re-run all jobs** 恢复）。

### 不纳入本次公开包的成果及原因

- `wip-dealer` 领车流程：半成品，作者交接注明选点未完成、把 8 件事改成 9 件事的流程未走通。保留已验证的「新市民第一天」8 件事 + 手机内已有「车辆」叫车功能。
- LUMEN 实时全局光照（`44003b6`）：作者标为非默认备用分支，室内窗光与 M5 实测未完成，用户曾指示保留 8855 光照基准即可。
- 第二轮 40 种原创立面贴图（clean/lived 全套）：作者交接文档明确标未完成，详见上文 `fronts: false` 说明。
- `haikou-look` 的 `unseen` 水面遮挡查询：因 M5 WebGPU 遮挡查询池越界默认关闭（`unseen: false`）。
- 研究版经济扣款 `serviceBook`：属于 Cartography 研究运行时绑定，未在线上公开版启用，避免干扰「新市民第一天」平衡。

---

以下是 8815 的说明，回滚时还用得到。

# 8815 网页版发布和回滚

[固定入口](https://manyiwant.github.io/hainan-online-open/) 直接加载 8815 单人客户端。桌面端使用键盘和鼠标。进入「城市摄影」查看实际构建标识。设备上的首次资源加载速度会影响进城时间。浏览器存档和本机 8818 的存档分属不同来源。

## 授权与输入

2026-12-20 制作人明确确认现版客户端及随附浏览器运行内容已获公开部署授权，指出包内私有研究说明是此前记录。本仓库记录此项确认，未改签外部包。仅此版本的网页交付文件在授权范围内。保留游戏内署名、第三方许可证和 [credits.txt](../pages/credits.txt)。构建产物不包含签名材料、原始归档、账号、编辑源文件、原始测绘资料、录像、研判明细、开发者工具或早期 Aurora 工程。

Mac 上的导出器核对开发工具摘要，通过原有验签流程检查 8814、增量和整个底包。开发服务器和导出器调用同一个 `launch_icons.assemble`，以最终 delivery-index 选择资源。旧城市裸文件不参与覆盖。9,997 条装配地址中移除仅用于离线重建的三份 TTF 和字体来源元数据，保留 WOFF2 和许可证。原生地图有 2,394 个已存在的瓦片，Genesis 仍局限于府城、海甸岛和世纪大桥的三个实验瓦片。

## 本机复算

```sh
export HAIKOU_8815_HOME="$HOME/Downloads/Hainan-8815-Preview.本机后缀"
WORK=$(mktemp -d)
python3 -B scripts/export_8815.py "$HAIKOU_8815_HOME" "$WORK/web"
python3 -B scripts/web_payload.py pack "$WORK/web" "$WORK/parts"
cmp "$WORK/parts/runtime.lock.json" pages/runtime.lock.json
python3 -B scripts/web_payload.py unpack "$WORK/parts" "$WORK/runtime"
python3 -B scripts/build_pages.py "$WORK/runtime" "$WORK/http/hainan-online-open"
python3 -B scripts/verify_pages.py --folder "$WORK/http/hainan-online-open"
python3 -m http.server 8831 -b 127.0.0.1 -d "$WORK/http"
```

保持生成设置为默认值。Python 和 zlib 版本差异可能改变压缩哈希。锁不匹配时先比较实际交付表和字节差异。每次更改 Python 挂载、外部资产、原生 worker 或生成规则后在受权机器重新导出、审核并发布新的浏览器分片，再更新锁。禁止对旧标签覆盖上传。普通网页改动直接在 CI 构建，CI 无需私有底包。

## Actions

协作分支 push 触发回归、完整可达 Git 历史检查、已锁定分片下载、逐片与整包 SHA-256 比对、路由与内容审计、瓦片所有者及地标资源检查。构建从空目录开始，只上传 `_site`。部署作业拥有 Pages 与 OIDC 写权限。部署后校对 HTTPS 返回的提交、入口、ES 模块、索引、模型及样本瓦片。浏览器实机复核另做，不用网络探针代替驾驶。

开发机安装 Playwright 和 Chromium 后运行 `CAPTURE=0 node reality/patrol.cjs pages "$WORK/patrol" 0`，将 pages 换成 staging 可测本机纯静态目录。脚本明确记录机位传送，传送不计里程，随后才通过键盘测步行、视角、召车、上车、驾驶、下车、雨夜和晴天。脚本驾驶属于自动化测试。

回滚时在 Actions 选择最近一次通过线上验证的 **8815 native Pages** 运行，选择 **Re-run all jobs**，或执行 `gh run rerun <运行号>`。原运行固定 `github.sha` 并使用对应版本的运行锁，重新构建并校验，构建时间更新。只重试 deploy 可能依赖已经过期的产物。早期交接页没有游戏，不能作为游戏回滚目标。后续要持久保留回滚，可在协作分支撤回问题提交并重新走流水线。不要强推或改写历史。

## 静态边界

原生物理、角色、天气、昼夜、光照、车辆、地图流送与碰撞仍由游戏执行。浏览器版按项目子路径定位资源，R6 用实际模块 SHA-256 代替本机服务专用响应头。静态页没有实时公告，沿用原单机版的空公告语义。账号、联机、云端存档和服务器录像接收均未启用。若以后需要这些服务，应另设获授权的 HTTPS 后端并单独处理身份验证与存储。

## 首屏传输

0.8.63-8815.2 在本项目的 service worker 作用域中合并小模块、样式和原有地标纹理。安装等待上限为 3.5 秒，浏览器不支持时直接请求同一批独立文件。打包时按文件分割并把解包结果逐字节与站点核对。浏览器读取前验证整包 SHA-256，哈希、解压或切片异常即回退单文件。不改动原生 worker 的解码、瓦片哈希、画质、帧率目标或对象密度。只为本项目的只读资源对临时网络错误、429 和 5xx 最多重试两次。导航、跨域、Range、账号和写入请求均不接管。停用服务工作线程的用户仍可在线进入游戏。

0.8.63-8815.3 的网页构建增加了[三片可选对照](spatial-constraints.md)。CI 使用原生 Worker 重放并校验数量、变换、碰撞与非试验区域。仅 `?spatial=1` 使用实验入口。常规入口保持原生瓦片 Worker。验收前不扩大适用区域。

## 小地图校准

0.8.63-8815.4 修复标准分辨率下未初始化的离屏画布。之前主画布已有 196 像素宽度，首次缩放检查直接跳过，底图保持了浏览器默认的 300×150，贴图时却使用 392×392。朝向旋转和换位置时会出现与道路不一致的偏移。现在同时检查主画布和底图的实际像素宽高，缩放或窄屏布局变化后重绘，北向上且位置不变时转身也刷新箭头。

行驶用的中心线来自最终交付的 92,194 条路段，通过同序 ri 对应 12,104 个道路 ID。仅用详细概览的同 ID 类别选择笔色，坐标和宽度由原生瓦片的分米值决定。加载动画保留 8,371 条道路的轻量概览。只读地图索引在安装时校验 SHA-256；原生几何、车道方向、碰撞和时钟保持不变。面积用偶奇填充保留岛洞。

`PAGES_SITE=_site node --test scripts/test_minimap.mjs` 校验端点、负坐标、朝向和缓冲底图。用 `MAP_DPR=1 node reality/minimap-check.cjs pages "$WORK/one"` 采样游戏内可见的碰撞道路中点，对照截取当帧小地图的实际道路像素，另外测 MAP_DPR=2 以及窄窗。跳转定位不计入驾驶里程。判据为移除中心标记、扇形和边缘遮挡后，至少 95% 采样在两 CSS 像素以内。此项衡量游戏内一致性，不代表测绘误差。
